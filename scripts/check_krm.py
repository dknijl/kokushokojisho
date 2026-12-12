"""Require the real pinned KRM corpus and its public HTTP contract."""
import json
import urllib.request
from pathlib import Path
from kokusho_etl.database import connect
from kokusho_etl.krm import CREDIT,LICENSE

with connect() as conn:
    private=conn.execute('''SELECT count(*) AS entries,
      sum(jsonb_array_length(c.payload->'notes')) AS notes,
      sum(jsonb_array_length(c.payload->'readings')) AS readings,
      sum(jsonb_array_length(c.payload->'pronunciations')) AS pronunciations,
      sum(jsonb_array_length(c.payload->'characters')) AS characters
      FROM dict.source_entries e JOIN dict.editions d ON d.id=e.edition_id
      JOIN ingest.candidates c ON c.id=e.candidate_id WHERE d.provider='krm' ''').fetchone()
    assert private=={'entries':32607,'notes':119403,'readings':36352,'pronunciations':27984,'characters':42325},private
    assert conn.execute("SELECT count(*) AS n FROM ingest.extraction_errors WHERE reason='source_marks_deleted_character'").fetchone()['n']>=4
with connect(publisher=True) as conn:
    public=conn.execute('''SELECT count(*) AS entries,
      sum(jsonb_array_length(detail->'transcription'->'notes')) AS notes,
      sum(jsonb_array_length(detail->'transcription'->'readings')) AS readings,
      count(DISTINCT detail->'transcription'->>'volume') AS volumes
      FROM published.entry_details WHERE detail->'transcription'->>'version'='v1.2.7' ''').fetchone()
    assert public=={'entries':32607,'notes':119403,'readings':36352,'volumes':10},public
    variants=conn.execute("SELECT source_id,artifact_id FROM published.provisional_releases WHERE detail->>'dataset'='KRM v1.2.7' ORDER BY source_id").fetchall()
    assert len(variants)==10 and len({v['artifact_id'] for v in variants})==1

def rpc(name,body):
    req=urllib.request.Request('http://api:3000/rpc/'+name,data=json.dumps(body).encode(),headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=30) as response:return json.load(response)

found=rpc('lookup_word',{'q':'F00001','max_candidates':10})
assert len(found['candidates'])==1
lookup_citation=found['candidates'][0]['senses'][0]['citations'][0]
assert lookup_citation['attribution']['credit']==CREDIT and lookup_citation['rights']==LICENSE
assert lookup_citation['image_rights']['label']=='PDM'
entry=rpc('get_entry',{'entry_id':found['candidates'][0]['entry_id']})
assert entry['headword']=='人' and entry['transcription']['entry_id']=='F00001'
assert entry['transcription']['credit']==CREDIT and entry['transcription']['license']==LICENSE
assert entry['senses'][0]['citations'][0]['source_url']=='https://dl.ndl.go.jp/pid/2586891/1/6'
assert entry['senses'][0]['extraction_status']=='structured_import'
assert {w['wakun_form'] for w in entry['transcription']['readings']}=={'ひと','われ','さね','まぼる','ゆく'}
assert entry['id'] in {e['entry_id'] for e in rpc('lookup_word',{'q':'人','max_candidates':20})['candidates']}
assert entry['id'] in {e['id'] for e in rpc('search_entries',{'q':'F00001','query_mode':'literal'})}
report={'private':private,'public':public,'versions':variants,'acceptance_entry':entry,'dataset_version':found['dataset_version']}
Path('docs/evidence/krm-acceptance.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'entries':public['entries'],'volumes':10,'F00001':entry['id'],'source_url':entry['senses'][0]['citations'][0]['source_url'],'license':LICENSE},ensure_ascii=False))
