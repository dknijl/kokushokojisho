"""Atomic COPY-based canonical staging and publication of pinned KRM data."""
import json
from collections import Counter
from pathlib import Path
from psycopg.types.json import Jsonb
from .database import connect
from .krm import prepare_krm,public_entry,LICENSE,CREDIT,CHANGES,VERSION
from .providers import source_config,batch_for,artifact,check_rights
from .storage import canonical,digest


def source_canvases(entries):
    """Use existing verified manifests; never download original images."""
    canvases={};sources={}
    for pid in sorted({e['source_id'] for e in entries}):
        source=source_config('ndl',pid);check_rights(source)
        _,batch=batch_for(source);manifest=json.loads(artifact(batch,'manifest.json'))
        if manifest['@id']!=source['iiif_manifest_url'] or [m['value'] for m in manifest['metadata'] if m['label']=='Access Restrictions']!=['PDM']:
            raise ValueError('NDL source identity or rights changed')
        sources[pid]=source
        for c in manifest['sequences'][0]['canvases']:canvases[(pid,int(c['label']))]=c['@id']
    if any((e['source_id'],e['page']) not in canvases for e in entries):raise ValueError('KRM refers to absent canvas')
    return sources,canvases


def stage_krm(lock,files,entries,report):
    """Reuse assets/pages/runs/candidates and canonical dictionary tables."""
    identity=report['artifact_id'];sources,canvases=source_canvases(entries)
    with connect() as conn:
        conn.execute('SELECT pg_advisory_xact_lock(724019)')
        prior=conn.execute('SELECT parameters FROM ingest.extraction_runs WHERE id=%s',(identity,)).fetchone()
        if prior:
            if prior['parameters']!={'dataset':lock,'counts':report['tables']}:raise ValueError('KRM run identity conflict')
            return {'run_id':identity,'status':'already_staged','entries':len(entries)}
        asset=conn.execute('''INSERT INTO ingest.source_assets(provider,external_id,edition_label,manifest,rights_status,rights_checked_at,rights_checked_by,sha256,acquired_at)
          VALUES('krm',%s,%s,%s,'approved',now(),'user-specified KRM CC BY-SA 4.0',%s,now())
          ON CONFLICT(provider,external_id,edition_label,sha256) DO UPDATE SET manifest=EXCLUDED.manifest RETURNING id''',
          (lock['record'],lock['version'],Jsonb(lock),lock['archive_sha256'])).fetchone()['id']
        conn.execute('CREATE TEMP TABLE krm_pages(asset_id bigint,provider_page_key text,seq integer,raw_text text,layout_json jsonb) ON COMMIT DROP')
        with conn.cursor().copy('COPY krm_pages FROM STDIN') as copy:
            for i,(name,text) in enumerate(files.items(),1):copy.write_row((asset,name,i,text,Jsonb({'format':'tsv','sha256':lock['files'][name]['sha256']})))
        conn.execute('''INSERT INTO ingest.pages(asset_id,provider_page_key,seq,raw_text,layout_json)
          SELECT * FROM krm_pages ON CONFLICT(asset_id,provider_page_key) DO NOTHING''')
        conn.execute('''INSERT INTO ingest.extraction_runs(id,asset_id,parser_version,schema_version,parameters,state)
          VALUES(%s,%s,%s,2,%s,'validated')''',(identity,asset,VERSION,Jsonb({'dataset':lock,'counts':report['tables']})))
        with conn.cursor().copy('COPY ingest.candidates(run_id,source_entry_key,payload,payload_hash) FROM STDIN') as copy:
            for e in entries:copy.write_row((identity,e['entry_id'],Jsonb(e),digest(canonical(e))))
        with conn.cursor().copy('COPY ingest.extraction_errors(run_id,ordinal,reason,payload) FROM STDIN') as copy:
            for i,error in enumerate(report['exceptions'],1):copy.write_row((identity,i,error['reason'],Jsonb(error)))
        editions={}
        for pid,source in sources.items():
            work=conn.execute('''INSERT INTO dict.works(title,author,source_key) VALUES('類聚名義抄',%s,'krm:ruiju')
              ON CONFLICT(source_key) DO UPDATE SET title=EXCLUDED.title RETURNING id''',('Ikeda, Shoju（KRM翻刻データ）',)).fetchone()['id']
            editions[pid]=conn.execute('''INSERT INTO dict.editions(work_id,asset_id,provider,external_id,edition_label,rights,source_url,catalog_url,iiif_manifest_url)
              VALUES(%s,%s,'krm',%s,%s,%s,%s,%s,%s)
              ON CONFLICT(provider,external_id,edition_label) DO UPDATE SET asset_id=EXCLUDED.asset_id RETURNING id''',
              (work,asset,pid,'KRM v1.2.7 · '+source['edition_label'],Jsonb(LICENSE),source['source_url'],lock['source_url'],source['iiif_manifest_url'])).fetchone()['id']
        conn.execute('CREATE TEMP TABLE krm_stage(key text,stable_key text,edition_id bigint,headword text,reading text,original_text text,citation jsonb,raw_quote text,quote_sha text) ON COMMIT DROP')
        with conn.cursor().copy('COPY krm_stage FROM STDIN') as copy:
            for e in entries:
                citation=public_entry(e,canvases,identity)['senses'][0]['citations'][0]
                span=e['main']['_provenance']['cells']['definition']
                quote=files['krm_main.tsv'][span['start']:span['end']]
                copy.write_row((e['entry_id'],'krm:'+e['entry_id'],editions[e['source_id']],e['headword'],
                                e['readings'][0]['wakun_form'] if e['readings'] else None,e['main']['definition'],Jsonb(citation),quote,digest(quote.encode())))
        conn.execute('''INSERT INTO dict.lexemes(stable_key,headword,reading,status) SELECT stable_key,headword,reading,'draft' FROM krm_stage
          ON CONFLICT(stable_key) DO UPDATE SET headword=EXCLUDED.headword,reading=EXCLUDED.reading''')
        conn.execute('''INSERT INTO dict.source_entries(edition_id,lexeme_id,source_entry_key,headword_original,reading_original,original_text,ocr_status,candidate_id)
          SELECT s.edition_id,l.id,s.key,s.headword,s.reading,s.original_text,'not_applicable',c.id FROM krm_stage s
          JOIN dict.lexemes l USING(stable_key) JOIN ingest.candidates c ON c.source_entry_key=s.key AND c.run_id=%s
          ON CONFLICT(edition_id,source_entry_key) DO UPDATE SET original_text=EXCLUDED.original_text,candidate_id=EXCLUDED.candidate_id''',(identity,))
        conn.execute('''INSERT INTO dict.source_senses(source_entry_id,ordinal,source_label,definition_original)
          SELECT e.id,n.ordinality,n.value->>'definition_type_name',n.value->>'definition_elements'
          FROM dict.source_entries e JOIN ingest.candidates c ON e.candidate_id=c.id
          CROSS JOIN LATERAL jsonb_array_elements(c.payload->'notes') WITH ORDINALITY n(value,ordinality)
          WHERE c.run_id=%s AND n.value->>'definition_elements'<>''
          ON CONFLICT(source_entry_id,ordinal) DO UPDATE SET source_label=EXCLUDED.source_label,definition_original=EXCLUDED.definition_original''',(identity,))
        conn.execute('''INSERT INTO dict.citations(edition_id,page_id,span_start,span_end,quote,quote_sha256,canvas_id,source_url,verified)
          SELECT s.edition_id,p.id,(s.citation->'transcription_location'->'cells'->'definition'->>'start')::integer,
          (s.citation->'transcription_location'->'cells'->'definition'->>'end')::integer,
          s.raw_quote,s.quote_sha,s.citation->>'canvas_id',s.citation->>'source_url',false
          FROM krm_stage s JOIN ingest.pages p ON p.asset_id=%s AND p.provider_page_key='krm_main.tsv'
          ON CONFLICT(edition_id,page_id,span_start,span_end) DO NOTHING''',(asset,))
        # Full source-specific relations and row/field locations remain in candidates.
        conn.execute('CREATE TEMP TABLE krm_forms(key text,surface text,kind text) ON COMMIT DROP')
        with conn.cursor().copy('COPY krm_forms FROM STDIN') as copy:
            for e in entries:
                for form in public_entry(e,canvases,identity)['forms']:copy.write_row((e['entry_id'],form['text'],form['type']))
        conn.execute('''INSERT INTO dict.forms(lexeme_id,form_original,form_nfc,form_type,source_entry_id)
          SELECT e.lexeme_id,f.surface,normalize(f.surface,NFC),f.kind,e.id FROM krm_forms f
          JOIN krm_stage s ON s.key=f.key JOIN dict.source_entries e ON e.edition_id=s.edition_id AND e.source_entry_key=f.key
          ON CONFLICT(lexeme_id,form_original,form_type) DO NOTHING''')
    return {'run_id':identity,'status':'staged','entries':len(entries)}


