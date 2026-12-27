"""Replay an applied QA release, verify anonymous HTTP searches and export every detail."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from functools import partial
import gzip
import json
from pathlib import Path

from kokusho_etl.storage import load_json, save_immutable
from scripts.check_editorial_chain import ROOT, release_checks, verify_details
from scripts.check_editorial_registration_http import check_inventory, inventory, rpc
from scripts.export_editorial_registration_details import anonymous_details
from scripts.stage_editorial_registration import run


def encode(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode()


def verify(root, version, since, output, workers):
    if version < 1 or (since is not None and not 0 < since < version):
        raise ValueError('Expected a positive target version after the baseline')

    def path(kind, number=version, extension='json'):
        return root / f'codex-registration-{kind}-v{number}.{extension}'

    plan = path('plan', extension='jsonl').read_bytes()
    applied = load_json(path('applied'))
    preview = load_json(path('preview'))
    rehearsal_base = load_json(path('replayed', version - 1)) if preview['status'] == 'rolled_back' else None
    baseline = None
    if since is not None:
        baseline = path('plan', since, 'jsonl').read_bytes(), load_json(path('replayed', since))
        if baseline[1]['status'] != 'verified':
            raise ValueError('Baseline must be replay-verified')
    if applied['status'] != 'applied' or applied['conflicts']:
        raise ValueError('Expected an applied release without pending conflicts')
    candidates, entries = inventory(plan, applied)
    responses = None

    def capture(conn, active):
        nonlocal responses
        rows = anonymous_details(conn, candidates, entries, active=active)
        responses = b''.join((json.dumps(row, ensure_ascii=False) + '\n').encode() for row in rows)

    with ThreadPoolExecutor(max_workers=1) as pool:
        http = pool.submit(check_inventory, partial(rpc, 3000), candidates, entries, applied, workers, since=baseline)
        replay = run(plan, applied['plan_sha256'], False, replay_only=True, capture=capture)
        release_checks(preview, applied, replay, rehearsal_base)
        if responses is None:
            raise ValueError('Missing anonymous detail capture')
        packed = gzip.compress(responses, compresslevel=1, mtime=0)
        del responses
        details = verify_details(packed, candidates, entries, replay, {})
        report = http.result()
    if report['status'] != 'passed' or report['failures']:
        raise ValueError(f"Missing anonymous search hits: {report['failures'][:3]}")
    # Publish reports only after every check passes. Never overwrite earlier evidence.
    save_immutable(output / path('replayed').name, encode(replay))
    save_immutable(output / path('detail-responses', extension='jsonl.gz').name, packed)
    save_immutable(output / path('http-delta' if baseline else 'http').name, encode(report))
    return dict(status='passed', version=version, scope=report['scope'], registered=len(entries),
                details=len(details), searched=report['found_entries'], queries=report['queries'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('version', type=int)
    parser.add_argument('--since', type=int, help='Previously checked version for incremental HTTP searches')
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--workers', type=int, choices=range(1, 7), default=1)
    args = parser.parse_args()
    print(json.dumps(verify(args.root, args.version, args.since, args.output, args.workers), indent=2))
