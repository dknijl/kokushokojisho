# Local operation and deployment boundary

`make up` generates local credentials if absent, waits for PostgreSQL, applies immutable checksummed migrations, then builds/starts Nginx and PostgREST. The default bind address is `127.0.0.1:8080`. Set `BIND_HOST` and `PORT` in `.env` to select a different host interface and port, then run `./scripts/compose up -d web` to apply the change. No production service was deployed.

For internet deployment, choose a hostname, terminate trusted TLS, retain the CSP and request/timeout/rate limits, configure backups outside the serving filesystem, and review organizational attribution/rights. The supplied gateway is a local HTTP development configuration, not a certificate provisioning system. Database and PostgREST ports must stay private.

## LAN access with Colima

Colima's VM cannot bind directly to the Mac's LAN IP. For this workspace, `.env` uses `BIND_HOST=127.0.0.1` and `PORT=9090`. A separate SSH forward listens only on `192.168.0.200:9090` and reaches the VM's loopback port:

```sh
./scripts/compose up -d web
colima ssh-config > /private/tmp/kojimaru-colima-ssh.conf
ssh -F /private/tmp/kojimaru-colima-ssh.conf \
  -o ControlMaster=no -o ControlPath=none -o ExitOnForwardFailure=yes \
  -o ServerAliveInterval=30 -o ServerAliveCountMax=3 \
  -fNT -L 192.168.0.200:9090:127.0.0.1:9090 colima
```

Open `http://192.168.0.200:9090`. The forward is a background process, not a login service; recreate it after restarting the Mac or Colima. To stop it, use `lsof -nP -iTCP:9090 -sTCP:LISTEN` to identify the SSH PID whose listener is **192.168.0.200:9090**, then run `kill PID`. Leave the separate Colima loopback listener running.

## Updates

1. Keep raw content, extraction results and review files. The content-addressed object store never overwrites bytes under an existing hash.
2. `fetch --source ndl --id 992954 --pages 71-100` reuses verified cached responses. Add `--refresh` with the same page range to fetch a new immutable request-history event and batch; the old version is retained.
3. Extract and validate. Same input/parser/pages reuses the run; changed parser or source content creates a new run. Corrected canonical entries retain their stable identities after explicit review.
4. Review/import with expected hashes. A stale review fails; export again and reconcile it. A run with structurally invalid candidates stays failed. It cannot skip straight to publication.
5. Save a human quality report for the artifact. `publish --dry-run` reports old/new counts without mutation. Publish switches documents, details, examples, sources and metadata in one transaction under a shared batch lock.
6. Use `rollback --release HASH` to restore a retained version. Current rights and the original artifact's quality review are rechecked.

The archive contains the first acquisition probes and the later CLI-tracked content store. Only the latter batches are used by the normal ETL. No automatic commercial recurring API job is configured. Acquisition is sequential, normally one request/second, bounded to 128 MiB per response; 429/5xx retry up to four attempts and respect Retry-After up to the run's 60-second waiting budget. 403/404 stop with a failure record. Layout XML uses defusedxml. No ZIP endpoint is consumed, so ZIP extraction and archive expansion are absent from the attack surface.

## Backup and restore

Routine verification, including `--live-data`, skips backups. Only `python3 scripts/verify.py --check-restore` adds the restore test. It creates a private temporary copy under `data/backups` and removes it on exit, including on failure. Use `make backup` for a retained snapshot. Earlier snapshots are left untouched.

`make backup` writes a custom-format PostgreSQL logical dump plus raw/processed/review files into a private timestamped directory under `data/backups`, with SHA-256 manifest. Store an additional protected copy off this machine for real operation. The script does not transmit backups externally.

`python3 scripts/restore_check.py` creates a disposable database, restores the latest logical dump, reconstructs/reindexes both PGroonga search indexes, compares release metadata, candidate count and variant search, then drops that disposable database. It never replaces the current dictionary database. Run the check while the source dataset is stable, since it compares against current state.

To perform a production restore, stop publishing, validate checksums, restore into a fresh database with the same roles/extensions, run the verification recipe, then explicitly switch the configured PostgREST database. Do not copy PGroonga files while the database is live. Streaming replication, physical backups and PGroonga WAL recovery are **not configured or certified** by this local setup; logical restore is the tested recovery path.

## Observability

Nginx logs method, path (without query string), status and duration. It never logs request bodies. PostgREST logs warnings, and PostgreSQL statement logging is disabled. Monitor HTTP failures/timeouts/latency, connection pool saturation, PGroonga index size, staging failures, reviewed/public sense counts and pending candidates. No monitoring service or long-term query analytics was added.

Read-only diagnostics:

```sh
./scripts/compose ps
./scripts/compose logs --tail=50 api web
./scripts/compose exec -T db psql -U postgres -d kokusho -c \
  'SELECT state,count(*) FROM ingest.extraction_runs GROUP BY state'
```

The development host had a broken Homebrew Node binary and a standalone `docker-compose`, without the Docker Compose plugin. The project wrapper supports both Compose installations and uses containerized Node. No host package repair or global Docker configuration change was made.
