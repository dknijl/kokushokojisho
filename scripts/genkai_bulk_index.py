"""Link the whole Genkai index to published and source-backed OCR records."""
import argparse
from collections import Counter
from functools import cache
from pathlib import Path
from time import perf_counter
import csv
import json
import re
import unicodedata

from kokusho_etl.langextract.corpus import load_profile, source_pages
from kokusho_etl.langextract.genkai_binding import load_catalog
from kokusho_etl.storage import digest
from scripts.prepare_editorial_registration import follow_genkai_receipts, review_region

STATUS = {
    'published': '語義公開済み',
    'prior_anchor': '索引近傍OCR・未校訂（位置推定）',
    'receipted_regions': '校訂記録の出典領域・未校訂OCR',
    'source_only': '本文対応保留・原本画像あり',
}
REVIEW_LEDGER = 'genkai-9012-review-consolidated-20261224-0419'


def lines(path):
    with path.open() as stream:
        return [json.loads(line) for line in stream]


def unique_index(rows, field):
    indexed = {row[field]: row for row in rows}
    if len(indexed) != len(rows):
        raise ValueError(f'Duplicate Genkai {field}')
    return indexed


def normalized(text):
    return re.sub(r'[\s\-・·]+', '', unicodedata.normalize('NFKC', text)).replace('ヿ', 'コト')


def region_citations(regions, pages, default_page):
    citations = []
    seen = set()
    for region in regions:
        page = pages.get(region.get('page', default_page))
        if page is None:
            return []
        i = region['box']
        expected = region.get('ocr_quote', region.get('quote'))
        if not expected or not expected.strip():
            return []
        rect = region['xyxy']
        a, b, *position = page['line_regions'][i] if 0 <= i < len(page['line_regions']) else (0, 0)
        if position != rect or page['raw_text'][a:b] != expected:
            # Older receipts number the filtered reading-order view. Recover
            # the stored OCR range only if both coordinates and text match.
            matched = review_region(page, dict(xyxy=rect, ocr_quote=expected), preserve_duplicates=True)
            if matched is None:
                return []
            a, b = matched['char_start'], matched['char_end']
        key = page['page'], a, b
        if key not in seen:
            citations.append(dict(page=page['page'], start=a, end=b, quote=expected,
                                  xyxy=rect, url=page['source_url'], canvas_id=page['iiif_canvas_id'],
                                  page_sha256=page['input_sha256']))
            seen.add(key)
    return citations


def anchored_excerpt(row, pages):
    page = pages[row['page']]
    a, b, quote = row['span_start'], row['span_end'], row['raw_ocr_quote']
    if not (0 <= a < b <= len(page['raw_text']) and page['raw_text'][a:b] == quote
            and page['source_url'] == row['scan_url'] and page['iiif_canvas_id'] == row['canvas_id']):
        raise ValueError(f'Existing Genkai excerpt differs from source: {row["index_id"]}')
    return [dict(page=row['page'], start=a, end=b, quote=quote, url=row['scan_url'],
                 canvas_id=row['canvas_id'], page_sha256=page['input_sha256'])]


def editorial_body_regions(row, pages):
    citations = []
    for sense in row['senses']:
        for segment in sense['source_segments']:
            page = pages[segment['page']]
            x, y, w, h = segment['image_region']
            for provider in segment.get('ocr_ranges', [segment]):
                a, b, quote = provider['char_start'], provider['char_end'], provider['raw_text']
                if (segment['source_id'] != '992954' or not 0 <= a < b <= len(page['raw_text'])
                        or page['raw_text'][a:b] != quote):
                    raise ValueError(f'Editorial source range differs from Genkai OCR: {row["key"]}')
                citations.append(dict(page=page['page'], start=a, end=b, quote=quote,
                                      xyxy=[x, y, x + w, y + h], url=page['source_url'],
                                      canvas_id=page['iiif_canvas_id'], page_sha256=page['input_sha256']))
    return citations


