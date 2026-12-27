"""Build, validate and switch all public projections in one transaction."""
import datetime as dt
from pathlib import Path
from psycopg.types.json import Jsonb
from .database import connect
from .providers import check_rights, safe_url, source_config
from .storage import canonical, digest, load_json


def check_quality(source, directory=Path('data/reviews')):
    path = directory / f"{source['provider']}-{source['external_id']}-quality.json"
    if not path.exists():
        raise ValueError(f'Human quality report required: {path}')
    report = load_json(path)
    required = (report.get('reviewer'),report.get('reviewed_at'), report.get('asset_hash'),
                report.get('gold_pages',0)>=30, report.get('reviewed_senses',0)>=200,
                report.get('boundary_precision',0)>=.95, report.get('boundary_recall',0)>=.95,
                report.get('headword_accuracy',0)>=.98, report.get('serious_errors')==0,
                isinstance(report.get('cer'), (int,float)), report.get('approved') is True)
    if not all(required):
        raise ValueError(f'Quality report does not satisfy the publication gate: {path}')
    return report


def build_snapshot(conn):
    senses = conn.execute('''SELECT s.*,l.headword,l.reading,l.part_of_speech,l.status,
      se.edition_id,se.original_text,se.ocr_status,ss.definition_original,ss.source_label
      FROM dict.senses s JOIN dict.lexemes l ON l.id=s.lexeme_id
      JOIN dict.source_senses ss ON ss.id=s.source_sense_id
      JOIN dict.source_entries se ON se.id=ss.source_entry_id
      WHERE s.review_status='approved' AND l.status='approved' ORDER BY s.lexeme_id,s.ordinal,s.id''').fetchall()
    if not senses:
        raise ValueError('No approved senses; nothing will be published')
    source_rows = conn.execute('''SELECT e.*,w.title,w.author,a.manifest,a.rights_status,a.sha256
      FROM dict.editions e JOIN dict.works w ON w.id=e.work_id JOIN ingest.source_assets a ON a.id=e.asset_id''').fetchall()
    sources = {s['id']:s for s in source_rows}
    used = {s['edition_id'] for s in senses}
    public_sources = []
    for edition_id in sorted(used):
        source = sources[edition_id]
        current = source_config(source['provider'],source['external_id'])
        check_rights(current)
        check_rights(source['manifest'])
        if source['rights_status']!='approved':
            raise ValueError('Canonical source rights are not approved')
        quality = check_quality(current)
        if quality['asset_hash'] != source['sha256']:
            raise ValueError('Quality review belongs to a different source artifact')
        public_sources.append({'id':str(edition_id),'title':source['title'],'author':source['author'],
          'edition_label':source['edition_label'],'provider':source['provider'],'external_id':source['external_id'],
          'source_url':safe_url(source['source_url']),'catalog_url':safe_url(source['catalog_url']),
          'iiif_manifest_url':safe_url(source['iiif_manifest_url']) if source['iiif_manifest_url'] else None,
          'rights':source['rights'],'quality':quality,
          'processing_notice':'原資料のOCRを加工・構造化し、現代語の説明を付しています。国立国会図書館による編集ではありません。PDM資料は自由に二次利用できます。'})
    evidence_rows = conn.execute('''SELECT ev.*,c.*,p.raw_text,p.seq,p.provider_page_key,ss.definition_original
      FROM dict.sense_evidence ev JOIN dict.citations c ON c.id=ev.citation_id
      JOIN ingest.pages p ON p.id=c.page_id JOIN dict.source_senses ss ON ss.id=ev.source_sense_id
      WHERE ev.verified AND c.verified ORDER BY ev.sense_id,p.seq,c.span_start''').fetchall()
    evidence = {}
    for item in evidence_rows:
        if item['raw_text'][item['span_start']:item['span_end']] != item['quote'] or digest(item['quote'].encode()) != item['quote_sha256']:
            raise ValueError('Citation no longer matches its source')
        source = sources[item['edition_id']]
        evidence.setdefault(item['sense_id'],[]).append({'id':str(item['id']),'source_sense_id':str(item['source_sense_id']),
          'source_id':str(item['edition_id']),'title':source['title'],'edition_label':source['edition_label'],
          'page':item['seq'],'page_key':item['provider_page_key'],'quote':item['quote'],'span_start':item['span_start'],
          'span_end':item['span_end'],'source_url':safe_url(item['source_url']),
          'canvas_id':safe_url(item['canvas_id']) if item['canvas_id'] else None,
          'bbox':None, 'region_status':'unverified', 'rights':source['rights']})
    form_rows = conn.execute('SELECT * FROM dict.forms ORDER BY id').fetchall()
    forms = {}
    for form in form_rows:
        forms.setdefault(form['lexeme_id'],[]).append({'text':form['form_original'],'type':form['form_type']})
    details = {}
    for sense in senses:
        citations = evidence.get(sense['id'],[])
        if not citations or not any(c['source_sense_id']==str(sense['source_sense_id']) for c in citations):
            raise ValueError('Approved sense lacks verified evidence')
        if sense['ocr_status']!='human_verified' or not sense['reviewer']:
            raise ValueError('Approved source entry lacks human verification')
        lexeme = sense['lexeme_id']
        detail = details.setdefault(lexeme, {'id':str(lexeme),'headword':sense['headword'],'reading':sense['reading'],
          'part_of_speech':sense['part_of_speech'],'forms':forms.get(lexeme,[]),'senses':[],'examples':[]})
        detail['senses'].append({'id':str(sense['id']),'definition_modern':sense['definition_modern'],
          'definition_original':sense['definition_original'],'source_label':sense['source_label'],
          'ocr_status':sense['ocr_status'],'extraction_status':'machine_extracted','review_status':'human_verified',
          'modernization_status':'reviewed','version':sense['version'],'citations':citations})
    examples = []
    for ex in conn.execute('''SELECT ex.*,c.quote AS source_quote,c.source_url,c.verified,c.edition_id
      FROM dict.examples ex JOIN dict.citations c ON c.id=ex.citation_id WHERE ex.review_status='approved' ORDER BY ex.id'''):
        if ex['lexeme_id'] not in details:
            continue
        if not ex['verified'] or ex['quote'] not in ex['source_quote'] or ex['edition_id'] not in used:
            raise ValueError('Example evidence is not approved')
        if ex['sense_id'] and not any(s['id']==str(ex['sense_id']) for s in details[ex['lexeme_id']]['senses']):
            raise ValueError('Example belongs to an unpublished sense')
        detail = {'id':str(ex['id']),'lexeme_id':str(ex['lexeme_id']), 'sense_id':str(ex['sense_id']) if ex['sense_id'] else None,
                  'quote':ex['quote'],'source_url':safe_url(ex['source_url'])}
        examples.append({'example_id':ex['id'],'lexeme_id':ex['lexeme_id'],'quote':ex['quote'],'search_text':ex['quote'],'detail':detail})
        details[ex['lexeme_id']]['examples'].append(detail)
    documents = []
    for lexeme, detail in details.items():
        text = [detail['headword'],detail['reading'] or '']+[f['text'] for f in detail['forms']]
        text += [s[k] for s in detail['senses'] for k in ('definition_modern','definition_original')]
        source_ids = {c['source_id'] for s in detail['senses'] for c in s['citations']}
        documents.append({'lexeme_id':lexeme,'headword':detail['headword'],'reading':detail['reading'],
          'part_of_speech':detail['part_of_speech'],'forms':[f['text'] for f in detail['forms']],
          'summary':detail['senses'][0]['definition_modern'],'search_text':'\n'.join(text),
          'sort_key':detail['reading'] or detail['headword'],'source_count':len(source_ids)})
    return {'documents':documents,'details':list(details.values()),'examples':examples,'sources':public_sources}


