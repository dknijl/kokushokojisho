"""Disposable real PostgreSQL/PGroonga/PostgREST integration environment."""
import os
import subprocess
import sys
import time
from pathlib import Path

COMPOSE = ['./scripts/compose']
test_db = 'kokusho_test_' + str(os.getpid())
api_name = 'kojimaru-test-api-' + str(os.getpid())
web_name = 'kojimaru-test-web-' + str(os.getpid())
credentials = dict(line.split('=',1) for line in Path('.env').read_text().splitlines() if '=' in line)


def run(args, **kwargs):
    return subprocess.run(args,check=True,**kwargs)


def psql(query, database=test_db):
    result = subprocess.run(COMPOSE+['exec','-T','db','psql','-X','-v','ON_ERROR_STOP=1','-U','postgres','-d',database],input=query,text=True,capture_output=True)
    if result.returncode:
        raise RuntimeError(result.stderr)
    return result.stdout


try:
    psql(f'CREATE DATABASE {test_db}', 'postgres')
    schema = run(COMPOSE+['exec','-T','db','pg_dump','-U','postgres','--schema-only','kokusho'],capture_output=True,text=True).stdout
    psql(schema)
    normalization = run(COMPOSE+['exec','-T','db','pg_dump','-U','postgres','--data-only','--table=published.lookup_normalization','--table=public.synonyms','kokusho'],capture_output=True,text=True).stdout
    psql(normalization)
    psql("INSERT INTO published.release_info VALUES(true,'{\"version\":\"unpublished\",\"entry_count\":0,\"sense_count\":0,\"example_count\":0,\"sources\":[],\"published_at\":null,\"schema_version\":1}')")
    evidence = psql(Path('db/tests/search.sql').read_text())
    evidence += psql(Path('db/tests/scans.sql').read_text())
    evidence += psql(Path('db/tests/ocr.sql').read_text())
    evidence += psql(Path('db/tests/lookup.sql').read_text())
    Path('docs/evidence/search-plan.txt').write_text(evidence)
    psql("""INSERT INTO published.entry_documents
      SELECT 9007199254740993+i,'試験'||i,NULL,NULL,'{}','SYNTHETIC TEST ONLY',
        CASE WHEN i=0 THEN '筆道 A B' WHEN i=1 THEN 'A' WHEN i=2 THEN 'B' ELSE 'ページング' END,lpad(i::text,4,'0'),1
      FROM generate_series(0,103) i;
      CREATE FUNCTION api.test_timeout() RETURNS void LANGUAGE sql STABLE AS 'SELECT pg_sleep(3)';
      GRANT EXECUTE ON FUNCTION api.test_timeout() TO kokusho_anon;
      CREATE FUNCTION api.test_setting() RETURNS text LANGUAGE sql STABLE AS 'SELECT current_setting(''statement_timeout'')';
      CREATE FUNCTION api.test_read_only() RETURNS jsonb LANGUAGE sql STABLE AS $$
        SELECT jsonb_build_array(current_user, current_setting('transaction_read_only'))
      $$;
      CREATE FUNCTION api.test_write_mode() RETURNS integer LANGUAGE sql VOLATILE AS 'SELECT 1';
      GRANT EXECUTE ON FUNCTION api.test_setting(), api.test_read_only(), api.test_write_mode() TO kokusho_anon;""")
    env = os.environ.copy()
    env['PGRST_DB_URI']=f"postgres://kokusho_authenticator:{credentials['API_DB_PASSWORD']}@db:5432/{test_db}"
    run(COMPOSE+['run','-d','--no-deps','--name',api_name,'-e','PGRST_DB_URI','api'],env=env,stdout=subprocess.DEVNULL)
    env['DATABASE_URL']=f"postgres://kokusho_etl:{credentials['ETL_DB_PASSWORD']}@db:5432/{test_db}"
    env['PUBLISH_DATABASE_URL']=f"postgres://kokusho_publisher:{credentials['PUBLISH_DB_PASSWORD']}@db:5432/{test_db}"
    env['TEST_API_URL']=f'http://{api_name}:3000'
    run(COMPOSE+['run','--rm','--no-deps','-e','DATABASE_URL','-e','PUBLISH_DATABASE_URL','-e','TEST_API_URL',
                 '--entrypoint','python','etl','db/tests/http_integration.py'],env=env)
    # These imports and their browser cases read the original NDL batches
    # and NINJAL TSV. A clean checkout has only the public example database.
    if os.environ.get('LIVE_OCR') == '1' or Path('data/raw/batches').is_dir():
        for test in ('langextract_import', 'langextract_genkai', 'langextract_early'):
            run(COMPOSE+['run','--rm','--no-deps','-e','DATABASE_URL','-e','PUBLISH_DATABASE_URL','-e','TEST_API_URL',
                         '--entrypoint','python','etl',f'db/tests/{test}.py'],env=env)
        # Use the built product with only its service address changed to the
        # disposable API. No browser route mocks or production fixture records.
        run(COMPOSE+['run','-d','--no-deps','--name',web_name,'--entrypoint','/bin/sh','web','-c',
                     f"sed -i 's@http://api:3000@http://{api_name}:3000@' /etc/nginx/api-proxy.conf && exec nginx -g 'daemon off;'"],stdout=subprocess.DEVNULL)
        env['BASE_URL']=f'http://{web_name}:8080'
        run(COMPOSE+['run','--rm','--no-deps','-e','BASE_URL','browser-tests','npx','playwright','test','--config','playwright.lx.config.ts'],env=env)
    else:
        print('LangExtract publication tests require retained sources. Run verify.py --live-data after acquisition.')
    if '--benchmark' in sys.argv:
        for count in (100000,1000000):
            started=time.monotonic()
            psql('DELETE FROM published.example_documents; DELETE FROM published.entry_details; DELETE FROM published.entry_documents;')
            psql(f"""INSERT INTO published.entry_documents
              SELECT i,'合成見出し'||i,NULL,NULL,'{{}}','SYNTHETIC BENCHMARK ONLY',
                CASE WHEN i%1000=0 THEN '筆道 稀少語 あはれ' WHEN i%100=0 THEN '草木 あはれ' ELSE '草木 自然 山川' END,
                lpad(i::text,8,'0'),1 FROM generate_series(1,{count}) i;
              ANALYZE published.entry_documents;""")
            env['BENCH_ROWS']=str(count);env['BENCH_LOAD_SECONDS']=str(time.monotonic()-started)
            run(COMPOSE+['run','--rm','--no-deps','-e','DATABASE_URL','-e','PUBLISH_DATABASE_URL','-e','TEST_API_URL',
                         '-e','BENCH_ROWS','-e','BENCH_LOAD_SECONDS','--entrypoint','python','etl','db/benchmarks/search_benchmark.py'],env=env)
            plan=psql("EXPLAIN (ANALYZE,BUFFERS) SELECT * FROM api.search_entries('笔衟'); SELECT pg_size_pretty(pg_relation_size('published.entry_documents_pgroonga_idx'));")
            Path(f'docs/evidence/benchmark-{count}-plan.txt').write_text(plan)
    print('Real database and HTTP integration passed; fixtures were isolated.')
finally:
    subprocess.run(['docker','rm','-f',web_name],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    subprocess.run(['docker','rm','-f',api_name],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    psql(f'DROP DATABASE IF EXISTS {test_db} WITH (FORCE)','postgres')
