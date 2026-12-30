"""Run the full isolation writer and check its anonymous SQL functions before commit."""
import argparse
from io import BytesIO
import json
from pathlib import Path
from time import perf_counter

from kokusho_etl.storage import digest, load_json
from scripts import stage_editorial_registration as stage
from scripts.check_editorial_registration_http import check


def anonymous(conn, method, **params):
    if method == 'get_entry':
        return conn.execute('SELECT api.get_entry(%s) AS entry', (params['entry_id'],)).fetchone()['entry']
    values = params['q'], params['page_size'], params['page_offset'], params['source_ids']
    if method == 'search_entries' and params['query_mode'] == 'literal':
        return conn.execute("SELECT id FROM api.search_entries(%s,'literal',%s,%s,%s)", values).fetchall()
    if method == 'search_senses':
        return conn.execute('SELECT id,sense_id FROM api.search_senses(%s,false,%s,%s,%s)', values).fetchall()
    raise ValueError(f'Unexpected verification call: {method}')


def verify_scope(report, baseline, batch):
    expected = {d['key'] for d in batch['decisions'] if d['action'] in ('headword', 'transcribe')}
    if (report['status'] != 'applied' or report['conflicts'] or report['enriched'] or report['withdrawn']
            or report['redirects'] or report['indexed_tail_archives']
            or {r['key'] for r in report['registered']} != expected
            or sorted(report['retained'], key=lambda r: r['id']) !=
               sorted(stage.release_entries(baseline), key=lambda r: r['id'])):
        raise ValueError(f"Changed baseline or unexpected targets: {report['conflicts']}")


def changed_lines(prior, plan, batch):
    expected = {d['key']: d['action'] for d in batch['decisions']
                if d['action'] in ('transcribe', 'headword', 'non_headword')}
    delta = []
    for old, new in zip(BytesIO(prior), BytesIO(plan), strict=True):
        if old == new:
            continue
        before, after = json.loads(old), json.loads(new)
        key = before['key']
        action = expected.pop(key, None)
        outcome = 'excluded_non_headword' if action == 'non_headword' else 'ready'
        if (not action or key != after['key'] or before['dictionary'] != after['dictionary']
                or before['result'] not in ('literal_body_or_sense_boundary', 'editorial_hold', 'literal_headword_or_boundary')
                or after['result'] != outcome):
            raise ValueError(f'Unexpected delta at {key}')
        delta.append(new)
    if expected or not delta:
        raise ValueError('Missing reviewed changes')
    return b''.join(delta)


def verify_delta(conn, changed, registered):
    # verify_replayed_search checks api.get_entry and every canonical digest
    # in one anonymous SELECT. Reuse those same details within its role scope.
    def capture(connection, details):
        nonlocal checks

        def call(method, **params):
            if method == 'get_entry' and params['entry_id'] in details:
                return details[params['entry_id']]
            return anonymous(connection, method, **params)

        release = dict(plan_sha256=digest(changed), registered=registered)
        checks = check(call, changed, release, workers=1)
        if checks['failures'] or checks['found_entries'] != len(registered):
            raise ValueError(f"Anonymous search failed: {checks['failures'][:4]}")

    checks = None
    stage.verify_replayed_search(conn, registered, capture=capture)
    if checks is None:
        raise ValueError('Missing anonymous verification')
    return checks


def process(plan, prior, receipt, batch, *, apply_sha=None):
    sha = digest(plan)
    if apply_sha is not None and apply_sha != sha:
        raise ValueError('Rehearsal digest changed')
    if receipt['status'] != 'verified' or receipt['plan_sha256'] != batch['plan'] or digest(prior) != batch['plan']:
        raise ValueError('Unverified baseline')
    changed = changed_lines(prior, plan, batch)
    del prior
    with stage.connect() as conn:
        if conn.info.dbname != stage.DATABASE or conn.info.host != '127.0.0.1':
            raise ValueError('Expected isolated QA database')
        start = perf_counter()
        with conn.transaction(force_rollback=apply_sha is None):
            conn.execute("SET LOCAL lock_timeout='5s'")
            conn.execute('SELECT pg_advisory_xact_lock(724019)')
            stored = conn.execute('SELECT detail FROM published.provisional_releases WHERE source_id=%s',
                                  ('editorial-qa:'+batch['plan'],)).fetchone()
            if not stored or dict(stored['detail'], status='verified') != receipt:
                raise ValueError('Baseline release differs from the database')
            del stored
            report = stage.run(plan, sha, True, transaction=conn)
            del plan
            verify_scope(report, receipt, batch)
            written = perf_counter()
            checks = verify_delta(conn, changed, report['registered'])
        elapsed = perf_counter() - start
        if apply_sha is None and conn.execute(
                'SELECT 1 FROM published.provisional_releases WHERE source_id=%s',
                ('editorial-qa:'+sha,)).fetchone():
            raise ValueError('Unexpected release after rollback')
    return dict(status='rolled_back' if apply_sha is None else 'applied', plan_sha256=sha,
                baseline=batch['plan'], written=len(report['registered']), verified=checks['found_entries'],
                excluded=checks['checked_excluded_non_headwords'], queries=checks['queries'],
                scope='anonymous SQL in isolation transaction', write_seconds=written-start,
                transaction_seconds=elapsed, **({'receipt': report} if apply_sha is not None else
                                                {'registered': report['registered']}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', metavar='REHEARSAL_SHA256')
    args = parser.parse_args()
    root = Path('/review')
    result = process((root/'plan.jsonl').read_bytes(), (root/'prior.jsonl').read_bytes(),
                     load_json(root/'receipt.json'), load_json(root/'batch.json'), apply_sha=args.apply)
    print(json.dumps(result, ensure_ascii=False, indent=2))
