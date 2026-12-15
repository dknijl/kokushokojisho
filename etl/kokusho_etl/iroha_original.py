"""Extract NDL 色葉字類抄 outside published coverage, without touching a DB."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re

from .langextract.baseline import project_predictions
from .langextract.corpus import load_profile, source_pages
from .langextract.early import HEADER, KANA, VOLUMES, check_column, excluded_pages
from .providers import artifact, batch_for
from .storage import canonical, digest, load_json, save_immutable

VERSION = 'iroha-original-1'
ROOT = Path('data/processed/iroha_original')
CHECKS = Path('docs/evidence/iroha_original_checks.json')
SUMMARY = Path('docs/evidence/iroha_original.json')
EXISTING = Path('config/extraction/iroha-middle-3.json')
EXAMPLE = Path('data/processed/iroha-3438234-3/example-31.jpg')
TOKEN = re.compile(f'({HEADER})({KANA})?')
# Only these three manifests have been checked at the thresholds below.
COUNT = {'上': 106, '中': 113, '下': 129}
BODY = {'上': range(10, 106), '中': range(3, 112), '下': range(4, 118)}


def candidate(page, line):
    """Broad, high-noise proposal, never sufficient for acceptance."""
    a, b, left, top, right, bottom = line
    match = TOKEN.fullmatch(page['raw_text'][a:b])
    width = right - left
    if match and width >= 130 and .57 <= (bottom-top)/width/len(match[1]) <= 1.35:
        return match.groups()


def cite(page, line, start=None, end=None):
    a, b, x, y, right, bottom = line
    start, end = a if start is None else start, b if end is None else end
    if not a <= start < end <= b:
        raise ValueError('Field outside OCR box')
    return dict(page_id=page['id'], page=page['page'], start=start, end=end,
                quote=page['raw_text'][start:end], bbox=[x, y, right-x, bottom-y],
                source_url=page['source_url'], canvas_id=page['iiif_canvas_id'])


def aligned(head, other):
    try:
        check_column([head, other])
    except ValueError:
        return False
    return True


def extract_page(page, check=None):
    """Group by physical OCR box. Each accepted field needs an image check and literal span."""
    rows = check['rows'] if check else []
    notes = check['definitions'] if check else {}
    approved = {row[0]: row for row in rows}
    if len(approved) != len(rows) or set(notes) - {str(start) for start in approved}:
        raise ValueError('Duplicate or orphaned check')
    lines = page['line_regions']
    at = {line[0]: line for line in lines}
    boxes = defaultdict(list)
    readings = []
    for line in lines:
        boxes[tuple(line[2:])].append(line)
        if re.fullmatch(KANA, page['raw_text'][line[0]:line[1]]):
            readings.append(line)
    entries, held, used = [], [], set()

    def accept_field(anchor, pair):
        start, text = pair
        line = at.get(start)
        if (not line or page['raw_text'][start:line[1]] != text or
                len(boxes[tuple(line[2:])]) != 1 or not aligned(anchor, line)):
            raise ValueError(f"Unresolved reading or gloss {page['id']} {pair}")
        return cite(page, line)

    for group in boxes.values():
        proposal = next(((line, match) for line in group if (match := candidate(page, line))), None)
        if not proposal:
            continue
        head, (name, fused) = proposal
        start = head[0]
        reason = None
        if len(group) != 1:
            reason = 'duplicate_ocr_box'
        elif name.endswith(('附', '付', '同', '也')):
            reason = 'possible_category_or_annotation'
        elif start not in approved:
            reason = 'image_not_confirmed' if check else 'image_not_checked'
        if reason:
            options = [cite(page, r) for r in readings if aligned(head, r)] if not fused else []
            if len(options) > 1 and reason.startswith('image_'):
                reason = 'ambiguous_parallel_readings'
            held.append(dict(page_id=page['id'], reason=reason, citations=[cite(page, line) for line in group],
                             proposed_heading=cite(page, head, end=start+len(name)),
                             aligned_kana=[cite(page, head, start=start+len(name))] if fused else options))
            continue
        _, expected, *reading = approved.pop(start)
        if (name != expected or (fused and reading != [start+len(name), fused]) or
                (reading and (len(reading) != 2 or not re.fullmatch(KANA, reading[1])))):
            raise ValueError(f"Checked heading differs from OCR {page['id']} {start}")
        # In a fused token both fields cite the original box, never inferred glyph boxes.
        citations = [cite(page, head, end=start+len(name))]
        if fused:
            citations.append(cite(page, head, start=start+len(name)))
        elif reading:
            citations.append(accept_field(head, reading))
        senses = []
        if str(start) in notes:
            gloss = accept_field(head, notes[str(start)])
            if gloss['quote'] in ('同', '已上同') or '〓' in gloss['quote']:
                raise ValueError('Unresolved annotation cannot be a definition')
            citations.append(gloss)
            senses.append(dict(definition_original=gloss['quote'], citations=[gloss]))
        for c in citations:
            span = set(range(c['start'], c['end']))
            if used & span:
                raise ValueError('Reused OCR span')
            used.update(span)
        entries.append(dict(
            id=f"iroha-original:{page['id']}:{start}", source_id=page['source_id'], page=page['page'],
            headword=name, reading=reading[1] if reading else '', part_of_speech=None,
            original_text='\n'.join(c['quote'] for c in citations), citations=citations, senses=senses,
            status='machine_extracted', ocr_status='uncorrected', parser_version=VERSION,
            image_sha256=check['image_sha256'], input_sha256=page['input_sha256'],
            deferred_fields=['other_readings', 'other_notes'] + ([] if reading else ['reading']) +
                            ([] if senses else ['definition'])))
    if approved:
        raise ValueError(f"Checks outside distinct candidate boxes {page['id']} {approved}")
    projected, audit = project_predictions(entries, [page])
    if audit['unlocated_fields']:
        raise ValueError(audit)
    for entry, projection in zip(entries, projected, strict=True):
        entry['fields'] = projection['fields']
    return entries, held


def verify_scan(page, canvas, check, downloader):
    from scripts.fetch_printed_scans import acquire, image_url

    pin = check['image_sha256']
    url = image_url(canvas, page)
    if page['input_sha256'] != check['ocr_sha256']:
        raise ValueError('OCR differs from image check')
    if page['id'] == '3438234_31' and EXAMPLE.is_file():
        cfg = load_json(EXISTING)
        if cfg['example_image_sha256'] != pin or not any(
                ex['page'] == 31 and ex['source_url'] == page['source_url'] for ex in cfg['examples']):
            raise ValueError('Wrong example scan')
        path = EXAMPLE
    else:
        folder = ROOT / page['source_id']
        path = folder / f"{page['page']}.jpg"
        if downloader:
            acquire(page, canvas, folder, pin, downloader)
        expected = dict(canvas=canvas['@id'], url=url, batch_id=page['batch_id'],
                        ocr_sha256=page['input_sha256'], sha256=pin)
        if load_json(path.with_suffix('.iiif.json')) != expected:
            raise ValueError('Invalid image receipt')
    if digest(path.read_bytes()) != pin:
        raise ValueError('Changed image')


def prepare_volume(volume, checks, downloader=None):
    profile = load_profile('iroha', volume)
    pid = profile['source_id']
    pages = source_pages(profile)  # Validates PDM, immutable artifacts, profiles and row identities.
    batch_id, batch = batch_for(pages[0]['source'])
    canvases = json.loads(artifact(batch, 'manifest.json'))['sequences'][0]['canvases']
    by_number = {int(c['label']): c for c in canvases}
    public = excluded_pages(profile, None)
    existing = set()
    if volume == '中':
        cfg = load_json(EXISTING)
        if (cfg['source_id'], cfg['page']) != (pid, 3):
            raise ValueError('Existing image transcription moved')
        existing.add(3)
    numbers = set(range(1, COUNT[volume]+1))
    if (set(by_number) != numbers or len(canvases) != len(numbers) or public & existing or
            not public <= numbers or {p['page'] for p in pages} != numbers-public or
            len(pages) != len(numbers-public)):
        raise ValueError('Unexpected manifest or overlapping page sets')
    applicable = {k: v for k, v in checks.items() if k.startswith(pid + '_')}
    entries, held, ledger = [], [], []
    for page in pages:
        n = page['page']
        if n in existing:
            if page['input_sha256'] != cfg['ocr_sha256']:
                raise ValueError('Existing transcription OCR changed')
            continue
        c = by_number[n]
        if (page['batch_id'] != batch_id or c['@id'] != page['iiif_canvas_id'] or
                (c['width'], c['height']) != (5137, 4096)):
            raise ValueError('Unexpected canvas identity or scale')
        check = applicable.pop(page['id'], None)
        accepted, unresolved = [], []
        if not page['raw_text'].strip():
            state = 'empty_ocr'
        elif n not in BODY[volume]:
            state = 'appendix_examples' if volume == '下' and 122 <= n <= 124 else 'outside_body'
        elif not page['line_regions']:
            state = 'missing_coordinates'
        else:
            if check:
                verify_scan(page, c, check, downloader)
            accepted, unresolved = extract_page(page, check)
            state = 'checked_in_part' if accepted else ('held' if unresolved else 'no_candidate')
        if check and not accepted:
            raise ValueError('Checked image yielded no accepted fields')
        entries.extend(accepted)
        held.extend(unresolved)
        ledger.append(dict(page=n, page_id=page['id'], input_sha256=page['input_sha256'],
                           canvas_id=page['iiif_canvas_id'], source_url=page['source_url'],
                           regions=len(page['line_regions']), state=state,
                           entries=len(accepted), held=len(unresolved)))
    if applicable:
        raise ValueError(f'Check intersects excluded or unknown pages {list(applicable)}')
    summary = dict(volume=volume, source_id=pid, edition=pages[0]['source']['edition_label'],
                   canvases=len(canvases), public=sorted(public), existing=sorted(existing),
                   processed=len(ledger), entries=len(entries), readings=sum(bool(e['reading']) for e in entries),
                   definitions=sum(len(e['senses']) for e in entries), held=len(held),
                   reasons=Counter(item['reason'] for item in held),
                   states={s: [r['page'] for r in ledger if r['state'] == s]
                           for s in sorted({r['state'] for r in ledger})})
    return dict(source_id=pid, source=pages[0]['source'], batch_id=batch_id,
                artifact_sha256=batch['files']['fulltext.json']['sha256'], parser_version=VERSION,
                parser_sha256=digest(Path(__file__).read_bytes()), checks_sha256=digest(canonical(checks)),
                entries=entries, unresolved=held, pages=ledger, summary=summary)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--fetch', action='store_true', help='Fetch missing pinned PDM scans only')
    mode.add_argument('--check', action='store_true', help='Compute and audit offline without saving results')
    args = parser.parse_args()
    downloader = None
    if args.fetch:
        import urllib.request
        from scripts.fetch_printed_scans import Downloader, ScanRedirect
        downloader = Downloader(1.5)
        downloader.opener = urllib.request.build_opener(ScanRedirect())
    checks = load_json(CHECKS)
    if not all(k.partition('_')[0] in {v[1] for v in VOLUMES.values()} for k in checks):
        raise ValueError('Unknown edition in checks')
    summaries = []
    for volume in VOLUMES:
        result = prepare_volume(volume, checks, downloader)
        raw = canonical(result)
        if not args.check:
            save_immutable(ROOT / (result['source_id'] + '.json'), raw)
        summaries.append(dict(**result['summary'], batch_id=result['batch_id'],
                              artifact_sha256=result['artifact_sha256'], output_sha256=digest(raw)))
        print(json.dumps(summaries[-1], ensure_ascii=False), flush=True)
    if not args.check:
        evidence = dict(parser_version=VERSION, parser_sha256=result['parser_sha256'],
                        checks_sha256=result['checks_sha256'], volumes=summaries)
        save_immutable(SUMMARY, (json.dumps(evidence, ensure_ascii=False, indent=2)+'\n').encode())


if __name__ == '__main__':
    main()
