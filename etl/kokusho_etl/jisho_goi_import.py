"""Atomic COPY staging/publication of public transcription records and exceptions."""
from psycopg.types.json import Jsonb
from .database import connect
from .jisho_goi import prepare_public_tables,public_entry,search_forms,load_object,VERSION,LICENSE,CHANGES
from .storage import canonical,digest


def stage_tables(lock,html,table,entries,report,canvases):
    """Store raw HTML, reproducible visible text, canonical entries and exceptions."""
    identity=report['artifact_id'];dataset=report['dataset'];source=lock['datasets'][dataset]
    parameters={'source':source,'snapshot_date':lock['snapshot_date'],'counts':report}
    text_key='visible-table-'+table['text_sha256']+'.txt'
    with connect() as conn:
        conn.execute('SELECT pg_advisory_xact_lock(724019)')
        previous=conn.execute('SELECT parameters FROM ingest.extraction_runs WHERE id=%s',(identity,)).fetchone()
        if previous:
            if previous['parameters']!=parameters:raise ValueError('Public transcription run conflict')
            return
        asset=conn.execute('''INSERT INTO ingest.source_assets(provider,external_id,edition_label,manifest,rights_status,rights_checked_at,rights_checked_by,sha256,acquired_at)
          VALUES('jisho_goi',%s,%s,%s,'approved',now(),'Work-specific CC BY 4.0; linked NDL manifests PDM',%s,now())
          ON CONFLICT(provider,external_id,edition_label,sha256) DO UPDATE SET manifest=EXCLUDED.manifest RETURNING id''',
          (dataset,source['version'],Jsonb(lock),source['sha256'])).fetchone()['id']
        conn.execute('CREATE TEMP TABLE transcription_pages(asset_id bigint,provider_page_key text,seq int,raw_text text,layout_json jsonb) ON COMMIT DROP')
        with conn.cursor().copy('COPY transcription_pages FROM STDIN') as copy:
            for i,(name,text) in enumerate([('results.html',html),(text_key,table['text']),('rights.html',load_object(source['rights_page_sha256']).decode())],1):
                copy.write_row((asset,name,i,text,Jsonb({'format':'html' if name.endswith('.html') else 'visible_table_text','sha256':digest(text.encode())})))
        conn.execute('INSERT INTO ingest.pages(asset_id,provider_page_key,seq,raw_text,layout_json) SELECT * FROM transcription_pages ON CONFLICT(asset_id,provider_page_key) DO NOTHING')
        conn.execute("INSERT INTO ingest.extraction_runs(id,asset_id,parser_version,schema_version,parameters,state) VALUES(%s,%s,%s,2,%s,'validated')",(identity,asset,VERSION,Jsonb(parameters)))
        with conn.cursor().copy('COPY ingest.candidates(run_id,source_entry_key,payload,payload_hash) FROM STDIN') as copy:
            for e in entries:copy.write_row((identity,e['key'],Jsonb(e),digest(canonical(e))))
            for error in report['exceptions']:
                key='quarantine:'+digest(canonical(error['row']))
                copy.write_row((identity,key,Jsonb(error),digest(canonical(error))))
        with conn.cursor().copy('COPY ingest.extraction_errors(run_id,ordinal,reason,payload) FROM STDIN') as copy:
            for i,error in enumerate(report['exceptions'],1):copy.write_row((identity,i,error['reason'],Jsonb(error)))
        work=conn.execute('''INSERT INTO dict.works(title,author,source_key) VALUES(%s,%s,%s)
          ON CONFLICT(source_key) DO UPDATE SET title=EXCLUDED.title RETURNING id''',(source['title'],source['creator'],'jisho-goi:'+dataset)).fetchone()['id']
        editions={}
        for pid in report['edition_counts']:
            edition=lock['manifests'][pid]
            editions[pid]=conn.execute('''INSERT INTO dict.editions(work_id,asset_id,provider,external_id,edition_label,rights,source_url,catalog_url,iiif_manifest_url)
              VALUES(%s,%s,'jisho_goi',%s,%s,%s,%s,%s,%s)
              ON CONFLICT(provider,external_id,edition_label) DO UPDATE SET asset_id=EXCLUDED.asset_id RETURNING id''',
              (work,asset,pid,edition['edition_label']+' · '+source['version'],Jsonb(LICENSE),'https://dl.ndl.go.jp/pid/'+pid,source['url'],edition['url'])).fetchone()['id']
        conn.execute('''CREATE TEMP TABLE transcription_entries(key text,stable_key text,edition_id bigint,headword text,reading text,
          original_text text,note text,quote text,start_pos int,end_pos int,canvas text,url text,quote_sha text) ON COMMIT DROP''')
        with conn.cursor().copy('COPY transcription_entries FROM STDIN') as copy:
            for e in entries:
                detail=public_entry(e,source,lock,table,canvases,identity)
                for c in detail['source_transcription']['citations']:
                    copy.write_row((e['key'],'jisho-goi:'+e['key'],editions[c['source_id']],e['headword'],e['reading'] or None,
                                    detail['original_text'],e['note'],c['quote'],c['span_start'],c['span_end'],c['canvas_id'],c['source_url'],digest(c['quote'].encode())))
        conn.execute('''INSERT INTO dict.lexemes(stable_key,headword,reading) SELECT DISTINCT stable_key,headword,reading FROM transcription_entries
          ON CONFLICT(stable_key) DO NOTHING''')
        conn.execute('''INSERT INTO dict.source_entries(edition_id,lexeme_id,source_entry_key,headword_original,reading_original,original_text,ocr_status,candidate_id)
          SELECT s.edition_id,l.id,s.key,s.headword,s.reading,s.original_text,'not_applicable',c.id
          FROM transcription_entries s JOIN dict.lexemes l USING(stable_key) JOIN ingest.candidates c ON c.run_id=%s AND c.source_entry_key=s.key
          ON CONFLICT(edition_id,source_entry_key) DO UPDATE SET candidate_id=EXCLUDED.candidate_id''',(identity,))
        conn.execute('''INSERT INTO dict.source_senses(source_entry_id,ordinal,source_label,definition_original)
          SELECT e.id,1,'注文（公開翻刻）',s.note FROM transcription_entries s
          JOIN dict.source_entries e ON e.edition_id=s.edition_id AND e.source_entry_key=s.key WHERE s.note<>''
          ON CONFLICT(source_entry_id,ordinal) DO UPDATE SET definition_original=EXCLUDED.definition_original''')
        conn.execute('''INSERT INTO dict.citations(edition_id,page_id,span_start,span_end,quote,quote_sha256,canvas_id,source_url,verified)
          SELECT s.edition_id,p.id,s.start_pos,s.end_pos,s.quote,s.quote_sha,s.canvas,s.url,false
          FROM transcription_entries s CROSS JOIN ingest.pages p WHERE p.asset_id=%s AND p.provider_page_key=%s
          ON CONFLICT(edition_id,page_id,span_start,span_end) DO NOTHING''',(asset,text_key))
        conn.execute('CREATE TEMP TABLE transcription_forms(key text,surface text,kind text) ON COMMIT DROP')
        with conn.cursor().copy('COPY transcription_forms FROM STDIN') as copy:
            for e in entries:
                for f in search_forms(e):copy.write_row((e['key'],f['text'],f['type']))
        conn.execute('''INSERT INTO dict.forms(lexeme_id,form_original,form_nfc,form_type,source_entry_id)
          SELECT e.lexeme_id,f.surface,normalize(f.surface,NFC),f.kind,e.id FROM transcription_forms f
          JOIN transcription_entries s ON s.key=f.key JOIN dict.source_entries e ON e.edition_id=s.edition_id AND e.source_entry_key=s.key
          ON CONFLICT(lexeme_id,form_original,form_type) DO NOTHING''')


