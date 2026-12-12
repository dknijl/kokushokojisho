"""Bounded live-corpus benchmark through PostgREST; no fixture insertion."""
import concurrent.futures,json,os,platform,statistics,time,urllib.request,urllib.error
from pathlib import Path
from kokusho_etl.database import connect
BASE='http://api:3000/rpc/'
CASES=[('word-hit','lookup_word',{'q':'をかしき'}),('word-miss','lookup_word',{'q':'未収録TEST943851'}),('variant','lookup_word',{'q':'笔衟'}),('position','lookup_at',{'q':'いとをかしきものなり','position':3}),('single-kana','lookup_word',{'q':'あ'}),('text-1024','lookup_text',{'q':('いとをかしきものなり。'*100)[:1024]}),('text-miss-1024','lookup_text',{'q':'X'*1024})]
def sample(case):
    label,rpc,body=case;started=time.perf_counter()
    req=urllib.request.Request(BASE+rpc,data=json.dumps(body).encode(),headers={'Content-Type':'application/json'})
    try:
        with urllib.request.urlopen(req,timeout=5) as response:
            raw=response.read();value=json.loads(raw);status=response.status
        valid=value.get('api_version')=='1' and (isinstance(value.get('candidates'),list) or isinstance(value.get('matches'),list))
    except urllib.error.HTTPError as error:
        status=error.code;raw=error.read();valid=False
    return {'ms':(time.perf_counter()-started)*1000,'status':status,'bytes':len(raw),'valid':valid}
with connect(publisher=True) as conn:
    counts=conn.execute('SELECT (SELECT count(*) FROM published.lookup_forms) forms,(SELECT count(*) FROM published.entry_details) entries').fetchone()
    db=conn.execute('SELECT version() version').fetchone()['version']
report={'method':'wall time inside Docker from client through PostgREST and DB, excludes nginx and LAN; first observation is not a cold disk-cache test','platform':platform.platform(),'cpu_count':os.cpu_count(),'database':db,'counts':counts,'cases':[]}
for case in CASES:
    first=sample(case);warm=[sample(case) for _ in range(10)]
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool: parallel_samples=list(pool.map(sample,[case]*12))
    for label,samples in [('first',[first]),('warm-serial',warm),('warm-concurrency-4',parallel_samples)]:
        times=sorted(x['ms'] for x in samples)
        report['cases'].append({'name':case[0],'mode':label,'samples':len(samples),'p50_ms':statistics.median(times),'p95_ms':times[min(len(times)-1,int(len(times)*.95))],'failures':sum(not x['valid'] for x in samples),'max_response_bytes':max(x['bytes'] for x in samples)})
Path('docs/evidence/lookup-benchmark.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False,indent=2))
