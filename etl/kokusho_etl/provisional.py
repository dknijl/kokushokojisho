"""Explicitly authorized provisional release; never claims human review."""
import gzip
import json
import re
from pathlib import Path
from psycopg.types.json import Jsonb
from .database import connect
from .providers import source_config,batch_for,artifact,check_rights
from .storage import canonical,digest,save_immutable
from .structured import ADAPTERS,VERSION,extract_dictionary
from .editorial import read_glosses,apply_glosses,all_citations,apply_forms,passage_entries


def evidence(row,quote,canvas,source):
    start=row['contents'].find(quote)
    if start<0 or row['contents'].find(quote,start+1)>=0:
        raise ValueError('Editorial evidence must occur exactly once: '+quote)
    return {'page_id':row['id'],'page':row['page'],'start':start,'end':start+len(quote),
            'quote':quote,'bbox':None,'canvas_id':canvas['@id']}


def prepare_source(pid):
    source=source_config('ndl',pid);check_rights(source)
    batch_id,batch=batch_for(source);check_rights(batch['source'])
    manifest=json.loads(artifact(batch,'manifest.json'))
    if manifest.get('@id')!=source['iiif_manifest_url']:
        raise ValueError('Source manifest identity mismatch')
    if source['rights']!='PDM' or [m['value'] for m in manifest.get('metadata',[]) if m['label']=='Access Restrictions']!=['PDM']:
        raise ValueError('Only verified NDL PDM sources may be published')
    rows=json.loads(artifact(batch,'fulltext.json'))['list']
    entries,unresolved=extract_dictionary(pid,rows,manifest)
    apply_glosses(entries,read_glosses(pid))
    apply_forms(entries,pid)
    entries.extend(passage_entries(pid,rows,manifest))
    rowmap={r['page']:r for r in rows}
    canvases={int(c['label']):c for c in manifest['sequences'][0]['canvases']}
    seeds=json.loads(Path('data/editorial/reader-seeds.json').read_text())
    for seed in seeds:
        if seed['source_id']!=pid:continue
        row=rowmap[seed['page']];canvas=canvases[seed['page']]
        citation=evidence(row,seed['quote'],canvas,source)
        forms=[]
        for form in seed['forms']:
            proof=evidence(row,form['quote'],canvas,source)
            if form['text'] not in proof['quote']:raise ValueError('Form absent from evidence')
            forms.append({**form,'evidence':proof})
        # Stable editorial identity is distinct from automatic boundary extraction.
        entries.append(dict(id=f"editorial:{pid}:{seed['page']}:{seed['reading']}",source_id=pid,page=seed['page'],headword=seed['headword'],reading=seed['reading'],
          part_of_speech=seed['part_of_speech'],original_text=seed['quote'],citations=[citation],forms=forms,
          senses=[{'definition_original':seed['quote'],'definition_modern':seed['modern']}],status='ai_draft',ocr_status='uncorrected',parser_version=VERSION))
    by_id={r['id']:r for r in rows}
    for entry in entries:
        for c in all_citations(entry):
            if by_id[c['page_id']]['contents'][c['start']:c['end']]!=c['quote']:
                raise ValueError('Citation mismatch')
    result={'source_id':pid,'source':source,'batch_id':batch_id,'artifact_sha256':batch['files']['fulltext.json']['sha256'],
            'parser_version':VERSION,'parser_sha256':digest(Path('etl/kokusho_etl/structured.py').read_bytes()),'entries':entries,'unresolved':unresolved}
    identity=digest(canonical(result));path=Path('data/processed/structured')/(identity+'.json')
    save_immutable(path,canonical(result))
    return result,identity