def publish_tables(lock,table,entries,report,canvases):
    """Publish this fixed dataset only; preserve other dictionaries and stable IDs."""
    identity=report['artifact_id'];dataset=report['dataset'];source=lock['datasets'][dataset]
    with connect(publisher=True) as conn:
        conn.execute('SELECT pg_advisory_xact_lock(724019)')
        if not conn.execute("SELECT id FROM ingest.extraction_runs WHERE id=%s AND state='validated'",(identity,)).fetchone():raise ValueError('Stage public transcription first')
        conn.execute('CREATE TEMP TABLE transcription_public(id bigint,detail jsonb,search_text text,forms text[],summary text,source_count int) ON COMMIT DROP')
        with conn.cursor().copy('COPY transcription_public FROM STDIN') as copy:
            for e in entries:
                d=public_entry(e,source,lock,table,canvases,identity);forms=[f['text'] for f in d['forms']]
                summary=e['note'][:240] or '公開翻刻の見出し・読み。この項目の注文は公開データにありません。'
                copy.write_row((int(d['id']),Jsonb(d),'\n'.join(forms+[d['original_text']]),forms,summary,len(e['locations'])))
        if conn.execute("SELECT 1 FROM transcription_public s JOIN published.entry_details d ON d.lexeme_id=s.id WHERE d.detail->>'extraction_id' IS DISTINCT FROM s.detail->>'extraction_id' LIMIT 1").fetchone():raise ValueError('Public identity collision')
        conn.execute('''INSERT INTO published.entry_documents(lexeme_id,headword,reading,part_of_speech,forms,summary,search_text,sort_key,source_count)
          SELECT id,detail->>'headword',detail->>'reading',NULL,forms,summary,search_text,coalesce(detail->>'reading',detail->>'headword'),source_count FROM transcription_public
          ON CONFLICT(lexeme_id) DO UPDATE SET headword=EXCLUDED.headword,reading=EXCLUDED.reading,forms=EXCLUDED.forms,summary=EXCLUDED.summary,search_text=EXCLUDED.search_text,sort_key=EXCLUDED.sort_key,source_count=EXCLUDED.source_count''')
        conn.execute('INSERT INTO published.entry_details SELECT id,detail FROM transcription_public ON CONFLICT(lexeme_id) DO UPDATE SET detail=EXCLUDED.detail')
        conn.execute('DELETE FROM published.lookup_forms WHERE lexeme_id IN (SELECT id FROM transcription_public)')
        conn.execute('''INSERT INTO published.lookup_forms(lexeme_id,surface,match_key,form_type,conjugation,provenance)
          SELECT id,f->>'text',published.word_key(f->>'text'),f->>'type',NULL,jsonb_build_object('artifact_id',%s::text,'source_key',detail->>'extraction_id')
          FROM transcription_public CROSS JOIN LATERAL jsonb_array_elements(detail->'forms') f
          WHERE char_length(f->>'text') BETWEEN 1 AND 32 ON CONFLICT DO NOTHING''',(identity,))
        for pid,count in report['edition_counts'].items():
            prior=conn.execute('SELECT detail FROM published.sources WHERE id=%s',(int(pid),)).fetchone()
            if prior and prior['detail']['provider']!='jisho_goi':raise ValueError('Existing source belongs to another publication')
            edition=lock['manifests'][pid]
            notice=f'辞書語彙データベースの公開翻刻 {source["version"]}（{lock["snapshot_date"]}取得）。公開範囲の項目だけを収録し、空欄は補っていません。辞書全巻の翻刻完了や現代語説明を意味しません。'+CHANGES
            detail={'id':pid,'title':source['title']+'（公開翻刻）','author':source['creator'],'edition_label':edition['edition_label'],
                    'provider':'jisho_goi','external_id':pid,'source_url':'https://dl.ndl.go.jp/pid/'+pid,'catalog_url':source['url'],
                    'iiif_manifest_url':edition['url'],'rights':LICENSE,'quality':None,'entry_count':count,'modern_entry_count':0,
                    'processing_notice':notice,'transcription_version':source['version'],'attribution':source['creator'],'dataset_url':source['url']}
            conn.execute('INSERT INTO published.sources VALUES(%s,%s) ON CONFLICT(id) DO UPDATE SET detail=EXCLUDED.detail',(int(pid),Jsonb(detail)))
        conn.execute('''INSERT INTO published.provisional_releases VALUES(%s,%s,%s)
          ON CONFLICT(source_id) DO UPDATE SET artifact_id=EXCLUDED.artifact_id,detail=EXCLUDED.detail''',('jisho-goi:'+dataset,identity,Jsonb(report)))
        versions=conn.execute('SELECT source_id,artifact_id FROM published.provisional_releases ORDER BY source_id').fetchall()
        conn.execute("""UPDATE published.release_info SET detail=detail||jsonb_build_object('version',%s::text,'published_at',now(),
          'entry_count',(SELECT count(*) FROM published.entry_details),'sense_count',(SELECT sum(jsonb_array_length(detail->'senses')) FROM published.entry_details),
          'sources',(SELECT jsonb_agg(id::text) FROM published.sources)) WHERE singleton""",(digest(canonical(versions)),))
    return {k:v for k,v in report.items() if k!='exceptions'}|{'quarantined':len(report['exceptions']),'status':'published'}


def import_tables(dataset,publish=False,dry_run=False):
    lock,html,table,entries,report,canvases=prepare_public_tables(dataset)
    if dry_run:return report
    stage_tables(lock,html,table,entries,report,canvases)
    if publish:return publish_tables(lock,table,entries,report,canvases)
    return {**report,'status':'staged'}
