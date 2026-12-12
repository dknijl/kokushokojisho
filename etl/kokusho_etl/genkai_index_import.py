"""COPY staging and atomic publication of the NINJAL index with frozen OCR links."""
import json
from pathlib import Path
from psycopg.types.json import Jsonb
from .database import connect
from .genkai_index import prepare_index,index_detail,LICENSE,URL,CREDIT,CHANGES,VERSION
from .krm_import import source_canvases
from .provisional import public_detail
from .storage import canonical,digest


def stage_index(lock,files,entries,report,canvases):
    identity=report['artifact_id'];parameters={'dataset':lock,'counts':report}
    with connect() as conn:
        conn.execute('SELECT pg_advisory_xact_lock(724019)')
        prior=conn.execute('SELECT parameters FROM ingest.extraction_runs WHERE id=%s',(identity,)).fetchone()
        if prior:
            if prior['parameters']!=parameters:raise ValueError('NINJAL run conflict')
            return
        asset=conn.execute('''INSERT INTO ingest.source_assets(provider,external_id,edition_label,manifest,rights_status,rights_checked_at,rights_checked_by,sha256,acquired_at)
          VALUES('ninjal','genkai','202510',%s,'approved',now(),'NINJAL published CC BY 4.0 metadata for NDL 992954',%s,now())
          ON CONFLICT(provider,external_id,edition_label,sha256) DO UPDATE SET manifest=EXCLUDED.manifest RETURNING id''',
          (Jsonb(lock),lock['archive']['sha256'])).fetchone()['id']
        conn.execute('CREATE TEMP TABLE index_pages(asset_id bigint,provider_page_key text,seq int,raw_text text,layout_json jsonb) ON COMMIT DROP')
        with conn.cursor().copy('COPY index_pages FROM STDIN') as copy:
            for i,(name,text) in enumerate(files.items(),1):copy.write_row((asset,name,i,text,Jsonb(lock['files'][name])))
        conn.execute('INSERT INTO ingest.pages(asset_id,provider_page_key,seq,raw_text,layout_json) SELECT * FROM index_pages ON CONFLICT(asset_id,provider_page_key) DO NOTHING')
        conn.execute("INSERT INTO ingest.extraction_runs(id,asset_id,parser_version,schema_version,parameters,state) VALUES(%s,%s,%s,2,%s,'validated')",(identity,asset,VERSION,Jsonb(parameters)))
        with conn.cursor().copy('COPY ingest.candidates(run_id,source_entry_key,payload,payload_hash) FROM STDIN') as copy:
            for e in entries:copy.write_row((identity,e['key'],Jsonb(e),digest(canonical(e))))
        work=conn.execute("INSERT INTO dict.works(title,author,source_key) VALUES('言海','大槻文彦 / 国立国語研究所（見出しデータ）','ninjal:genkai') ON CONFLICT(source_key) DO UPDATE SET title=EXCLUDED.title RETURNING id").fetchone()['id']
        edition=conn.execute('''INSERT INTO dict.editions(work_id,asset_id,provider,external_id,edition_label,rights,source_url,catalog_url,iiif_manifest_url)
          VALUES(%s,%s,'ninjal','992954','言海見出しDB 202510',%s,'https://dl.ndl.go.jp/pid/992954',%s,'https://dl.ndl.go.jp/api/iiif/992954/manifest.json')
          ON CONFLICT(provider,external_id,edition_label) DO UPDATE SET asset_id=EXCLUDED.asset_id RETURNING id''',(work,asset,Jsonb(LICENSE),URL)).fetchone()['id']
        conn.execute('CREATE TEMP TABLE index_entries(key text,stable_key text,headword text,reading text,pos text,quote text,start_pos int,end_pos int,canvas text,url text,sha text) ON COMMIT DROP')
        with conn.cursor().copy('COPY index_entries FROM STDIN') as copy:
            for e in entries:
                p=e['row']['_provenance'];quote=files[lock['table']][p['start']:p['end']]
                copy.write_row((e['key'],'ninjal:'+e['key'],e['headwords'][0],e['reading'],e['part_of_speech'],quote,p['start'],p['end'],canvases[('992954',e['page'])],e['row']['底本画像'],digest(quote.encode())))
        conn.execute("INSERT INTO dict.lexemes(stable_key,headword,reading,part_of_speech) SELECT stable_key,headword,reading,pos FROM index_entries ON CONFLICT(stable_key) DO NOTHING")
        conn.execute('''INSERT INTO dict.source_entries(edition_id,lexeme_id,source_entry_key,headword_original,reading_original,original_text,ocr_status,candidate_id)
          SELECT %s,l.id,s.key,s.headword,s.reading,s.quote,'not_applicable',c.id FROM index_entries s JOIN dict.lexemes l USING(stable_key)
          JOIN ingest.candidates c ON c.run_id=%s AND c.source_entry_key=s.key
          ON CONFLICT(edition_id,source_entry_key) DO UPDATE SET candidate_id=EXCLUDED.candidate_id''',(edition,identity))
        conn.execute('''INSERT INTO dict.citations(edition_id,page_id,span_start,span_end,quote,quote_sha256,canvas_id,source_url,verified)
          SELECT %s,p.id,s.start_pos,s.end_pos,s.quote,s.sha,s.canvas,s.url,false FROM index_entries s CROSS JOIN ingest.pages p
          WHERE p.asset_id=%s AND p.provider_page_key=%s ON CONFLICT(edition_id,page_id,span_start,span_end) DO NOTHING''',(edition,asset,lock['table']))
        conn.execute('CREATE TEMP TABLE index_forms(key text,surface text,kind text) ON COMMIT DROP')
        with conn.cursor().copy('COPY index_forms FROM STDIN') as copy:
            for e in entries:
                for f in index_detail(e,canvases[('992954',e['page'])],files[lock['table']],identity)['forms']:copy.write_row((e['key'],f['text'],f['type']))
        conn.execute('''INSERT INTO dict.forms(lexeme_id,form_original,form_nfc,form_type,source_entry_id)
          SELECT e.lexeme_id,f.surface,normalize(f.surface,NFC),f.kind,e.id FROM index_forms f JOIN dict.source_entries e ON e.edition_id=%s AND e.source_entry_key=f.key
          ON CONFLICT(lexeme_id,form_original,form_type) DO NOTHING''',(edition,))


