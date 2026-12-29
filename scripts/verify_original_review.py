"""Verify an image-reviewed batch through the isolated anonymous API."""

import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from functools import partial
import json
from pathlib import Path
from time import perf_counter

from kokusho_etl.providers import source_config
from scripts.check_editorial_registration_http import find_entries, rpc
from scripts.jirin_bulk_register import SOURCE_ID, build_items, checked_receipt
from scripts.register_facsimile_review import checked_review, prepare
from scripts.verify_published_search import sense_search_term


def reviewed_entries(path):
    raw = path.read_bytes()
    batch = json.loads(raw)
    if batch.get('source') == SOURCE_ID:
        identity, rows = checked_receipt(path, raw, batch)
        items = build_items(rows, source_config('ndl', SOURCE_ID), identity, path.name)
        source_ids = [SOURCE_ID] * len(rows)
    else:
        identity, rows = checked_review(path, raw, batch)
        items = prepare(rows, identity, path.name)
        source_ids = [row['source_id'] for row in rows]
    return identity, [(source_id, item['detail']) for source_id, item in zip(source_ids, items, strict=True)]


def check_detail(call, expected):
    source_id, detail = expected
    entry_id = detail['id']
    actual = call('get_entry', entry_id=entry_id)
    if actual != detail:
        raise ValueError(f'Anonymous detail differs for {entry_id}')
    return dict(source_id=source_id, key=actual['extraction_id'], entry=actual)


def check_form(call, group):
    _, term, missing = find_entries(call, group)
    if missing:
        raise ValueError(f'Anonymous search form {term!r} is missing for {missing}')


def check_senses(call, group):
    (source_id, term), expected = group
    missing = set(expected)
    offset = 0
    while missing:
        hits = call('search_senses', q=term, source_ids=[source_id],
                    page_size=100, page_offset=offset)
        missing.difference_update((row['id'], row['sense_id']) for row in hits)
        if missing and len(hits) <= 100:
            raise ValueError(f'Anonymous original senses are missing: {sorted(missing)}')
        offset += 100


def verify_batches(approvals, call):
    started = perf_counter()
    batches = [reviewed_entries(path) for path in approvals]
    entries = {}
    forms = defaultdict(set)
    senses = defaultdict(set)
    for _, expected in batches:
        for source, entry in expected:
            identifier = entry['id']
            if entries.setdefault(identifier, (source, entry)) != (source, entry):
                raise ValueError(f'Conflicting approvals for {identifier}')
            for form in entry['forms']:
                forms[source, form['text']].add(identifier)
            for sense in entry['senses']:
                term = sense_search_term(sense['definition_original'])
                senses[source, term].add((identifier, sense['id']))
    with ThreadPoolExecutor(max_workers=3) as pool:
        details = dict(zip(entries, pool.map(partial(check_detail, call), entries.values()), strict=True))
        for _ in pool.map(partial(check_form, call), forms.items()):
            pass
        for _ in pool.map(partial(check_senses, call), senses.items()):
            pass
    elapsed = perf_counter() - started
    reports = []
    for identity, expected in batches:
        records = [details[entry['id']] for _, entry in expected]
        reports.append(dict(status='passed', anonymous=True, approval_sha256=identity, details=records,
            entries=len(records), senses=sum(len(row['entry']['senses']) for row in records), seconds=elapsed))
    if len(reports) == 1:
        return reports[0]
    return dict(status='passed', anonymous=True, entries=len(entries), searches=len(forms)+len(senses),
                batches=reports, seconds=elapsed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('approval', type=Path, nargs='+')
    args = parser.parse_args()
    print(json.dumps(verify_batches(args.approval, partial(rpc, 3000)), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