def public_detail(entry,source,identity):
    # Numeric 60-bit content-independent stable IDs coexist with legacy sequences.
    identifier=str(int(digest(('ndl-provisional:'+entry['id']).encode())[:15],16))
    def citations_for(segments):
        return [{'id':str(i+1),'source_id':source['id'],'title':source['title'],'edition_label':source['edition_label'],
          'page':c['page'],'quote':c['quote'],'span_start':c['start'],'span_end':c['end'],'bbox':c['bbox'],
          'source_url':f"https://dl.ndl.go.jp/pid/{source['id']}/1/{c['page']}",
          'canvas_id':c.get('canvas_id'),
          'rights':source['rights']} for i,c in enumerate(segments)]
    # Use verified manifest canvas IDs supplied by the published OCR collection below.
    senses=[{'id':str(i+1),'definition_original':s['definition_original'],'definition_modern':s.get('definition_modern',''),
      'source_label':s.get('label'),'ocr_status':'uncorrected','review_status':'provisional',
      'modernization_status':'ai_draft' if s.get('definition_modern') else 'not_created','extraction_status':'machine_extracted',
      'citations':citations_for(s.get('citations',entry['citations']))} for i,s in enumerate(entry['senses'])]
    return {'id':identifier,'headword':entry['headword'],'reading':entry['reading'],'part_of_speech':entry['part_of_speech'],
      'forms':entry.get('forms',[]),'senses':senses,'examples':[],'original_text':entry['original_text'],
      'extraction_id':entry['id'],'artifact_id':identity,'publication_status':'provisional'}


def read_structured_artifact(folder,identity):
    """The artifact ID always covers the original uncompressed bytes."""
    if not re.fullmatch('[a-f0-9]{64}',identity):
        raise ValueError('Invalid extraction identity')
    path=folder/(identity+'.json')
    if path.exists():
        raw=path.read_bytes()
    else:
        with gzip.open(path.with_suffix('.json.gz'),'rb') as stream:
            raw=stream.read()
    if digest(raw)!=identity:
        raise ValueError('Retained extraction checksum mismatch')
    return raw


def retained_source(pid,identity):
    """Replay immutable extraction only while its exact raw source is available."""
    raw=read_structured_artifact(Path('data/processed/structured'),identity)
    result=json.loads(raw)
    if result['source_id']!=pid:raise ValueError('Retained extraction belongs to another source')
    source=source_config('ndl',pid);check_rights(source);check_rights(result['source'])
    _,batch=batch_for(source)
    fulltext=artifact(batch,'fulltext.json')
    manifest=json.loads(artifact(batch,'manifest.json'))
    if source['rights']!='PDM' or [m['value'] for m in manifest.get('metadata',[]) if m['label']=='Access Restrictions']!=['PDM']:
        raise ValueError('Source no longer satisfies PDM policy')
    if digest(fulltext)!=result['artifact_sha256']:
        raise ValueError('Retained extraction needs its original OCR source')
    rows={row['id']:row for row in json.loads(fulltext)['list']}
    for entry in result['entries']:
        for citation in all_citations(entry):
            if rows[citation['page_id']]['contents'][citation['start']:citation['end']]!=citation['quote']:
                raise ValueError('Retained citation mismatch')
    return result,identity


