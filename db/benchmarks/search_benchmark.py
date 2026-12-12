"""Synthetic warm HTTP timing with exactly ten concurrent connections."""
import concurrent.futures
import json
import os
import platform
import statistics
import time
import urllib.error
import urllib.request
from pathlib import Path
from kokusho_etl.database import connect

if 'kokusho_test_' not in os.environ['DATABASE_URL']:raise SystemExit('Disposable benchmark database required')
CASES=[('rare',{'q':'稀少語'}),('variant',{'q':'笔衟'}),('OR',{'q':'筆道 OR あはれ'}),
       ('frequent',{'q':'草木'}),('deep-offset',{'q':'草木','page_offset':5000})]


def request(body):
    start=time.perf_counter()
    req=urllib.request.Request(os.environ['TEST_API_URL']+'/rpc/search_entries',data=json.dumps(body).encode(),headers={'Content-Type':'application/json'})
    try:
        with urllib.request.urlopen(req,timeout=10) as response:
            result=json.load(response)
            return {'ms':(time.perf_counter()-start)*1000,'status':response.status,'rows':len(result)}
    except urllib.error.HTTPError as error:
        return {'ms':(time.perf_counter()-start)*1000,'status':error.code,'code':json.load(error).get('code')}


results=[]
for name,body in CASES:
    cold=request(body)
    request(body)
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
        values=list(pool.map(lambda _:request(body),range(40)))
    times=sorted(v['ms'] for v in values)
    results.append({'case':name,'query':body,'first_observation':cold,'requests':len(values),'concurrency':10,
                    'p50_ms':statistics.median(times),'p95_ms':times[int(len(times)*.95)-1],
                    'failures':[v for v in values if v['status']!=200]})
with connect(publisher=True) as conn:
    settings=conn.execute("SELECT version(),current_setting('shared_buffers') AS shared_buffers,current_setting('work_mem') AS work_mem").fetchone()
report={'rows':int(os.environ['BENCH_ROWS']),'load_seconds':float(os.environ['BENCH_LOAD_SECONDS']),
        'architecture':platform.machine(),'database':settings,'dataset':'synthetic, not dictionary quality evidence',
        'cache_note':'first observation is not a controlled OS cold-cache measurement; subsequent batches are warmed',
        'http_path':'PostgREST directly on the internal Docker network; excludes public Nginx/TLS','results':results}
Path(f"docs/evidence/benchmark-{report['rows']}.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'rows':report['rows'],'cases':[{k:r[k] for k in ('case','p95_ms','failures')} for r in results]},ensure_ascii=False))
