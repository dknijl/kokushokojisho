"""Verify OCR evidence and group unresolved editorial work by original scan."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from time import perf_counter
import json
import math
import re
import sys

from kokusho_etl.storage import digest
from scripts.editorial_packets import PRIORITY, rows
from scripts.editorial_public_senses import comparable_senses, covered_sense, index_public_senses
from scripts.render_ocr_candidate_search import NAMES


MODERN_FACSIMILES = {'863016', '1870620', '1870644', '1870670', '1870700', '1870727'}
IROHA = {'3438233', '3438234', '3438235'}


def source_pages(path):
    pages = {}
    for source, page, text, url, canvas in rows(path):
        key = str(source), int(page)
        if key in pages:
            raise ValueError(f'Duplicate OCR page: {key}')
        pages[key] = dict(text=text, url=url, canvas=canvas, sha256=digest(text.encode()))
    return pages


def resolved_keys(plan, decisions, facsimile):
    # The stage plan records exact reviewed entries and excluded independent marks.
    outcomes = {(r['dictionary'], r['key']): r['result'] for r in rows(plan)}
    resolved = {key for (_dictionary, key), result in outcomes.items()
                if result in ('ready', 'excluded_non_headword')}
    for path in decisions:
        receipt = json.loads(path.read_bytes())
        if receipt.get('source') != '863016':
            raise ValueError(f'Unexpected original-image review: {path}')
        resolved.update(r['key'] for r in receipt['entries'])
    for path, result in facsimile:
        raw = path.read_bytes()
        entries = json.loads(raw)['entries']
        receipt = json.loads(result.read_bytes())
        expected_ids = [str(int(digest(r['key'].encode())[:15],16)) for r in entries]
        if (receipt['status'] not in ('applied','verified_replay') or receipt['sha256'] != digest(raw)
                or receipt['registered'] != len(entries) or receipt['entry_ids'] != expected_ids):
            raise ValueError(f'Unverified facsimile registration: {path}')
        resolved.update(r['key'] for r in entries)
    return resolved


def bbox(cite):
    if rect := cite.get('xyxy'):
        x, y, right, bottom = rect
    elif rect := cite.get('bbox'):
        x, y, width, height = rect
        right, bottom = x + width, y + height
    else:
        return None
    if 0 <= x < right and 0 <= y < bottom and math.isfinite(right) and math.isfinite(bottom):
        return [x, y, right, bottom]
    raise ValueError(f'Invalid OCR box: {rect}')


def source_evidence(row, pages):
    source = row['source_id']
    primary_number = row['page']
    primary = pages.get((source, primary_number))
    if primary is None or primary['url'] != row['url']:
        return None, 'source_mismatch'
    claims = []
    for cite in row['citations']:
        number = cite['page']
        a, b = cite.get('start'), cite.get('end')
        if a is None and b is None:
            continue
        page = primary if number == primary_number else pages.get((source, number))
        quote = cite.get('quote')
        if quote is None and row['category'] == 'region' and len(row['citations']) == 1:
            quote = row['body']
        if (page is None or type(a) is not int or type(b) is not int
                or not 0 <= a < b <= len(page['text']) or page['text'][a:b] != quote
                or cite.get('source_url', cite.get('url', page['url'])) != page['url']
                or cite.get('canvas_id', page['canvas']) != page['canvas']
                or cite.get('page_sha256', page['sha256']) != page['sha256']):
            return None, 'source_mismatch'
        claims.append((number, a, b, bbox(cite)))
    if not claims:
        return [], 'page_only'
    if row['category'] == 'region':
        return claims, 'heading_or_annotation'
    if source in IROHA and (row['headword'].startswith('同')
                            or row['headword'] in ('人倫付','植物付','動物付')):
        return claims, 'heading_or_annotation'
    if ((source in MODERN_FACSIMILES or source == '992954') and not row['body']
            or source == '992954' and '位置推定' in row['label']):
        return claims, 'body_boundary'
    if not row['reading']:
        return claims, 'reading_unconfirmed'
    return claims, 'image_confirmation'


def reviewed_sections(path):
    if not path:
        return set()
    exclusions = set()
    image_digests = {}
    for row in json.loads(path.read_bytes())['sections']:
        image = (path.parent / row['image']).resolve()
        section = row['original_section_heading']
        kagaku_chapter = row['source_id'] == '2538644' and re.fullmatch(r'第[一二三四五六七八九十百]+', section)
        if ((row['source_id'] not in IROHA and not kagaku_chapter) or not image.is_relative_to(path.parent.resolve())
                or row['inspected'] is not True or not row['original_section_heading']):
            raise ValueError(f'Unconfirmed section heading: {row["id"]}')
        if image not in image_digests:
            image_digests[image] = digest(image.read_bytes())
        if image_digests[image] != row['image_sha256']:
            raise ValueError(f'Unconfirmed section heading: {row["id"]}')
        exclusions.add((row['source_id'],row['page'],row['id']))
    return exclusions


def reviewed_rescans(path, pages):
    if path is None:
        return {}
    repeats = {}
    for row in rows(path):
        source = row['source_id']
        repeated = (source, row['page'])
        canonical = (source, row['canonical_page'])
        if (row['inspected'] is not True or repeated == canonical or repeated in repeats
                or repeated not in pages or canonical not in pages
                or pages[repeated]['sha256'] != row['raw_ocr_sha256']
                or pages[canonical]['sha256'] != row['canonical_ocr_sha256']):
            raise ValueError(f'Unconfirmed or stale rescan reference: {repeated}')
        repeats[repeated] = canonical[1]
    if any((source, page) in repeats for (source, _), page in repeats.items()):
        raise ValueError('A rescan must point directly to a canonical scan')
    return repeats


def build(snapshot, pages, resolved, exclusions, *, rescans=None, rescan_references=None,
          public_senses=None, public_references=None):
    scan_tasks = defaultdict(list)
    anchors = defaultdict(list)
    seen = set()
    counts = Counter()
    matched_sections = set()
    for row in rows(snapshot):
        source, category, identifier = row['source_id'], row['category'], row['id']
        key = source, category, identifier
        if key in seen or source not in NAMES or category not in ('headword', 'region'):
            raise ValueError(f'Unknown or repeated editorial candidate: {key}')
        seen.add(key)
        if identifier in resolved and category == 'headword':
            counts[source, 'resolved'] += 1
            continue
        claims, reason = source_evidence(row, pages)
        section_key = source,row['page'],identifier
        if category == 'headword' and section_key in exclusions:
            if not claims:
                raise ValueError(f'Section heading lacks OCR location: {identifier}')
            matched_sections.add(section_key)
            counts[source,'confirmed_section_heading'] += 1
            continue
        if public_senses is not None:
            intervals, lexical, _ = public_senses
            if category == 'region' and claims and len(claims) == len(row['citations']):
                region_text = ''.join(pages[source,number]['text'][a:b] for number,a,b,_ in claims)
                if row['body'] == region_text and (sense := covered_sense(intervals, source, claims)):
                    counts[source,'covered_by_public_sense'] += 1
                    public_references.append(dict(kind='same_source', source_id=source, key=identifier,
                                                  page=row['page'], spans=claims, senses=[sense]))
                    continue
            if category == 'headword' and (references := comparable_senses(lexical,row)):
                counts[source,'with_public_comparisons'] += 1
                public_references.append(dict(kind='comparison', source_id=source, key=identifier,
                                              page=row['page'], senses=references))
        first = claims[0] if claims else None
        task = dict(id=identifier, category=category, page=row['page'], headword=row['headword'],
                    reading=row['reading'], reason=reason, source_spans=claims,
                    body_present=bool(row['body']) and category == 'headword')
        # Keep citations to other pages in active review. They can contain the
        # continuation or the only surviving OCR span for the following scan.
        canonical = rescans.get((source, row['page'])) if rescans else None
        if (canonical is not None and claims is not None
                and all(cite['page'] == row['page'] for cite in row['citations'])):
            if rescan_references is None:
                raise ValueError('A rescan is missing its reference output')
            counts[source, 'confirmed_rescan_reference'] += 1
            rescan_references.append(dict(task, source_id=source, canonical_page=canonical))
            continue
        scan_tasks[source, row['page']].append(task)
        if first and category == 'headword':
            anchors[source, *first[:3]].append(task)
    for tasks in anchors.values():
        if len(tasks) > 1:
            for task in tasks:
                task['reason'] = 'shared_source_anchor'
                task['other_candidates'] = sorted(t['id'] for t in tasks if t is not task)
    for (source, _page), tasks in scan_tasks.items():
        for task in tasks:
            counts[source, task['reason']] += 1
    if matched_sections != exclusions:
        raise ValueError('A reviewed section heading did not match the supplied snapshot')
    return scan_tasks, counts


def write_packets(path, scan_tasks, pages):
    packets = sorted(scan_tasks.items(), key=lambda pair: (
        min(PRIORITY[r['reason']] for r in pair[1]), -len(pair[1]), pair[0]))
    checksum = sha256()
    with path.open('xb') as out:
        for (source, number), tasks in packets:
            def layout(task):
                for n, start, _end, _box in task['source_spans'] or ():
                    if n == number:
                        return False, start, task['id']
                return True, 0, task['id']

            page = pages[source, number]
            packet = dict(source_id=source, edition=NAMES[source][1], page=number, url=page['url'],
                          canvas_id=page['canvas'], raw_ocr_sha256=page['sha256'],
                          tasks=sorted(tasks, key=layout))
            line = (json.dumps(packet, ensure_ascii=False) + '\n').encode()
            out.write(line)
            checksum.update(line)
    return checksum.hexdigest()


def write_review(args):
    begin = perf_counter()
    pages = source_pages(args.source_pages)
    if len(pages) != 5532:
        raise ValueError('Expected the complete 5,532-page OCR snapshot')
    resolved = resolved_keys(args.editorial_plan, args.jirin_review, args.facsimile_review)
    rescans = reviewed_rescans(args.rescan_review, pages)
    references = []
    published_references = []
    public = index_public_senses(args.published_senses,pages) if args.published_senses else None
    packets, counts = build(args.snapshot, pages, resolved, reviewed_sections(args.section_review),
                            rescans=rescans, rescan_references=references, public_senses=public,
                            public_references=published_references)
    args.output.mkdir(parents=True, exist_ok=True)
    packet_path = args.output / 'scan-packets.jsonl'
    packet_sha256 = write_packets(packet_path, packets, pages)
    by_dictionary = defaultdict(Counter)
    for (pid, reason), n in counts.items():
        by_dictionary[NAMES[pid][0]][reason] += n
    for (pid, _), tasks in packets.items():
        by_dictionary[NAMES[pid][0]]['scans_in_queue'] += 1
        by_dictionary[NAMES[pid][0]]['word_candidates'] += sum(r['category']=='headword' for r in tasks)
        by_dictionary[NAMES[pid][0]]['unparsed_regions'] += sum(r['category']=='region' for r in tasks)
    summary = dict(ocr_pages=len(pages), scan_packets=len(packets),
                   by_dictionary=by_dictionary, source_validation_seconds=perf_counter()-begin,
                   packets_sha256=packet_sha256)
    if public is not None:
        summary['published_senses_sha256'] = digest(args.published_senses.read_bytes())
        summary['published_reference_count'] = len(published_references)
        summary['stale_public_ranges'] = public[2]
    summary_path = args.output/'summary.json'
    summary_bytes = (json.dumps(summary, ensure_ascii=False, indent=2) + '\n').encode()
    with summary_path.open('xb') as out:
        out.write(summary_bytes)
    outputs = [(packet_path, packet_sha256), (summary_path, digest(summary_bytes))]
    reference_files = []
    if args.rescan_review:
        reference_files.append(('rescan-references.jsonl', references))
    if public is not None:
        reference_files.append(('published-sense-references.jsonl',published_references))
    for name, records in reference_files:
        reference_path = args.output/name
        checksum = sha256()
        with reference_path.open('xb') as out:
            for row in records:
                line = (json.dumps(row, ensure_ascii=False) + '\n').encode()
                out.write(line)
                checksum.update(line)
        outputs.append((reference_path, checksum.hexdigest()))
    return summary, outputs


def serve_review(args, requests, respond):
    """Recheck the locally generated proof while its input and output files stay fixed."""
    from scripts.editorial_cache import LocalWatch

    files = [args.snapshot, args.source_pages, args.editorial_plan, *args.jirin_review]
    files.extend(path for pair in args.facsimile_review for path in pair)
    section_bytes = None
    if args.section_review:
        files.append(args.section_review)
        section_bytes = args.section_review.read_bytes()
        files.extend(args.section_review.parent/row['image'] for row in json.loads(section_bytes)['sections'])
    if args.rescan_review:
        files.append(args.rescan_review)
    if args.published_senses:
        files.append(args.published_senses)
    files.extend(Path(__file__).with_name(name) for name in (
        Path(__file__).name, 'editorial_packets.py', 'editorial_public_senses.py',
        'editorial_cache.py', 'render_ocr_candidate_search.py'))
    inputs = LocalWatch([(path, None) for path in dict.fromkeys(files)])
    with inputs.resources, ThreadPoolExecutor(max_workers=4) as pool:
        if section_bytes is not None and args.section_review.read_bytes() != section_bytes:
            raise ValueError('Section review changed while opening the local evidence')
        summary, outputs = write_review(args)
        output_watch = LocalWatch(outputs)
        with output_watch.resources:
            hashes = list(pool.map(lambda item: digest(item[1].read()), inputs.handles))
            if not output_watch.verify(pool):
                raise ValueError('Output files changed during the full review check')
            if not inputs.intact():
                raise ValueError('Input files changed during the full review check')
            proof = digest(json.dumps([hashes, [checksum for _, checksum in outputs]]).encode())
            respond(dict(status='sealed', proof_sha256=proof, **summary))
            for line in requests:
                request = json.loads(line)
                if request != {'proof_sha256': proof}:
                    respond(dict(status='invalid_proof'))
                    continue
                try:
                    intact = inputs.intact() and output_watch.intact()
                except OSError:
                    intact = False
                if not intact:
                    respond(dict(status='stale'))
                    return
                respond(dict(status='passed', verification='local_watch', proof_sha256=proof,
                             packets_sha256=summary['packets_sha256'], scan_packets=summary['scan_packets']))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('snapshot', type=Path)
    parser.add_argument('--source-pages', type=Path, required=True)
    parser.add_argument('--editorial-plan', type=Path, required=True)
    parser.add_argument('--jirin-review', type=Path, action='append', default=[])
    parser.add_argument('--facsimile-review', type=Path, action='append', nargs=2, default=[],
                        metavar=('APPROVED', 'APPLIED'))
    parser.add_argument('--section-review', type=Path)
    parser.add_argument('--rescan-review', type=Path, help='Original-image-confirmed pairs of repeated scans')
    parser.add_argument('--published-senses', type=Path, help='Source-bound sense export from the live dictionary')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--serve', action='store_true', help='Check an unchanged local proof via macOS file events')
    args = parser.parse_args()
    if args.serve:
        serve_review(args, sys.stdin, lambda row: print(json.dumps(row, ensure_ascii=False), flush=True))
    else:
        summary, _ = write_review(args)
        print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
