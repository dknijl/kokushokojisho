"""Restore the latest backup into a new DB and compare public data and search."""
import argparse
from backup_files import file_digest
import json
import os
import subprocess
import tarfile
from pathlib import Path

compose=['./scripts/compose','exec','-T','db']
database='kokusho_restore_'+str(os.getpid())
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--root',type=Path,default=Path('data/backups'))
backup=sorted(parser.parse_args().root.glob('*/manifest.json'))[-1]
manifest=json.loads(backup.read_text())
for name,expected in manifest['files'].items():
    if file_digest(backup.parent/name)!=expected:raise SystemExit('Backup checksum mismatch')


# Version locks are necessary to replay structured imports after restoration.
with tarfile.open(backup.parent/'artifacts.tar.gz','r:gz') as archive:
    for name in ('data/krm-v1.2.7.json','data/genkai-index-202510.json','data/jisho-goi-20261211.json','data/kwrs-20171109.json','data/wlsp-1.0.1.json','data/unidic-202612.json','data/unidic-search-202612.json'):
        if archive.extractfile(name).read()!=Path(name).read_bytes():
            raise SystemExit('Backup dataset version lock differs: '+name)


def sql(db,query):
    return subprocess.run(compose+['psql','-X','-At','-v','ON_ERROR_STOP=1','-U','postgres','-d',db],input=query,text=True,capture_output=True,check=True).stdout


try:
    sql('postgres',f'CREATE DATABASE {database}')
    with (backup.parent/'database.dump').open('rb') as stream:
        subprocess.run(compose+['pg_restore','-U','postgres','--exit-on-error','-d',database],stdin=stream,check=True)
    # Logical restore reconstructs the PGroonga indexes; explicitly reindex too.
    sql(database,'REINDEX INDEX published.entry_documents_pgroonga_idx; REINDEX INDEX published.example_documents_pgroonga_idx; REINDEX INDEX published.ocr_pages_pgroonga_idx;')
    # Hash each complete entry before aggregation: the corpus now exceeds
    # 800 MB, so concatenating all JSON first can exhaust the DB memory.
    query="SELECT api.get_release_info(); SELECT count(*) FROM ingest.candidates; SELECT id FROM api.search_entries('笔衟'); SELECT id,artifact_sha256,md5(detail::text) FROM published.ocr_sources ORDER BY id; SELECT source_id,count(*),md5(string_agg(raw_text,E'\\n' ORDER BY page)) FROM published.ocr_pages GROUP BY source_id ORDER BY source_id; SELECT id FROM api.search_ocr('山','literal',10); SELECT count(*),md5(string_agg(md5(detail::text),'' ORDER BY lexeme_id)) FROM published.entry_details; SELECT count(*) FROM published.lookup_forms; SELECT api.lookup_word('をかしき'); SELECT api.lookup_at('いとをかしきものなり',3);"
    restored=sql(database,query);original=sql('kokusho',query)
    if restored!=original:raise SystemExit('Restored data/search differs from current source')
    Path('docs/evidence/restore.txt').write_text(f'Backup: {backup.parent}\nRestored database, rebuilt indexes, compared release/candidates/variant search.\n{restored}')
    print('Backup restoration and index reconstruction passed.')
finally:
    sql('postgres',f'DROP DATABASE IF EXISTS {database} WITH (FORCE)')
