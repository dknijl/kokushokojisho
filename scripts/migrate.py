"""Apply checksummed migrations atomically through the development container."""
import hashlib
import subprocess
from pathlib import Path


def sql(query):
    result = subprocess.run(
        ['./scripts/compose', 'exec', '-T', 'db', 'psql', '-X', '-v', 'ON_ERROR_STOP=1',
         '-U', 'postgres', '-d', 'kokusho', '-At'], input=query, text=True,
        capture_output=True)
    if result.returncode:
        raise SystemExit(result.stderr)
    return result.stdout.strip()


sql('CREATE TABLE IF NOT EXISTS public.schema_migrations (name text PRIMARY KEY, sha256 text NOT NULL, applied_at timestamptz NOT NULL DEFAULT now());')
for path in sorted(Path('db/migrations').glob('*.sql')):
    content = path.read_text()
    digest = hashlib.sha256(content.encode()).hexdigest()
    # Names come exclusively from checked-in migration filenames.
    name = path.name.replace("'", "''")
    previous = sql(f"SELECT sha256 FROM public.schema_migrations WHERE name='{name}'")
    if previous:
        if previous != digest:
            raise SystemExit(f'Migration changed after application: {path}')
        print(f'Unchanged: {path.name}')
        continue
    sql(f"BEGIN; SELECT pg_advisory_xact_lock(724018);\n{content}\nINSERT INTO public.schema_migrations VALUES ('{name}','{digest}',now()); COMMIT;")
    print(f'Applied: {path.name}')

# psql variables are quoted as SQL literals; credentials never enter process args.
env = dict(line.split('=', 1) for line in Path('.env').read_text().splitlines() if '=' in line)
for role, key in [('kokusho_authenticator', 'API_DB_PASSWORD'), ('kokusho_etl', 'ETL_DB_PASSWORD'), ('kokusho_publisher', 'PUBLISH_DB_PASSWORD')]:
    password = env[key].replace("'", "''")
    sql(f"ALTER ROLE {role} PASSWORD '{password}';")
sql("NOTIFY pgrst, 'reload schema';")

# A read-only PostgREST session cannot always LISTEN for the above notification.
# Refresh a running service explicitly. A fresh start reads the schema itself.
if subprocess.check_output(['./scripts/compose', 'ps', '--status', 'running', '-q', 'api']).strip():
    subprocess.run(['./scripts/compose', 'kill', '-s', 'SIGUSR1', 'api'], check=True)
