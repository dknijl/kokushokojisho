"""Run db/tests/kagakushu_api.py in a fresh database and private PostgREST.

Run from the checkout root. With --client, check the retained full five-dictionary
report via the TypeScript clients before teardown. As in
scripts/integration.py the only reads of kokusho are pg_dump of the schema
and the two normalization tables. No published dictionary rows are copied.
"""
import json
import secrets
import subprocess
import sys
from pathlib import Path

COMPOSE = ['./scripts/compose', '-f', 'compose.yml']
DB = COMPOSE + ['exec', '-T', 'db']
TEST = 'db/tests/kagakushu_api.py'

# Run in the exact ETL environment used by the test. A working HTTP endpoint
# alone isn't enough: its release marker and BOTH SQL connections must match.
PREFLIGHT = """
import json, os, sys, time, urllib.request
import psycopg

database = sys.argv[1]
for key in ('DATABASE_URL', 'PUBLISH_DATABASE_URL'):
    with psycopg.connect(os.environ[key], connect_timeout=5) as conn:
        if conn.execute('SELECT current_database()').fetchone() != (database,):
            raise SystemExit('Unexpected SQL database: ' + key)
url = os.environ['TEST_API_URL'] + '/rpc/get_release_info'
for attempt in range(30):
    try:
        with urllib.request.urlopen(url, timeout=2) as response:
            if json.load(response).get('version') != database:
                raise SystemExit('Unexpected PostgREST database')
        break
    except OSError:
        time.sleep(.25)
else:
    raise SystemExit('Disposable PostgREST did not become ready')
os.execv(sys.executable, [sys.executable, *sys.argv[2:]])
"""


def sql(database, statement):
    subprocess.run(DB + ['psql', '-X', '-v', 'ON_ERROR_STOP=1', '-U', 'postgres',
                         '-d', database], input=statement, text=True, check=True,
                   stdout=subprocess.DEVNULL)


def dump(*options):
    return subprocess.run(DB + ['pg_dump', '-U', 'postgres', '--lock-wait-timeout=5s',
                                *options, 'kokusho'], stdout=subprocess.PIPE,
                          text=True, check=True).stdout


def services(database, api):
    # Compose interpolates its own credentials. Never put passwords in argv
    # or print the resolved configuration. No host port is published.
    return json.dumps({'services': {
        'api': {'environment': {
            'PGRST_DB_URI': 'postgres://kokusho_authenticator:${API_DB_PASSWORD}@db:5432/' + database,
        }},
        'etl': {'environment': {
            'DATABASE_URL': 'postgres://kokusho_etl:${ETL_DB_PASSWORD}@db:5432/' + database,
            'PUBLISH_DATABASE_URL': 'postgres://kokusho_publisher:${PUBLISH_DB_PASSWORD}@db:5432/' + database,
            'TEST_API_URL': 'http://' + api + ':3000',
            'PYTHONPATH': '/workspace/etl:/workspace',
            'PYTHONDONTWRITEBYTECODE': '1',
            'LX_API_KEY': '', 'OPENAI_API_KEY': '', 'GEMINI_API_KEY': '',
        }},
    }})


def cleanup(label):
    # Also catches a partially started API or an interrupted ETL invocation.
    ids = subprocess.run(['docker', 'ps', '-aq', '--no-trunc', '--filter', 'label=' + label],
                         stdout=subprocess.PIPE, text=True, check=True).stdout.split()
    if ids:
        subprocess.run(['docker', 'rm', '-f', *ids], check=True, stdout=subprocess.DEVNULL)


def main(args):
    if not Path(TEST).is_file():
        raise SystemExit('Run from the checkout root with ' + TEST + ' present')
    client = '--client' in args
    if client:
        args.remove('--client')
        if set(args) != {'--iroha', '--setsuyo', '--printed'}:
            raise SystemExit('--client requires --iroha --setsuyo --printed')
    token = secrets.token_hex(12)
    database = 'kokusho_test_kagakushu_' + token
    api = 'kojimaru-kagakushu-api-' + token
    label = 'org.kojimaru.kagakushu.test=' + token
    config = services(database, api)
    command = COMPOSE + ['-f', '-', 'run', '-T', '--no-deps', '--label', label]
    schema = dump('--schema-only')
    normalization = dump('--data-only', '--table=published.lookup_normalization',
                         '--table=public.synonyms')
    print('Disposable integration database', database, flush=True)
    # On a name collision never drop the other run's database.
    sql('postgres', f'CREATE DATABASE {database}')
    try:
        sql(database, schema)
        sql(database, normalization)
        release = dict(version=database, entry_count=0, sense_count=0, example_count=0,
                       sources=[], published_at=None, schema_version=1)
        sql(database, f"INSERT INTO published.release_info VALUES(true,'{json.dumps(release)}')")
        subprocess.run(command + ['-d', '--name', api, 'api'], input=config, text=True,
                       check=True, stdout=subprocess.DEVNULL)
        subprocess.run(command + ['--rm', '--entrypoint', 'python', 'etl', '-c', PREFLIGHT,
                                  database, TEST, *args], input=config, text=True, check=True)
        if client:
            subprocess.run(command + ['--rm', '-e', 'KAGAKUSHU_RPC=1',
                                      '-e', f'KAGAKUSHU_API=http://{api}:3000', 'node', 'test'],
                           input=config, text=True, check=True)
    finally:
        try:
            cleanup(label)
        finally:
            sql('postgres', f'DROP DATABASE {database} WITH (FORCE)')
    print('Removed temporary containers and database', database)


if __name__ == '__main__':
    main(sys.argv[1:])
