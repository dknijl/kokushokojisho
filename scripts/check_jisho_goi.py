"""Real corpus checks from pinned public HTML through canonical DB and public RPCs."""
import json
import urllib.request
from pathlib import Path
from kokusho_etl.jisho_goi import prepare_public_tables,public_entry,LICENSE
from kokusho_etl.database import connect


def rpc(name,body):
    req=urllib.request.Request('http://api:3000/rpc/'+name,data=json.dumps(body).encode(),headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=30) as response:return json.load(response)

reports=[]
for dataset in ['jiruisho','bunmei']:
    lock,html,table,entries,report,canvases=prepare_public_tables(dataset)
    identity=report['artifact_id']
    with connect() as conn:
        assert conn.execute('SELECT count(*) AS n FROM ingest.candidates WHERE run_id=%s',(identity,)).fetchone()['n']==report['source_rows']
        assert conn.execute('SELECT count(*) AS n FROM ingest.extraction_errors WHERE run_id=%s',(identity,)).fetchone()['n']==1
        rows=conn.execute('''SELECT e.source_entry_key,c.payload,e.original_text,d.external_id FROM dict.source_entries e
          JOIN dict.editions d ON d.id=e.edition_id JOIN ingest.candidates c ON c.id=e.candidate_id WHERE c.run_id=%s''',(identity,)).fetchall()
        assert len(rows)==sum(report['edition_counts'].values())
        assert len({r['source_entry_key'] for r in rows})==report['entries']
        for r in rows:
            p=r['payload']['row'];assert table['text'][p['start']:p['end']]==r['original_text']
            for reading in r['payload']['readings']:
                assert table['text'][reading['start']:reading['end']]==reading['original']
        source_senses=conn.execute('''SELECT count(*) AS n FROM dict.source_senses s JOIN dict.source_entries e ON e.id=s.source_entry_id
          JOIN ingest.candidates c ON c.id=e.candidate_id WHERE c.run_id=%s''',(identity,)).fetchone()['n']
        assert source_senses==report['with_notes']
    with connect(publisher=True) as conn:
        rows=conn.execute("SELECT detail FROM published.entry_details WHERE detail->'source_transcription'->>'dataset'=%s",(dataset,)).fetchall()
        actual={r['detail']['extraction_id']:r['detail'] for r in rows}
        assert len(actual)==len(entries)
        for e in entries:
            expected=public_entry(e,lock['datasets'][dataset],lock,table,canvases,identity)
            assert actual[e['key']]==expected,e['key']
        assert sum(bool(r['detail']['senses']) for r in rows)==report['with_notes']
        # No anonymous API entry exists for a source row with no headword/location.
        assert 'JIRUISHO:397' not in actual
    reports.append({k:v for k,v in report.items() if k not in ['exceptions','creator','changes']}|{'quarantined':len(report['exceptions'])})

for key,pid,koma in [('JIRUISHO:1','3438233',21),('JIRUISHO:2','3438233',21),('BUNMEI:001_3_01','1286982',3)]:
    found=rpc('lookup_word',{'q':key})['candidates'];assert len(found)==1
    candidate=found[0];meta=candidate['source_transcription'];assert meta['license']==LICENSE
    assert 'readings' not in meta
    assert 'fields' not in meta # bounded lookup response; full metadata is in get_entry
    assert any(c['source_url']==f'https://dl.ndl.go.jp/pid/{pid}/1/{koma}' for c in meta['citations'])
    d=rpc('get_entry',{'entry_id':candidate['entry_id'],'q':candidate['headword']})
    assert d['source_transcription']['entry_id']==key and isinstance(d['senses'],list)
    assert d['id'] in {r['id'] for r in rpc('search_entries',{'q':key,'query_mode':'literal'})}
    if key.startswith('JIRUISHO:'):assert d['senses']==[] and len(meta['citations'])==2
    else:
        assert d['senses'][0]['definition_original'].startswith('勢州〈セイシウ〉')
        assert d['senses'][0]['modernization_status']=='not_created'
        assert d['senses'][0]['review_status']=='source_transcription'
assert any(c['headword']=='宅' and (c.get('source_transcription') or {}).get('dataset')=='jiruisho' for c in rpc('lookup_word',{'q':'いへ','max_candidates':20})['candidates'])
assert not rpc('lookup_word',{'q':'JIRUISHO:397'})['candidates']
Path('docs/evidence/jisho-goi-acceptance.json').write_text(json.dumps({'status':'verified','datasets':reports},ensure_ascii=False,indent=2)+'\n')
print(json.dumps(reports,ensure_ascii=False))
