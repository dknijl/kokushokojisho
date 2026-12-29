"""Compare saved registration evidence from a full HTTP check through later deltas."""
import argparse
from collections import Counter
import gzip
from io import BytesIO
import json
from pathlib import Path

from kokusho_etl.storage import canonical, digest
from scripts.check_editorial_registration_http import compare_inventories, inventory
from scripts.stage_editorial_registration import release_entries

ROOT = Path('.runtime/dictionary-editorial-20261220')


def release_checks(preview, applied, replay, baseline=None):
    if (applied['status'], replay['status']) != ('applied', 'verified'):
        raise ValueError('Missing preview, application or replay')
    if dict(applied, status='verified') != replay or replay['conflicts']:
        raise ValueError('Application and replay differ')
    if preview['status'] == 'rolled_back':
        rehearsal_checks(preview, applied, baseline)
        return
    if preview['status'] != 'preview':
        raise ValueError('Missing preview, application or replay')
    if (any(applied.get(k) != v for k, v in preview.items() if k != 'status')
            or set(applied) - set(preview) != {
                'checked_legacy_archives', 'checked_indexed_tail_splits', 'unregistered_checks'}):
        raise ValueError('Registration decisions differ between preview, application and replay')


def rehearsal_checks(rehearsal, applied, baseline):
    baseline_bound = (baseline is not None and baseline['status'] == 'verified' and not baseline['conflicts']
                      and rehearsal['baseline'] == baseline['plan_sha256'])
    if not baseline_bound or rehearsal['plan_sha256'] != applied['plan_sha256']:
        raise ValueError('Registration rehearsal differs from the applied plan or verified baseline')
    additions = len(applied['registered'])
    exclusions = applied['excluded_non_headwords'] - baseline['excluded_non_headwords']
    if (rehearsal['scope'] != 'anonymous SQL in isolation transaction'
            or rehearsal['written'] != additions or rehearsal['verified'] != additions
            or rehearsal['excluded'] != exclusions or exclusions < 0
            or (additions and rehearsal['queries'] <= 0)
            or any(applied[field] for field in ('redirects', 'enriched', 'withdrawn', 'indexed_tail_archives'))
            or sorted(applied['retained'], key=lambda row: row['id']) !=
               sorted(release_entries(baseline), key=lambda row: row['id'])
            or ('registered' in rehearsal and rehearsal['registered'] != applied['registered'])):
        raise ValueError('Registration rehearsal differs from the applied additions')


def check_search(report, release, previous, candidates, rows, selected):
    count = sum(row['key'] in selected for row in rows)
    states = Counter(candidates[k]['result'] for k in selected)
    expected = dict(status='passed', anonymous=True, scope='changes' if previous else 'full',
                    plan_sha256=release['plan_sha256'], previous_plan_sha256=previous,
                    total_entries=len(rows), expected_entries=count, found_entries=count,
                    failures=[], checked_withdrawals=states['registration_hold'],
                    checked_excluded_non_headwords=states['excluded_non_headword'])
    if any(k not in report or report[k] != v for k, v in expected.items()) or (count and report['queries'] <= 0):
        raise ValueError('Anonymous search evidence does not cover the selected entries')
    return count


def detail_signature(line):
    row = json.loads(line)
    detail = row['actual']
    requested = row['id']
    target = detail['id']
    if requested != target:
        if detail.pop('previous_entry_id', None) != requested:
            raise ValueError(f'Invalid redirect: {requested}')
    elif 'previous_entry_id' in detail:
        raise ValueError(f'Unexpected redirect: {requested}')
    return requested, target, digest(canonical(detail))


def verify_details(raw, candidates, entries, release, previous, *, replayed_active=None):
    # Reuse canonical hashes only for byte-identical responses within this audit.
    signatures = {}
    active = {r['id']: r['detail_sha256'] for r in entries}
    predecessors = {c['indexed_tail_split']['previous_id'] for c in candidates.values() if 'indexed_tail_split' in c}
    redirects = {}
    for row in entries:
        c = candidates[row['key']]
        pin = c.get('legacy_ocr_merge') or c.get('corrected_legacy_ocr', {}).get('audit') or c.get('legacy_ocr_partition')
        if pin:
            redirects.setdefault(pin['previous_id'], set()).add(row['id'])
    expected = active.keys() | predecessors | redirects.keys()
    if (len(redirects) != release['checked_legacy_archives']
            or len(predecessors) != release['checked_indexed_tail_splits']
            or redirects.keys() & (active.keys() | predecessors)):
        raise ValueError('Archive and indexed split inventories disagree')
    if replayed_active is None:
        replayed_active = {}
    new = {}
    with gzip.GzipFile(fileobj=BytesIO(raw)) as stream:
        for line in stream:
            sha = digest(line)
            signature = previous.get(sha) or replayed_active.get(sha) or detail_signature(line)
            identifier, target, actual = signature
            if identifier not in expected:
                raise ValueError(f'Unexpected or duplicate detail: {identifier}')
            expected.remove(identifier)
            if identifier in redirects:
                if target not in redirects[identifier] or actual != active[target]:
                    raise ValueError(f'Wrong redirect or different content: {identifier}')
            elif target != identifier or (identifier in active and active[identifier] != actual):
                raise ValueError(f'Anonymous detail differs from receipt: {identifier}')
            signatures[sha] = signature
            new[identifier] = (target, actual)
    if expected:
        raise ValueError(f'Missing anonymous details: {len(expected)}')
    for alias, target in release['redirects'].items():
        if new[alias][0] != target:
            raise ValueError(f'New redirect differs from receipt: {alias}')
    for identifier, target, actual in previous.values():
        if identifier in predecessors and new[identifier] != (target, actual) and identifier not in release['indexed_tail_archives']:
            raise ValueError(f'Unexplained predecessor change: {identifier}')
        if identifier in redirects and new[identifier][0] != target and identifier not in release['redirects']:
            raise ValueError(f'Unexplained redirect change: {identifier}')
    return signatures


