"""Exercise every curated entry and registered form through the running public API."""
import json
import urllib.request
from pathlib import Path

def rpc(name,body):
 request=urllib.request.Request('http://api:3000/rpc/'+name,data=json.dumps(body).encode(),headers={'Content-Type':'application/json'})
 with urllib.request.urlopen(request,timeout=10) as response:return json.load(response)

report=json.loads(Path('docs/evidence/modern-coverage.json').read_text())
results=[]
for draft in report['drafts']:
 detail=rpc('get_entry',{'entry_id':draft['id']})
 assert [s['definition_modern'] for s in detail['senses']]==[s['modern'] for s in draft['senses']],draft['reading']
 for sense in detail['senses']:
  assert sense['modernization_status']=='ai_draft' and sense['review_status']=='provisional'
  assert ''.join(c['quote'] for c in sense['citations'])==sense['definition_original']
 for surface in [draft['reading']]+draft['forms']:
  candidates=rpc('lookup_word',{'q':surface,'max_candidates':20})['candidates']
  assert candidates and candidates[0]['senses'][0]['definition_kind']=='modern',surface
  assert draft['id'] in [c['entry_id'] for c in candidates],(draft['reading'],surface)
  results.append({'surface':surface,'entry_id':draft['id'],'rank':1+[c['entry_id'] for c in candidates].index(draft['id'])})
 for q in [draft['reading']]:
  rows=rpc('search_entries',{'q':q,'query_mode':'literal','page_size':20})
  assert draft['id'] in [r['id'] for r in rows],('search',q)
assert not rpc('lookup_word',{'q':'未登録検証語XYZ'})['candidates']
output={'scope':'All curated readings and registered forms through PostgREST; not a benchmark or scholarly recall evaluation',
 'entries':len(report['drafts']),'word_and_form_checks':len(results),'checks':results,'status':'passed'}
Path('docs/evidence/modern-lookup.json').write_text(json.dumps(output,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:v for k,v in output.items() if k!='checks'},ensure_ascii=False))
