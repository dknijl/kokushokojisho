"""Bind unregistered Dainihon candidates to coordinates in existing OCR."""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
from time import perf_counter

from kokusho_etl.ocr import checked_batch, read_ocr
from kokusho_etl.providers import artifact, source_config
from kokusho_etl.storage import digest
from kokusho_etl import structured
from kokusho_etl.structured import ADAPTERS, coordinate_lines, parse_heading


SOURCES = ('1870620', '1870644', '1870670', '1870700', '1870727')


def span(citation):
    return citation['start'], citation['end'], tuple(citation['bbox'])


def candidate_spans(row):
    citations = (row.get('entry_citations') or []) + (row.get('citations') or [])
    matching = {}
    for citation in citations:
        if citation.get('page') != row['page'] or not citation.get('bbox') or not citation.get('quote'):
            continue
        x, y, width, height = citation['bbox']
        key = f"{row['source_id']}_{row['page']}_{round(x)}_{round(y)}"
        if key == row['id'] and width > 0 and height > 0:
            matching[span(citation), citation['quote']] = citation
    return matching.values()


def previous_anchors(raw):
    anchors = {}
    for row in map(json.loads, raw.splitlines()):
        locations = row['locations']
        if len(locations) == 1 and len(locations[0]['candidate_ids']) == 1:
            key, = locations[0]['candidate_ids']
            if key in anchors:
                raise ValueError(f'Duplicate prior coordinate for {key}')
            anchors[key] = locations[0]['citation']
    return anchors


def index_volume(source, candidates, batch, earlier):
    manifest, pages, _ = read_ocr(batch)
    canvases = {int(c['label']): c for c in manifest['sequences'][0]['canvases']}
    bound, held = [], []
    seen = set()
    for page in pages:
        number = page['page']
        if number not in candidates:
            continue
        seen.add(number)
        text = page['contents']
        page_hash = digest(text.encode())
        column_starts = {span(line['segments'][0]): line for line in
                         coordinate_lines(page, canvases[number], ADAPTERS[source])}
        for row in candidates[number]:
            key = row['id']
            choices = list(candidate_spans(row))
            identity = dict(id=key, source_id=source, page=number)
            if len(choices) != 1:
                reason = 'ambiguous_candidate_box' if choices else 'no_candidate_box'
            else:
                citation, = choices
                start, end, _ = position = span(citation)
                if not 0 <= start < end <= len(text) or text[start:end] != citation['quote']:
                    reason = 'ocr_text_differs'
                else:
                    line = column_starts.get(position)
                    parsed = parse_heading(line, 'dainihon') if line else None
                    if parsed:
                        kind = 'edition_heading'
                    elif line and line['at_head_indent']:
                        kind = 'column_start'
                    else:
                        kind = 'indented' if line else 'outside_column_start'
                    bound.append(dict(**identity, kind=kind, candidate=row['headword'], reading=row['reading'],
                                      body_length=len(row.get('body') or ''), parsed=parsed,
                                      source_page_sha256=page_hash, citation=citation, prior_anchor=key in earlier))
                    continue
            held.append(dict(**identity, reason=reason))
    if seen != candidates.keys():
        raise ValueError(f'Existing OCR is missing {source} scans {sorted(candidates.keys() - seen)}')
    return bound, held


def volume_totals(bound, held, earlier):
    counts = Counter(unregistered=len(bound) + len(held), bound=len(bound))
    differences = []
    for row in bound:
        kind, citation, key = (row[k] for k in ('kind', 'citation', 'id'))
        counts[kind] += 1
        counts['long_body'] += row['body_length'] > 420
        prior = earlier.get(key)
        if not prior:
            counts['new_between_4_and_420'] += 4 <= row['body_length'] <= 420
            counts['new_heading_cue'] += kind == 'edition_heading'
        else:
            counts['prior_anchors'] += 1
            if span(prior) == span(citation) and prior['quote'] == citation['quote']:
                counts['prior_anchor_reproduced'] += 1
            else:
                differences.append(dict(id=key, reason='different_original_range'))
    for row in held:
        counts[row['reason']] += 1
        if row['id'] in earlier:
            counts['prior_anchors'] += 1
            differences.append(dict(id=row['id'], reason=row['reason']))
    return counts, differences


