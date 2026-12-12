import json,sys
from pathlib import Path
from kokusho_etl.database import connect
words=list(dict.fromkeys(Path(sys.argv[1] if len(sys.argv)>1 else 'data/editorial/reading-vocabulary.txt').read_text().split()))
with connect(publisher=True) as conn:
 rows=conn.execute('''SELECT d.headword,d.reading,d.part_of_speech,e.detail FROM published.entry_documents d JOIN published.entry_details e USING(lexeme_id) WHERE d.reading=ANY(%s) OR d.headword=ANY(%s)''',(words,words)).fetchall()
result={}
for word in words:
 matches=[r for r in rows if r['reading']==word or r['headword']==word]
 matches.sort(key=lambda r:({'863016':0,'1870620':1,'1870644':1,'1870670':1,'1870700':1,'1870727':1,'992954':2}.get(r['detail']['senses'][0]['citations'][0]['source_id'],3),len(r['detail'].get('original_text',''))))
 result[word]=[dict(key=r['detail']['extraction_id'],head=r['headword'],reading=r['reading'],pos=r['part_of_speech'],text=r['detail'].get('original_text',''),page=r['detail']['senses'][0]['citations'][0]['page'],source=r['detail']['senses'][0]['citations'][0]['source_id']) for r in matches if not r['detail']['extraction_id'].startswith('editorial:')]
Path(sys.argv[2] if len(sys.argv)>2 else 'data/processed/reader-candidates.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
print(json.dumps({'requested':len(words),'found':sum(bool(v) for v in result.values()),'missing':[k for k,v in result.items() if not v]},ensure_ascii=False))