def publication_details(entries,bindings,legacy,report,canvases,text):
    source={**legacy['source'],'id':'992954','rights':{'label':'PDM','url':legacy['source']['rights_url']}}
    details={e['id']:public_detail(e,source,report['ocr_artifact']) for e in legacy['entries']}
    for d in details.values():
        for sense in d['senses']:
            for c in sense['citations']:c['canvas_id']=canvases[('992954',c['page'])]
    for e in entries:
        old=bindings.get(e['key']);key=old or e['key']
        details[key]=index_detail(e,canvases[('992954',e['page'])],text,report['artifact_id'],details.get(old))
    return list(details.values())


def publish_index(lock,entries,bindings,legacy,report,canvases,text):
    policy=json.loads(Path('data/editorial/publication-policy.json').read_text())
    if policy.get('mode')!='provisional' or policy.get('authorized_by')!='user':raise ValueError('Provisional publication policy required')
    details=publication_details(entries,bindings,legacy,report,canvases,text)
    with connect(publisher=True) as conn:
        conn.execute('SELECT pg_advisory_xact_lock(724019)')
        existing=conn.execute("SELECT artifact_id FROM published.provisional_releases WHERE source_id='992954'").fetchone()
        if not existing or existing['artifact_id']!=report['ocr_artifact']:raise ValueError('Current Genkai OCR differs from pinned binding artifact; reconcile before publishing')
        if not conn.execute("SELECT id FROM ingest.extraction_runs WHERE id=%s AND state='validated'",(report['artifact_id'],)).fetchone():raise ValueError('Stage NINJAL first')
        conn.execute('CREATE TEMP TABLE index_public(id bigint,detail jsonb,search_text text,forms text[],summary text) ON COMMIT DROP')
        with conn.cursor().copy('COPY index_public FROM STDIN') as copy:
            for d in details:
                forms=[d['headword'],d['reading']]+[f['text'] for f in d['forms']]
                content='\n'.join(filter(None,forms+[d['original_text']]+[s['definition_modern'] for s in d['senses']]))
                summary=(d['senses'][0]['definition_modern'] or d['senses'][0]['definition_original'][:240]) if d['senses'] else '見出し索引・語義未照合。原典で記述を確認できます。'
                copy.write_row((int(d['id']),Jsonb(d),content,forms,summary))
        # Refuse the astronomically unlikely hash collision rather than overwrite another source.
        collision=conn.execute("SELECT 1 FROM index_public s JOIN published.entry_details d ON d.lexeme_id=s.id WHERE d.detail->>'extraction_id' IS DISTINCT FROM s.detail->>'extraction_id' LIMIT 1").fetchone()
        if collision:raise ValueError('Public entry identity collision')
        conn.execute('''INSERT INTO published.entry_documents(lexeme_id,headword,reading,part_of_speech,forms,summary,search_text,sort_key,source_count)
          SELECT id,detail->>'headword',detail->>'reading',detail->>'part_of_speech',forms,summary,search_text,coalesce(detail->>'reading',detail->>'headword'),1 FROM index_public
          ON CONFLICT(lexeme_id) DO UPDATE SET headword=EXCLUDED.headword,reading=EXCLUDED.reading,part_of_speech=EXCLUDED.part_of_speech,forms=EXCLUDED.forms,summary=EXCLUDED.summary,search_text=EXCLUDED.search_text,sort_key=EXCLUDED.sort_key''')
        conn.execute('INSERT INTO published.entry_details SELECT id,detail FROM index_public ON CONFLICT(lexeme_id) DO UPDATE SET detail=EXCLUDED.detail')
        conn.execute('DELETE FROM published.lookup_forms WHERE lexeme_id IN (SELECT id FROM index_public)')
        conn.execute('''INSERT INTO published.lookup_forms(lexeme_id,surface,match_key,form_type,conjugation,provenance)
          SELECT id,f->>'text',published.word_key(f->>'text'),f->>'type',f->>'conjugation',coalesce(f->'evidence',jsonb_build_object('artifact_id',detail->>'artifact_id')) FROM index_public
          CROSS JOIN LATERAL jsonb_array_elements((detail->'forms')||jsonb_build_array(jsonb_build_object('text',detail->>'headword','type','headword'),jsonb_build_object('text',detail->>'reading','type','reading'))) f
          WHERE char_length(f->>'text') BETWEEN 1 AND 32 ON CONFLICT DO NOTHING''')
        source=conn.execute("SELECT detail FROM published.sources WHERE id=992954").fetchone()['detail']
        source.update(provider='ninjal',catalog_url=URL,dataset_url=URL,rights=LICENSE,attribution=CREDIT,entry_count=len(details),
                      index_entry_count=len(entries),index_linked_count=len(bindings),index_only_count=report['index_only'],unlinked_ocr_count=report['unlinked_ocr'],
                      processing_notice=f'国語研の見出し索引 {len(entries):,}件（CC BY 4.0）。うち {len(bindings):,}件は同一コマ・見出し・読み・品詞の一致で既存OCRへ結合。未照合のOCR項目も保持。OCR語義は未校正、現代語説明はAI説明案です。索引に語義は含まれません。')
        conn.execute('UPDATE published.sources SET detail=%s WHERE id=992954',(Jsonb(source),))
        conn.execute("INSERT INTO published.provisional_releases VALUES('ninjal-genkai',%s,%s) ON CONFLICT(source_id) DO UPDATE SET artifact_id=EXCLUDED.artifact_id,detail=EXCLUDED.detail",(report['artifact_id'],Jsonb(report)))
        versions=conn.execute('SELECT source_id,artifact_id FROM published.provisional_releases ORDER BY source_id').fetchall()
        conn.execute("UPDATE published.release_info SET detail=detail||jsonb_build_object('version',%s::text,'published_at',now(),'entry_count',(SELECT count(*) FROM published.entry_details),'sense_count',(SELECT sum(jsonb_array_length(detail->'senses')) FROM published.entry_details)) WHERE singleton",(digest(canonical(versions)),))
    return {**report,'status':'published'}


def import_index(publish=False,dry_run=False):
    lock,files,entries,bindings,legacy,report=prepare_index()
    _,canvases=source_canvases([{'source_id':'992954','page':e['page']} for e in entries])
    if dry_run:return report
    stage_index(lock,files,entries,report,canvases)
    if publish:return publish_index(lock,entries,bindings,legacy,report,canvases,files[lock['table']])
    return {**report,'status':'staged'}
