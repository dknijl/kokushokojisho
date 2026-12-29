"""Match ranked Kagakushu OCR markers to published source citations."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from kokusho_etl.storage import digest


SOURCE = '2538644'
PENDING = '未登録のOCR見出し候補'


def intersects(left, right):
    x, y, width, height = left
    a, b, w, h = right
    return max(x, a) < min(x + width, a + w) and max(y, b) < min(y + height, b + h)


def placed_below(point, box):
    x, y, w, _ = box
    return x - 25 <= point['x'] <= x + w + 25 and -135 <= point['y'] - y <= 65


def index_headings(publication):
    indexed = defaultdict(list)
    by_mark = defaultdict(list)
    for row in map(json.loads, publication.splitlines()):
        if row['engine'] != 'editorial-registration':
            continue
        images = {r['page']: r['image_sha256'] for r in row.get('attestation_reviews', [])}
        for cite in row['headword_citations']:
            if (cite['source_id'] != SOURCE or not cite.get('bbox')
                    or cite.get('evidence_kind') != 'image_transcription_unreviewed'):
                continue
            image_sha256 = images.get(cite['page'], row.get('image_sha256'))
            if not image_sha256:
                continue
            ranges = cite.get('ocr_ranges', [])
            for span in ranges:
                key = (cite['page'], cite['canvas_id'], span['char_start'], span['char_end'], span['raw_text'])
                indexed[key].append((row, cite['bbox'], image_sha256))
            # The registered marker can identify a heading even when the OCR
            # line includes text beyond the end of that heading.
            key = (row['key'], cite['page'], cite['canvas_id'])
            by_mark[key].append((row, cite['bbox'], image_sha256))
    return indexed, by_mark


def reconcile(triage, publication):
    indexed, by_mark = index_headings(publication)
    for frame in map(json.loads, triage.splitlines()):
        for mark in frame['points']:
            if mark['status'] != PENDING:
                continue
            claim = mark['point']['ocr']
            key = frame['page'], frame['canvas'], claim['start'], claim['end'], claim['quote']
            peers = {row['id']: row for row, box, image_sha256 in indexed.get(key, ())
                     if frame['image_sha256'] == image_sha256 and intersects(claim['bbox'], box)
                     and placed_below(mark['point'], box)}
            x, y = mark['point']['x'], mark['point']['y']
            marker_key = f"kagakushu:{SOURCE}_{frame['page']}:red:{x}:{y}"
            mark_key = (marker_key, frame['page'], frame['canvas'])
            peers.update((row['id'], row) for row, box, image_sha256 in by_mark.get(mark_key, ())
                         if frame['image_sha256'] == image_sha256 and placed_below(mark['point'], box))
            info = dict(mark_id=mark['id'], page=frame['page'], point=[mark['point']['x'], mark['point']['y']],
                        image_sha256=frame['image_sha256'], ocr_sha256=frame['ocr_sha256'], ocr=claim)
            if len(peers) == 1:
                old, = peers.values()
                yield dict(info, status='published', id=old['id'], key=old['key'],
                           headword=old['head'], reading=old['reading'])
            else:
                yield dict(info, status='ambiguous' if peers else 'pending', ids=sorted(peers))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('triage', type=Path)
    parser.add_argument('published_citations', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    triage = args.triage.read_bytes()
    publication = args.published_citations.read_bytes()
    matched = list(reconcile(triage, publication))
    args.output.mkdir()
    records = ''.join(json.dumps(row, ensure_ascii=False) + '\n' for row in matched).encode()
    (args.output / 'matches.jsonl').write_bytes(records)
    summary = dict(triage_sha256=digest(triage), publication_sha256=digest(publication), matches_sha256=digest(records),
                   by_status=Counter(r['status'] for r in matched),
                   published_without_reading=sum(r['status'] == 'published' and not r['reading'] for r in matched))
    (args.output / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == '__main__':
    main()