def load_validated(directory, layout_hash):
    if directory is None:
        return {}, {}, None
    receipt = (directory / 'summary.json').read_bytes()
    previous = json.loads(receipt)
    if previous.get('layout_sha256') != layout_hash:
        return {}, {}, None
    raw = (directory / 'anchors.jsonl').read_bytes()
    if digest(raw) != previous['anchors_sha256']:
        raise ValueError('Previously validated Dainihon anchors changed')
    rows = {row['id']: row for row in map(json.loads, raw.splitlines())}
    if len(rows) != previous['counts']['bound']:
        raise ValueError('Previously validated Dainihon anchors do not reconcile')
    return rows, previous['ocr_batches'], digest(receipt)


def reuse_volume(candidates, batch, earlier, validated):
    rows = []
    for page in candidates.values():
        for row in page:
            key = row['id']
            cached = validated.get(key)
            if (not cached or (cached['source_id'], cached['page']) != (row['source_id'], row['page'])
                    or list(candidate_spans(row)) != [cached['citation']]):
                return None
            rows.append(dict(cached, candidate=row['headword'], reading=row['reading'],
                             body_length=len(row.get('body') or ''), prior_anchor=key in earlier))
    # Keep the content-addressed source check even when its geometry can be reused.
    for name in ('manifest.json', 'fulltext.json'):
        artifact(batch, name)
    return rows


def run(snapshot, previous, output, validated_index=None):
    started = perf_counter()
    raw = snapshot.read_bytes()
    prior_raw = previous.read_bytes() if previous else b''
    prior = previous_anchors(prior_raw)
    layout_hash = digest(Path(structured.__file__).read_bytes())
    validated, previous_batches, validated_receipt = load_validated(validated_index, layout_hash)
    candidates = defaultdict(lambda: defaultdict(list))
    keys = set()
    for row in map(json.loads, raw.splitlines()):
        source = row['source_id']
        if source not in SOURCES or row['id'] in keys:
            raise ValueError(f'Unexpected candidate in Dainihon snapshot: {row["id"]}')
        keys.add(row['id'])
        candidates[source][row['page']].append(row)
    if not keys:
        raise ValueError('Empty Dainihon snapshot')

    counts, volumes, bound, held, differences = Counter(), {}, [], [], []
    batches, reused = {}, []
    for source, pages in sorted(candidates.items()):
        batch_id, batch = checked_batch(source_config('ndl', source))
        batches[source] = batch_id
        located = reuse_volume(pages, batch, prior, validated) if previous_batches.get(source) == batch_id else None
        if located is None:
            located, unknown = index_volume(source, pages, batch, prior)
        else:
            unknown = []
            reused.append(source)
        volume, changes = volume_totals(located, unknown, prior)
        volumes[source] = dict(volume)
        counts.update(volume)
        bound.extend(located)
        held.extend(unknown)
        differences.extend(changes)
    if {r['id'] for r in bound + held} != keys or len(bound) + len(held) != len(keys):
        raise ValueError('Dainihon candidate inventory did not reconcile')
    if counts['prior_anchors'] != counts['prior_anchor_reproduced'] + len(differences):
        raise ValueError('Prior Dainihon anchors did not reconcile')

    output.mkdir()
    hashes = {}
    for name, rows in (('anchors', bound), ('unbound', held)):
        data = ''.join(json.dumps(row, ensure_ascii=False) + '\n' for row in rows).encode()
        (output / f'{name}.jsonl').write_bytes(data)
        hashes[f'{name}_sha256'] = digest(data)
    summary = dict(counts=counts, by_source=volumes, prior_differences=differences,
                   snapshot_sha256=digest(raw), previous_sha256=digest(prior_raw) if previous else None,
                   layout_sha256=layout_hash, ocr_batches=batches, reused_sources=reused,
                   validated_receipt_sha256=validated_receipt,
                   **hashes, seconds=perf_counter() - started)
    (output / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n')
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('snapshot', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--previous', type=Path)
    parser.add_argument('--validated-index', type=Path,
                        help='Reuse checked anchors for unchanged OCR batches with identical citation ranges')
    args = parser.parse_args()
    print(json.dumps(run(args.snapshot, args.previous, args.output, args.validated_index), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
