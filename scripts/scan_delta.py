"""Revalidate only new decisions against a replay-verified immutable plan."""
import argparse
import json
from pathlib import Path

from kokusho_etl.storage import digest, load_json, save_immutable
from scripts import prepare_editorial_registration as reg
from scripts.scan_review import REVIEWABLE, ROOT, compile_review, read_plan, require


def merge(previous, additions, decisions):
    pending = {d['key']: d for d in decisions if d['action'] in ('transcribe', 'headword', 'non_headword')}
    require(pending.keys() == additions.keys(), 'Unaccounted review additions')
    for row in previous:
        key = row['key']
        if key not in additions:
            yield row
            continue
        after = additions[key]
        require(row['result'] in REVIEWABLE
                and (row['result'] != 'registration_hold' or row['dictionary'] == 'setsuyo')
                and all(row[field] == after[field] for field in
                        ('key', 'page', 'dictionary', 'receipt', 'receipt_sha256', 'receipt_ordinal', 'review_status')),
                f'Stale review or prior entry for {key}')
        expected = 'excluded_non_headword' if pending.pop(key)['action'] == 'non_headword' else 'ready'
        require(after['result'] == expected, f"Unresolved {key}: {after['result']}")
        yield after
    require(not pending, 'Missing original review rows')


def prepare(batch, dot):
    plan, previous = read_plan(batch['version'])
    require(batch['plan'] == plan, 'Wrong base release')
    extra = compile_review(batch, verified_plan=(plan, previous))
    changes = {}
    for name, file, folder, verify in (
            ('genkai', reg.GENKAI_SCAN_TRANSCRIPTIONS, Path('.runtime/genkai-resume-20261219'), reg.verify_genkai),
            ('setsuyo', reg.SETSUYO_ADJUDICATIONS, ROOT, reg.verify_setsuyo)):
        pins = extra.get(file.name)
        if pins:
            options = {}
            if name == 'setsuyo':
                options['resolved_holds'] = {row['key']: row['withdrawal'] for row in previous
                                             if row['key'] in pins and row['result'] == 'registration_hold'}
            for row in verify(dot, folder, additions=pins, only_additions=True, **options):
                require(row['key'] not in changes, 'Duplicate change')
                changes[row['key']] = dict(row, dictionary=name)
    require(changes, 'No registration decisions')
    rows = merge(previous, changes, batch['decisions'])
    raw = (ROOT / f"codex-registration-plan-v{batch['version']}.jsonl").read_bytes()
    require(digest(raw) == plan, 'Base plan changed during validation')
    # Keep the original serialization, including integer page-key ordering.
    return b''.join(line if row['key'] not in changes else
                    (json.dumps(row, ensure_ascii=False, sort_keys=True)+'\n').encode()
                    for row, line in zip(rows, raw.splitlines(keepends=True), strict=True))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('batch', type=Path)
    parser.add_argument('--dot', type=Path, default=Path.home()/'temp/dot/genkai')
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    raw = prepare(load_json(args.batch), args.dot)
    save_immutable(args.out, raw)
    print(digest(raw))