def snapshot_forms(details):
    for detail in details:
        forms = [{'text': detail['headword'], 'type': 'headword'}]
        if detail.get('reading'):
            forms.append({'text': detail['reading'], 'type': 'reading'})
        for form in forms + detail['forms']:
            if 1 <= len(form['text']) <= 32:
                yield (int(detail['id']), form['text'], form['type'], form.get('conjugation'),
                       Jsonb(form.get('evidence', {})))


def switch_snapshot(conn, snapshot, version):
    # Preserve table/index identities, permissions and PostgREST's schema cache.
    conn.execute('DELETE FROM published.example_documents')
    conn.execute('DELETE FROM published.entry_details')
    conn.execute('DELETE FROM published.entry_documents')
    conn.execute('DELETE FROM published.sources')
    with conn.cursor().copy("""COPY published.entry_documents
            (lexeme_id,headword,reading,part_of_speech,forms,summary,search_text,sort_key,source_count)
            FROM STDIN""") as stream:
        for row in snapshot['documents']:
            stream.write_row((row['lexeme_id'], row['headword'], row['reading'], row['part_of_speech'],
                              row['forms'], row['summary'], row['search_text'], row['sort_key'], row['source_count']))
    with conn.cursor().copy('COPY published.entry_details(lexeme_id,detail) FROM STDIN') as stream:
        for detail in snapshot['details']:
            stream.write_row((int(detail['id']), Jsonb(detail)))
    # Keep the original first-wins order when a form repeats the headword.
    conn.execute("""CREATE TEMP TABLE snapshot_forms (
        seq bigint, lexeme_id bigint, surface text, form_type text, conjugation text, provenance jsonb
    ) ON COMMIT DROP""")
    with conn.cursor().copy('COPY snapshot_forms FROM STDIN') as stream:
        for seq, form in enumerate(snapshot_forms(snapshot['details'])):
            stream.write_row((seq, *form))
    conn.execute("""INSERT INTO published.lookup_forms
        (lexeme_id,surface,match_key,form_type,conjugation,provenance)
        SELECT lexeme_id,surface,published.word_key(surface),form_type,conjugation,provenance
        FROM snapshot_forms ORDER BY seq ON CONFLICT DO NOTHING""")
    with conn.cursor().copy("""COPY published.example_documents
            (example_id,lexeme_id,quote,search_text,detail) FROM STDIN""") as stream:
        for example in snapshot['examples']:
            stream.write_row((example['example_id'], example['lexeme_id'], example['quote'],
                              example['search_text'], Jsonb(example['detail'])))
    with conn.cursor().copy('COPY published.sources(id,detail) FROM STDIN') as stream:
        for source in snapshot['sources']:
            stream.write_row((int(source['id']), Jsonb(source)))
    info = {'version':version,'published_at':dt.datetime.now(dt.timezone.utc).isoformat(),'schema_version':1,
            'entry_count':len(snapshot['documents']),'sense_count':sum(len(d['senses']) for d in snapshot['details']),
            'example_count':len(snapshot['examples']),'sources':[s['id'] for s in snapshot['sources']]}
    conn.execute('UPDATE published.release_info SET detail=%s WHERE singleton',(Jsonb(info),))
    return info


