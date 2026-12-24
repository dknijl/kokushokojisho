"""Logical PostgreSQL backup plus immutable local source artifacts."""
import datetime as dt
import argparse
from backup_files import file_digest
import json
import os
import subprocess
import tarfile
from pathlib import Path

stamp=dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--root',type=Path,default=Path('data/backups'))
target=parser.parse_args().root/stamp
target.mkdir(parents=True,mode=0o700)
database=target/'database.dump'
with database.open('wb') as output:
    subprocess.run(['./scripts/compose','exec','-T','db','pg_dump','-U','postgres','-Fc','kokusho'],stdout=output,check=True)
with tarfile.open(target/'artifacts.tar.gz','w:gz') as archive:
    for path in ('data/raw','data/processed','data/reviews','data/editorial','data/sources.yml','data/krm-v1.2.7.json','data/genkai-index-202510.json','data/jisho-goi-20261211.json','data/kwrs-20171109.json','data/wlsp-1.0.1.json','data/unidic-202612.json','data/unidic-search-202612.json'):
        if Path(path).exists():archive.add(path,arcname=path,recursive=True)
files={p.name:file_digest(p) for p in target.iterdir() if p.is_file()}
(target/'manifest.json').write_text(json.dumps({'created_at':stamp,'files':files},indent=2)+'\n')
for p in target.iterdir():os.chmod(p,0o600)
print(target)