def check_render(frontend, references, release, total, records):
    genkai = [r for r in release['registered'] if r['key'].startswith('GENKAI:')]
    routes = [(r['index_id'], r['path'], r['target_entry']['id']) for r in references['reference_routes']]
    rendered = [(r['index_id'], r['path'], r['id']) for r in frontend['verified_genkai_reference_routes']]
    if (references['status'] != 'passed' or references['new_genkai'] != len(genkai)
            or references['verified_original_senses'] != sum(r['sense_count'] for r in genkai)
            or routes != rendered or frontend['failures'] or frontend['failure_count'] != 0
            or frontend['records'] != records or frontend['entries'] != total
            or frontend['redirects'] != release['checked_legacy_archives']):
        raise ValueError('Reference or frontend evidence differs from the release')


def resume_steps(root, anchor, target, sha256):
    """Reuse explicitly pinned audit conclusions only while every input still matches."""
    if target <= anchor:
        raise ValueError('Resume requires a previous audit')
    raw = (root / f'codex-verified-chain-v{target-1}.json').read_bytes()
    if digest(raw) != sha256:
        raise ValueError('Previous audit digest changed')
    audit = json.loads(raw)
    steps = audit['steps']
    if (audit['status'] != 'passed' or audit['scope'] != 'saved evidence only'
            or [s['version'] for s in steps] != list(range(anchor, target))):
        raise ValueError('Unexpected audit history')
    for step in steps:
        v = step['version']
        kinds = ['replayed', 'preview', 'applied', 'frontend', 'reference-search',
                 'http' if v == anchor else 'http-delta']
        names = {f'codex-registration-{k}-v{v}.json' for k in kinds}
        names.update([f'codex-registration-plan-v{v}.jsonl', f'codex-registration-detail-responses-v{v}.jsonl.gz'])
        if step['scope'] != ('full' if v == anchor else 'changes') or names != step['sha256'].keys():
            raise ValueError(f'Incomplete audit history at v{v}')
        for name, sha in step['sha256'].items():
            data = (root/name).read_bytes()
            if digest(data) != sha:
                raise ValueError(f'Changed evidence: {name}')
            # A rehearsal at the anchor also depends on an earlier, unpinned release.
            if v == anchor and name == f'codex-registration-preview-v{v}.json':
                if json.loads(data)['status'] != 'preview':
                    raise ValueError('Run a full audit for a rehearsal-based anchor')
    return steps


def audit(root, anchor, target, *, resume_sha256=None):
    if not 0 < anchor <= target:
        raise ValueError('Expected a positive full-check version followed by consecutive versions')
    prior = None
    previous_hash = None
    signatures = {}
    steps = []
    line_cache = {}
    last_release = None
    if resume_sha256 is not None:
        steps = resume_steps(root, anchor, target, resume_sha256)
        hashes = steps[-1]['sha256']

        def prior_bytes(kind, extension):
            path = root / f'codex-registration-{kind}-v{target-1}.{extension}'
            raw = path.read_bytes()
            if digest(raw) != hashes[path.name]:
                raise ValueError(f'Changed baseline: {path.name}')
            return raw

        last_release = json.loads(prior_bytes('replayed', 'json'))
        prior = inventory(prior_bytes('plan', 'jsonl'), last_release, line_cache=line_cache)
        previous_hash = last_release['plan_sha256']
        signatures = verify_details(prior_bytes('detail-responses', 'jsonl.gz'), *prior, last_release, {})
    for version in range(anchor + len(steps), target + 1):
        hashes = {}

        def read(name, extension='json'):
            path = root / f'codex-registration-{name}-v{version}.{extension}'
            data = path.read_bytes()
            hashes[path.name] = digest(data)
            return json.loads(data) if extension == 'json' else data

        release = read('replayed')
        preview = read('preview')
        baseline = None
        if preview['status'] == 'rolled_back':
            baseline = last_release or json.loads((root / f'codex-registration-replayed-v{version - 1}.json').read_bytes())
        release_checks(preview, read('applied'), release, baseline)
        last_release = release
        candidates, entries = inventory(read('plan', 'jsonl'), release, line_cache=line_cache)
        if Counter(row['dictionary'] for row in candidates.values()) != release['reviewed']:
            raise ValueError(f'Candidate count differs at v{version}')
        selected = compare_inventories(candidates, entries, *prior) if prior else candidates.keys()
        search = read('http-delta' if prior else 'http')
        checked = check_search(search, release, previous_hash, candidates, entries, selected)
        current = verify_details(read('detail-responses', 'jsonl.gz'), candidates, entries, release, signatures)
        check_render(read('frontend'), read('reference-search'), release, len(entries), len(current))
        steps.append(dict(version=version, scope=search['scope'], queries=search['queries'],
                          checked=checked, registered=len(entries), details=len(current),
                          identical=len(signatures.keys() & current.keys()), sha256=hashes))
        previous_hash = release['plan_sha256']
        signatures = current
        prior = candidates, entries
    return dict(status='passed', scope='saved evidence only', steps=steps)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('anchor', type=int, help='Version with a full anonymous HTTP report')
    parser.add_argument('target', type=int)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--resume-sha256', help='Trusted SHA-256 of the successful audit ending at target minus one')
    args = parser.parse_args()
    print(json.dumps(audit(args.root, args.anchor, args.target, resume_sha256=args.resume_sha256), indent=2))
