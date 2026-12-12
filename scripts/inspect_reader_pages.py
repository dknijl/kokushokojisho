"""Export source-page OCR columns for explicit editorial review (no images)."""
import json,sys
from pathlib import Path
from kokusho_etl.providers import source_config,batch_for,artifact
from kokusho_etl.structured import coordinate_lines,ADAPTERS
pid=sys.argv[1];pages={int(p) for p in sys.argv[2:]}
_,batch=batch_for(source_config('ndl',pid));manifest=json.loads(artifact(batch,'manifest.json'))
canvases={int(c['label']):c for c in manifest['sequences'][0]['canvases']}
result={}
for row in json.loads(artifact(batch,'fulltext.json'))['list']:
 if row['page'] in pages:result[str(row['page'])]={'row':row,'lines':coordinate_lines(row,canvases[row['page']],ADAPTERS[pid])}
Path('data/processed/editorial-pages-'+pid+'.json').write_text(json.dumps(result,ensure_ascii=False))