def publish_source(pid,retained=None):
    policy=json.loads(Path('data/editorial/publication-policy.json').read_text())
    if policy.get('mode')!='provisional' or policy.get('authorized_by')!='user':
        raise ValueError('Explicit user authorization for provisional publication required')
    result,identity=retained_source(pid,retained) if retained else prepare_source(pid)
    with connect(publisher=True) as conn:
        conn.execute('SELECT pg_advisory_xact_lock(724019)')
        if pid=='992954' and conn.execute("SELECT 1 FROM published.provisional_releases WHERE source_id='ninjal-genkai'").fetchone():
            raise ValueError('Genkai has pinned NINJAL bindings; reconcile the index bindings before replacing its OCR artifact')
        source=conn.execute('SELECT detail FROM published.ocr_sources WHERE id=%s',(pid,)).fetchone()
        if not source or source['detail']['artifact_sha256']!=result['artifact_sha256']:raise ValueError('Public OCR source differs from extraction')
        source=source['detail'];source={**source,'quality':None,'publication_status':'provisional',
          'entry_count':len(result['entries']),
          'modern_entry_count':sum(any(s.get('definition_modern') for s in entry['senses']) for entry in result['entries']),
          'processing_notice':'NDLのPDM資料を機械抽出しています。未校正です。現代語説明のある項目はAIによる説明案で、人による審査は未実施です。国立国会図書館による編集ではありません。'}
        pages={r['page']:r['canvas_id'] for r in conn.execute('SELECT page,canvas_id FROM published.ocr_pages WHERE source_id=%s',(pid,))}
        old=conn.execute("SELECT lexeme_id FROM published.entry_details WHERE detail->>'publication_status'='provisional' AND detail->'senses'->0->'citations'->0->>'source_id'=%s",(pid,)).fetchall()
        old_ids=[r['lexeme_id'] for r in old]
        conn.execute('DELETE FROM published.entry_details WHERE lexeme_id=ANY(%s)',(old_ids,))
        conn.execute('DELETE FROM published.entry_documents WHERE lexeme_id=ANY(%s)',(old_ids,))
        details=[];documents=[];forms=[];excluded=0
        for entry in result['entries']:
            detail=public_detail(entry,source,identity)
            for sense in detail['senses']:
                for c in sense['citations']:c['canvas_id']=pages[c['page']]
            details.append((int(detail['id']),Jsonb(detail)))
            entry_forms=[{'text':entry['headword'],'type':'headword'},{'text':entry['reading'],'type':'reading'}]+entry.get('forms',[])
            text='\n'.join([entry['headword'],entry['reading'],entry['original_text']]+[s['definition_modern'] for s in detail['senses']]+[f['text'] for f in entry_forms])
            summary=detail['senses'][0]['definition_modern'] or detail['senses'][0]['definition_original'][:240]
            documents.append((int(detail['id']),entry['headword'],entry['reading'],entry['part_of_speech'],[f['text'] for f in entry_forms],summary,text,entry['reading'],1))
            for form in entry_forms:
                if not 1<=len(form['text'])<=32:excluded+=1;continue
                forms.append((int(detail['id']),form['text'],form['type'],form.get('conjugation'),Jsonb(form.get('evidence',{'artifact_id':identity,'entry_key':entry['id']}))))
        with conn.cursor().copy('COPY published.entry_documents(lexeme_id,headword,reading,part_of_speech,forms,summary,search_text,sort_key,source_count) FROM STDIN') as copy:
            for row in documents:copy.write_row(row)
        with conn.cursor().copy('COPY published.entry_details(lexeme_id,detail) FROM STDIN') as copy:
            for row in details:copy.write_row(row)
        conn.execute('CREATE TEMP TABLE stage_forms(lexeme_id bigint,surface text,form_type text,conjugation text,provenance jsonb) ON COMMIT DROP')
        with conn.cursor().copy('COPY stage_forms FROM STDIN') as copy:
            for row in forms:copy.write_row(row)
        conn.execute('''INSERT INTO published.lookup_forms SELECT lexeme_id,surface,published.word_key(surface),form_type,conjugation,provenance FROM stage_forms ON CONFLICT DO NOTHING''')
        conn.execute('INSERT INTO published.sources VALUES(%s,%s) ON CONFLICT(id) DO UPDATE SET detail=EXCLUDED.detail',(int(pid),Jsonb(source)))
        conn.execute('INSERT INTO published.provisional_releases(source_id,artifact_id,detail) VALUES(%s,%s,%s) ON CONFLICT(source_id) DO UPDATE SET artifact_id=EXCLUDED.artifact_id,detail=EXCLUDED.detail',
          (pid,identity,Jsonb({'entries':len(details),'quarantined':len(result['unresolved']),'excluded_forms':excluded})))
        versions=conn.execute('SELECT source_id,artifact_id FROM published.provisional_releases ORDER BY source_id').fetchall()
        version=digest(canonical(versions))
        conn.execute("""UPDATE published.release_info SET detail=detail||jsonb_build_object('version',%s::text,'publication_status','provisional','published_at',now(),
        'entry_count',(SELECT count(*) FROM published.entry_details),'sense_count',(SELECT sum(jsonb_array_length(detail->'senses')) FROM published.entry_details),
        'sources',(SELECT jsonb_agg(id::text) FROM published.sources)) WHERE singleton""",(version,))
    return {'source_id':pid,'artifact_id':identity,'entries':len(details),'quarantined':len(result['unresolved']),'excluded_forms':excluded}
