"""Print existing OCR columns around selected headings for editorial inspection."""
import json,re,sys
from kokusho_etl.providers import source_config,batch_for,artifact
from kokusho_etl.structured import coordinate_lines,ADAPTERS
pid=sys.argv[1]; words=sys.argv[2:]
_,batch=batch_for(source_config('ndl',pid))
manifest=json.loads(artifact(batch,'manifest.json'));canvases={int(c['label']):c for c in manifest['sequences'][0]['canvases']}
rows=json.loads(artifact(batch,'fulltext.json'))['list']
found={w:[] for w in words}
for row in rows:
 try:lines=coordinate_lines(row,canvases[row['page']],ADAPTERS[pid])
 except ValueError:continue
 for i,line in enumerate(lines):
  head=re.sub('[-－・·]','',line['text']).lstrip('{〔〓')
  for word in words:
   if head.startswith(word) and len(found[word])<4:
    found[word].append({'page':row['page'],'lines':[s['text'] for s in lines[max(0,i):i+4]]})
print(json.dumps(found,ensure_ascii=False,indent=2))
