"""Find reviewed Genkai meanings whose printed heading matches a pending index row."""

from argparse import ArgumentParser
from collections import defaultdict
import json
from pathlib import Path
from time import perf_counter
import unicodedata

from kokusho_etl.storage import canonical, digest, save_immutable


def spelling(text):
    text = unicodedata.normalize('NFKC', text)
    return ''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c
                   for c in text if not c.isspace() and c not in '‐‑‒–—―－-・')


def heading_candidates(rows):
    pending = defaultdict(list)
    for row in rows:
        if not row['senses']:
            for heading in dict.fromkeys(map(spelling, row['heading'].split(';'))):
                if heading:
                    pending[row['page'], heading].append(row)

    for row in rows:
        parts = row['printed']
        if not row['senses'] or not row['receipt'] or not parts:
            continue
        printed = spelling(''.join(part['quote'] for part in parts))
        if not printed or printed in map(spelling, (*row['heading'].split(';'), row['reading'])):
            continue
        pages = {part['page'] for part in parts}
        if len(pages) != 1 or any(part['source_id'] != '992954' or not part.get('bbox') for part in parts):
            continue
        on_page = pending[next(iter(pages)), printed]
        same_reading = [peer for peer in on_page if spelling(peer['reading']) == spelling(row['reading'])]
        possible = same_reading or on_page
        if len(possible) == 1:
            peer, = possible
            yield dict(published={k: row[k] for k in ('key', 'id', 'heading', 'reading', 'pos', 'receipt')},
                       pending={k: peer[k] for k in ('key', 'id', 'heading', 'reading', 'pos')},
                       same_reading=bool(same_reading), printed=parts)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('snapshot', type=Path, help='JSONL of current index headings and published heading citations')
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    started = perf_counter()
    data = args.snapshot.read_bytes()
    rows = list(map(json.loads, data.splitlines()))
    if len({row['key'] for row in rows}) != len(rows):
        raise ValueError('Repeated Genkai index row')
    candidates = list(heading_candidates(rows))
    result = dict(index_rows=len(rows), compared=sum(bool(r['senses'] and r['printed']) for r in rows),
                  snapshot_sha256=digest(data), candidates=candidates, status='original_review_required')
    save_immutable(args.output, canonical(result))
    print(json.dumps(dict(candidates=len(candidates), index_rows=len(rows), seconds=perf_counter()-started)))


if __name__ == '__main__':
    main()