def build(public, plan, excerpts, dot, receipts):
    profile = load_profile('genkai')
    catalog = unique_index(load_catalog(profile)['entries'], 'key')
    published = unique_index(lines(public), 'index_id')
    if len(catalog) != 39409 or catalog.keys() != published.keys():
        raise ValueError('The public Genkai IDs differ from the fixed index')
    prior = unique_index(json.loads(excerpts.read_bytes()), 'index_id')
    isolated = {row['key']: row for row in lines(plan)
                if row['dictionary'] == 'genkai' and row['result'] == 'ready'}
    pages = {page['page']: page for page in source_pages(profile)}
    manifest = json.loads((dot / f'{REVIEW_LEDGER}-receipt.json').read_bytes())
    ledger = dot / f'{REVIEW_LEDGER}.jsonl'
    if digest(ledger.read_bytes()) != manifest['output_sha256']:
        raise ValueError('The Genkai review ledger differs from its receipt')
    reviews = unique_index(lines(ledger), 'index_id')
    if len(reviews) != 9012 or (reviews.keys() | prior.keys() | isolated.keys()) - catalog.keys():
        raise ValueError('The Genkai review or excerpt inventory differs from the index')

    @cache
    def load_receipt(name):
        if Path(name).name != name:
            raise ValueError('Unexpected Genkai receipt filename')
        raw = (receipts / name).read_bytes()
        return json.loads(raw), digest(raw)

    def reviewed_regions(key, review):
        name = review['receipt_file']
        receipt, sha = load_receipt(name)
        k = review['receipt_record_ordinal']
        if (review['receipt_sha256'] != sha or manifest['source_receipts'][name] != sha
                or not 0 <= k < len(receipt['records'])):
            raise ValueError(f'Changed Genkai receipt: {key}')
        record = receipt['records'][k]
        if record.get('index_id', record.get('index', {}).get('index_id')) != key:
            raise ValueError(f'Incorrect Genkai record ordinal: {key}')
        regions, _, chain = follow_genkai_receipts(record, receipt, manifest['source_receipts'], load_receipt, key)
        excerpts = region_citations(regions, pages, review['page'])
        proof = dict(receipt=name, sha256=sha, ordinal=k, earlier_receipts=chain)
        return excerpts, proof, record.get('checked_excerpt') or ''

    result = []
    for key, entry in catalog.items():
        live = published[key]
        page = pages[entry['page']]
        outcome = 'published' if live['sense_count'] else 'source_only'
        citations, proof = [], None
        reason = None
        if not live['sense_count']:
            if key in prior:
                if prior[key]['published_id'] != live['id']:
                    raise ValueError(f'Published Genkai ID changed: {key}')
                citations = anchored_excerpt(prior[key], pages)
                reason = 'adjacent_index_positions'
                outcome = 'prior_anchor'
            elif review := reviews.get(key):
                citations, proof, draft = reviewed_regions(key, review)
                if citations and (len(citations) > 1 or len(citations[0]['quote']) >= 8):
                    joined = normalized(''.join(q['quote'] for q in citations))
                    reason = ('draft_matches_source_regions' if draft and normalized(draft) in joined
                              else 'body_or_boundary_requires_review')
                    outcome = 'receipted_regions'
                    page = pages[citations[0]['page']]
                else:
                    reason = 'no_verified_body_region'
                    citations = []
            else:
                reason = 'no_prior_review_record'
            if not citations and key in isolated:
                editorial = isolated[key]
                citations = editorial_body_regions(editorial, pages)
                proof = dict(receipt=editorial['receipt'], sha256=editorial['receipt_sha256'],
                             ordinal=editorial['receipt_ordinal'], isolated_editorial_review=True)
                reason = 'isolated_review_source_regions'
                outcome = 'receipted_regions'
                page = pages[citations[0]['page']]
        result.append(dict(index_id=key,published_id=live['id'],page=page['page'],
                           headword=live['headword'],reading=live['reading'] or '',
                           published_senses=live['sense_count'], isolated_verified=key in isolated,
                           state=outcome,label=STATUS[outcome],reason=reason,
                           raw_ocr_quote='\n'.join(q['quote'] for q in citations),
                           citations=citations,proof=proof,scan_url=page['source_url'],
                           canvas_id=page['iiif_canvas_id']))
    return result


def write_load_script(csv_path):
    schema = Path(__file__).with_suffix('.sql').read_bytes()
    before, after = schema.split(b'-- @copy-whole-index@')
    with csv_path.with_name('load.sql').open('xb') as out:
        out.write(before)
        out.write(b'COPY ocr_candidate.genkai_whole_index FROM STDIN WITH '
                  b'(FORMAT csv, HEADER true, FORCE_NOT_NULL (headword, reading, raw_ocr_quote));\n')
        out.write(csv_path.read_bytes())
        out.write(b'\\.\n')
        out.write(after)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--public-index', type=Path, required=True)
    parser.add_argument('--editorial-plan', type=Path, required=True)
    parser.add_argument('--prior-excerpts', type=Path, required=True)
    parser.add_argument('--review-ledger', type=Path, required=True)
    parser.add_argument('--receipts', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--load-sql', action='store_true', help='Write the first-load SQL for the candidate database')
    args = parser.parse_args()
    start = perf_counter()
    result = build(args.public_index, args.editorial_plan, args.prior_excerpts, args.review_ledger, args.receipts)
    elapsed = perf_counter() - start
    args.output.mkdir(parents=True, exist_ok=True)
    data = args.output / 'whole-index.jsonl'
    with data.open('x') as out:
        for row in result:
            out.write(json.dumps(row, ensure_ascii=False) + '\n')
    csv_path = args.output / 'whole-index.csv'
    with csv_path.open('x', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=result[0].keys(), lineterminator='\n')
        writer.writeheader()
        for row in result:
            writer.writerow(dict(row, citations=json.dumps(row['citations'], ensure_ascii=False),
                                 proof=json.dumps(row['proof'],ensure_ascii=False) if row['proof'] else None))
    if args.load_sql:
        write_load_script(csv_path)
    report = dict(index_count=len(result), counts=dict(Counter(r['state'] for r in result)),
                  review_priorities=dict(Counter(r['reason'] for r in result if r['reason'])),
                  isolated_verified=sum(r['isolated_verified'] for r in result),
                  build_seconds=elapsed, total_seconds=perf_counter() - start,
                  data_sha256=digest(data.read_bytes()), csv_sha256=digest(csv_path.read_bytes()))
    (args.output / 'summary.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