def publish_krm(lock,entries,report):
    """Upsert this pinned dataset only, preserving every other source's entries."""
    sources,canvases=source_canvases(entries);identity=report['artifact_id']
    with connect(publisher=True) as conn:
        conn.execute('SELECT pg_advisory_xact_lock(724019)')
        if not conn.execute("SELECT id FROM ingest.extraction_runs WHERE id=%s AND state='validated'",(identity,)).fetchone():raise ValueError('Stage and validate KRM first')
        conn.execute('CREATE TEMP TABLE krm_public(lexeme_id bigint,detail jsonb,search_text text,forms text[]) ON COMMIT DROP')
        with conn.cursor().copy('COPY krm_public FROM STDIN') as copy:
            for e in entries:
                detail=public_entry(e,canvases,identity)
                text='\n'.join([e['headword'],e['entry_id'],e['main']['definition']]+[f['text'] for f in detail['forms']]+
                               [n['remarks'] for n in e['notes'] if n['remarks']])
                copy.write_row((int(detail['id']),Jsonb(detail),text,[f['text'] for f in detail['forms']]))
        conn.execute('''INSERT INTO published.entry_documents(lexeme_id,headword,reading,part_of_speech,forms,summary,search_text,sort_key,source_count)
          SELECT lexeme_id,detail->>'headword',detail->>'reading',NULL,forms,left(detail->>'original_text',240),search_text,coalesce(detail->>'reading',detail->>'headword'),1 FROM krm_public
          ON CONFLICT(lexeme_id) DO UPDATE SET headword=EXCLUDED.headword,reading=EXCLUDED.reading,forms=EXCLUDED.forms,summary=EXCLUDED.summary,search_text=EXCLUDED.search_text,sort_key=EXCLUDED.sort_key''')
        conn.execute('''INSERT INTO published.entry_details SELECT lexeme_id,detail FROM krm_public
          ON CONFLICT(lexeme_id) DO UPDATE SET detail=EXCLUDED.detail''')
        conn.execute('DELETE FROM published.lookup_forms WHERE lexeme_id IN (SELECT lexeme_id FROM krm_public)')
        conn.execute('''INSERT INTO published.lookup_forms(lexeme_id,surface,match_key,form_type,conjugation,provenance)
          SELECT k.lexeme_id,f->>'text',published.word_key(f->>'text'),f->>'type',NULL,
          jsonb_build_object('dataset','KRM','version','v1.2.7','entry_id',k.detail->'transcription'->>'entry_id','license',k.detail->'transcription'->'license')
          FROM krm_public k CROSS JOIN LATERAL jsonb_array_elements(k.detail->'forms') f
          WHERE char_length(f->>'text') BETWEEN 1 AND 32 ON CONFLICT DO NOTHING''')
        counts=Counter(e['source_id'] for e in entries)
        for pid,source in sources.items():
            detail={'id':pid,'title':'類聚名義抄（KRM翻刻）','author':'Ikeda, Shoju（翻刻データ）',
                    'edition_label':source['edition_label']+' · KRM v1.2.7','provider':'krm','external_id':pid,
                    'source_url':source['source_url'],'catalog_url':lock['source_url'],'iiif_manifest_url':source['iiif_manifest_url'],
                    'rights':LICENSE,'quality':None,'entry_count':counts[pid],'modern_entry_count':0,
                    'processing_notice':CREDIT+'。'+CHANGES+' OCR・AIによる抽出は行っていません。',
                    'transcription_version':'v1.2.7','attribution':CREDIT,'dataset_url':lock['source_url']}
            conn.execute('INSERT INTO published.sources VALUES(%s,%s) ON CONFLICT(id) DO UPDATE SET detail=EXCLUDED.detail',(int(pid),Jsonb(detail)))
            conn.execute('''INSERT INTO published.provisional_releases(source_id,artifact_id,detail) VALUES(%s,%s,%s)
              ON CONFLICT(source_id) DO UPDATE SET artifact_id=EXCLUDED.artifact_id,detail=EXCLUDED.detail''',
              (pid,identity,Jsonb({'kind':'structured_transcription','entries':counts[pid],'dataset':'KRM v1.2.7'})))
        versions=conn.execute('SELECT source_id,artifact_id FROM published.provisional_releases ORDER BY source_id').fetchall()
        conn.execute('''UPDATE published.release_info SET detail=detail||jsonb_build_object('version',%s::text,'published_at',now(),
          'entry_count',(SELECT count(*) FROM published.entry_details),
          'sense_count',(SELECT sum(jsonb_array_length(detail->'senses')) FROM published.entry_details),
          'sources',(SELECT jsonb_agg(id::text) FROM published.sources)) WHERE singleton''',(digest(canonical(versions)),))
    return {'version':'v1.2.7','entries':len(entries),'artifact_id':identity,'status':'published'}


def import_krm(publish=False,dry_run=False):
    lock,files,entries,report=prepare_krm()
    source_canvases(entries)
    if any(e.get('entry_id') for e in report['exceptions']):raise ValueError('Unresolved KRM entries; inspect extraction report')
    if dry_run:return report
    result=stage_krm(lock,files,entries,report)
    if publish:result=publish_krm(lock,entries,report)
    return result