def publish(run_id, dry_run=False):
    with connect(publisher=True) as conn:
        conn.execute('SELECT pg_advisory_xact_lock(724019)')
        run = conn.execute('SELECT state FROM ingest.extraction_runs WHERE id=%s',(run_id,)).fetchone()
        if not run or run['state']!='reviewed':
            raise ValueError('Run must be reviewed before publication')
        snapshot = build_snapshot(conn)
        version = digest(canonical(snapshot))
        old = conn.execute('SELECT detail FROM published.release_info').fetchone()['detail']
        report = {'version':version,'previous_version':old['version'],'old_entries':old['entry_count'],
                  'new_entries':len(snapshot['documents']),'dry_run':dry_run}
        if dry_run or old['version']==version:
            return report
        conn.execute('INSERT INTO ingest.releases(id,snapshot,reason) VALUES(%s,%s,%s) ON CONFLICT(id) DO NOTHING',
                     (version,Jsonb(snapshot),'Reviewed publication from run '+run_id))
        switch_snapshot(conn,snapshot,version)
        return report


def rollback(version):
    with connect(publisher=True) as conn:
        conn.execute('SELECT pg_advisory_xact_lock(724019)')
        row = conn.execute('SELECT snapshot FROM ingest.releases WHERE id=%s',(version,)).fetchone()
        if not row:
            raise ValueError('Unknown retained release')
        for source in row['snapshot']['sources']:
            current = source_config(source['provider'],source['external_id'])
            check_rights(current)
            quality = check_quality(current)
            if quality['asset_hash'] != source['quality']['asset_hash']:
                raise ValueError('Retained release requires a quality review for its original artifact')
        return switch_snapshot(conn,row['snapshot'],version)
