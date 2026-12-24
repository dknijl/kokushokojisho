"""One declared verification scope shared by local development and CI."""
import argparse
import datetime as dt
import hashlib
import json
import os
import subprocess
from pathlib import Path
from backup_files import run_checks

CHECKS=[
 ('frontend-dependencies',['./scripts/compose','run','--rm','--no-deps','node','ci']),
 ('migrations',['python3','scripts/migrate.py']),
 ('build',['./scripts/compose','build','web','etl','browser-tests']),
 ('start',['./scripts/compose','up','-d','web','api']),
 ('etl-contracts',['./scripts/compose','run','--rm','--no-deps','--entrypoint','python','etl','-m','unittest','discover','-s','etl/tests','-v']),
 ('frontend-contracts',['./scripts/compose','run','--rm','--no-deps','node','test']),
 ('database-http-publication',['python3','scripts/integration.py']),
 ('browser-flows',['./scripts/compose','run','--rm','--no-deps','browser-tests']),
 ('dependency-audit',['./scripts/compose','run','--rm','--no-deps','node','audit','--audit-level=moderate']),
]


def source_hash():
    paths=[]
    for root in ('db','etl','frontend','scripts','config','vendor','packages','examples','data/editorial','src'):
        for path in Path(root).rglob('*'):
            if path.is_relative_to('frontend/unidic'):continue
            if not path.is_file() or any(part in ('node_modules','__pycache__','test-results','test-results-lx','dist','playwright-report') for part in path.parts):continue
            paths.append(path)
    paths += [Path('compose.yml'),Path('Makefile'),Path('data/sources.yml'),Path('data/krm-v1.2.7.json'),Path('data/genkai-index-202510.json'),Path('data/jisho-goi-20261211.json'),Path('data/kwrs-20171109.json'),Path('data/wlsp-1.0.1.json'),Path('pyproject.toml'),Path('uv.lock')] + [Path('docs')/name for name in ('api.md','integration.md','privacy.md','openapi-v1.yaml')]
    paths.extend([Path('data/unidic-202612.json'),Path('data/unidic-search-202612.json')])
    h=hashlib.sha256()
    for path in sorted(paths):h.update(str(path).encode());h.update(path.read_bytes())
    return h.hexdigest()


p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--plan',action='store_true');p.add_argument('--status',type=Path)
p.add_argument('--live-data',action='store_true',help='Also require browser acceptance against acquired NDL OCR sources')
p.add_argument('--check-restore',action='store_true',help='Explicitly create a temporary backup and test restoring it')
args=p.parse_args()
if args.check_restore:
    CHECKS.extend([
        ('backup',['python3','scripts/backup.py']),
        ('restore',['python3','scripts/restore_check.py']),
    ])
if args.live_data:
    CHECKS.insert(5,('editorial-evidence',['./scripts/compose','run','--rm','--no-deps','--entrypoint','python','etl','scripts/check_editorial.py']))
if args.live_data:
    CHECKS.insert(6,('modern-lookup',['./scripts/compose','run','--rm','--no-deps','--entrypoint','python','etl','scripts/check_modern_lookup.py']))
    CHECKS.insert(7,('krm-transcription',['./scripts/compose','run','--rm','--no-deps','--entrypoint','python','etl','scripts/check_krm.py']))
if args.live_data:
    CHECKS.insert(8,('genkai-index',['./scripts/compose','run','--rm','--no-deps','--entrypoint','python','etl','scripts/check_genkai_index.py']))
if args.live_data:
    CHECKS.insert(9,('jisho-goi-transcriptions',['./scripts/compose','run','--rm','--no-deps','--entrypoint','python','etl','scripts/check_jisho_goi.py']))
    CHECKS.insert(10,('independent-review-pages',['./scripts/compose','run','--rm','--no-deps','--entrypoint','python','etl','scripts/annotation_review.py']))
    CHECKS.insert(11,('independent-review-browser',['./scripts/compose','run','--rm','--no-deps','browser-tests','node','tests/annotation-review.mjs']))
    CHECKS.insert(12,('kwrs-transcription',['./scripts/compose','run','--rm','--no-deps','--entrypoint','python','etl','scripts/check_kwrs.py']))
    CHECKS.insert(13,('wlsp',['./scripts/compose','run','--rm','--no-deps','--entrypoint','python','etl','scripts/check_wlsp.py']))
if args.plan:
    print(json.dumps(CHECKS,indent=2));raise SystemExit(0)
if args.status:
    report=json.loads(args.status.read_text())
    valid=(report['source_hash']==source_hash() and report['completionReady']
           and (not args.check_restore or report.get('restore_checked',False))
           and (not args.live_data or report.get('live_ocr_acceptance',False)))
    print(json.dumps({'current':valid,'result':str(args.status)}));raise SystemExit(0 if valid else 1)
identity=source_hash()
os.environ['LIVE_OCR']='1' if args.live_data else '0'
results=run_checks(CHECKS,subprocess.run)
report={'checked_at':dt.datetime.now(dt.timezone.utc).isoformat(),'source_hash':identity,'checks':results,
        'completionReady':len(results)==len(CHECKS) and all(r['exit_code']==0 for r in results) and source_hash()==identity,
        'scope':'software integration; excludes scholarly review, production deployment and performance targets',
        'live_ocr_acceptance':args.live_data,
        'restore_checked':any(r['check']=='restore' and r['exit_code']==0 for r in results)}
Path('docs/evidence/verification.json').write_text(json.dumps(report,indent=2)+'\n')
raise SystemExit(0 if report['completionReady'] else 1)
