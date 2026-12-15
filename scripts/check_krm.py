"""Require the real pinned KRM corpus and its public HTTP contract."""
import json
import urllib.request
from collections import defaultdict
from pathlib import Path
from kokusho_etl.database import connect
from kokusho_etl.krm import CREDIT,LICENSE,LOCK,ndl_location,parse_tsv,unique_index
from kokusho_etl.storage import digest


def check_page_links(conn, artifact):
    """Compare the public projection to both original TSVs, without staging or publishing."""
    lock = json.loads(LOCK.read_bytes())
    files = {}
    for row in conn.execute("""
        SELECT p.provider_page_key AS name, p.raw_text, r.parameters->'dataset' AS dataset
        FROM ingest.extraction_runs r JOIN ingest.pages p USING(asset_id)
        WHERE r.id=%s AND r.state='validated'
          AND p.provider_page_key IN ('krm_main.tsv','krm_ndl.tsv')
    """, (artifact,)):
        name = row['name']
        assert row['dataset'] == lock
        assert digest(row['raw_text'].encode()) == lock['files'][name]['sha256'], name
        files[name] = parse_tsv(row['raw_text'], set())

    frames = defaultdict(set)
    for row in files['krm_ndl.tsv']:
        frames[row['Book'], row['Kazama']].add(row['NDL_url'])
    mains = unique_index(files['krm_main.tsv'], 'entry_id')
    for hit in conn.execute("""
        SELECT detail#>>'{transcription,entry_id}' AS key,
               detail#>>'{senses,0,citations,0,transcription_location,kazama_location}' AS location,
               published.krm_page_url(detail) AS url
        FROM published.entry_details WHERE detail->>'artifact_id'=%s
    """, (artifact,)):
        main = mains.pop(hit['key'])
        assert hit['location'] == main['kazama_location'], hit['key']
        assert hit['url'] == ndl_location(main, frames)[2], hit['key']
    assert not mains, len(mains)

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
    check_page_links(conn, variants[0]['artifact_id'])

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
pair=rpc('search_entries',{'q':'F00001 OR F00002','query_mode':'query'})
assert len(pair)==2 and pair[0]['id']!=pair[1]['id']
for key,headword in [('F00001','人'),('F00002','一／人')]:
    candidate,=(found if key=='F00001' else rpc('lookup_word',{'q':key}))['candidates']
    assert candidate['headword']==headword
    assert candidate['senses'][0]['citations'][0]['attribution']['entry_id']==key
    hit,=[r for r in pair if r['id']==candidate['entry_id']]
    assert hit['headword']==headword
    assert hit['ndl_page_url']==candidate['ndl_page_url']=='https://dl.ndl.go.jp/pid/2586891/1/6'
report={'private':private,'public':public,'versions':variants,'acceptance_entry':entry,'dataset_version':found['dataset_version']}
Path('docs/evidence/krm-acceptance.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'entries':public['entries'],'volumes':10,'F00001':entry['id'],'source_url':entry['senses'][0]['citations'][0]['source_url'],'license':LICENSE},ensure_ascii=False))
