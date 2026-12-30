"""Register reviewed Dainihon, Kagakushu, and Iroha fields in the isolated database."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from itertools import groupby
from pathlib import Path
import json
import re

from psycopg.types.json import Jsonb

from kokusho_etl.database import connect
from kokusho_etl.langextract.publication import extracted_senses, public_citations, record_forms, write_publication
from kokusho_etl.providers import source_config
from kokusho_etl.storage import canonical, digest, save_immutable
from scripts.import_coordinates import verify_search
from scripts.editorial_citation_index import AVAILABLE
from scripts.link_reviewed_candidates import link_candidates
from scripts.reconcile_kagaku_headings import placed_below
from scripts.verify_published_search import IROHA_SOURCES, KAGAKUSHU_SOURCE, sense_search_term, use_generic_plan


SOURCES = {'1870620', '1870644', '1870670', '1870700', '1870727', '2538644', '3438233', '3438234', '3438235'}
DATABASE = 'kojimaru_editorial_qa'
FIELDS = ('headword', 'reading', 'part_of_speech', 'definition', 'annotations', 'printed_context', 'variants')
IROHA_PRIOR_FIELDS = {'prior_reading_receipt': 'reading', 'prior_annotation_receipt': 'annotations'}
DAINIHON_READING_SEPARATORS = str.maketrans('', '', '-‐‑‒–—―－')


def load_review(path, *, supplement=False):
    data = path.read_bytes()
    return checked_review(path, data, json.loads(data), supplement=supplement)


def check_candidate_heading_anchor(row):
    """Require the candidate's OCR anchor to belong to the reviewed entry."""
    anchor = row.get('candidate_heading_anchor')
    if anchor is None:
        return
    x, y, width, height = anchor['bbox']
    start, end, quote = anchor['start'], anchor['end'], anchor['quote']
    key = f"{row['source_id']}_{row['page']}_{round(x)}_{round(y)}"
    if (row['key'] != key or anchor['page'] != row['page'] or width <= 0 or height <= 0
            or not 0 <= start < end or len(quote) != end - start):
        raise ValueError(f'Candidate heading anchor differs from its original key: {row["key"]}')
    for name in ('headword', 'reading'):
        for value in row['fields'].get(name, []):
            for cite in value['source_segments']:
                if cite['page'] != row['page']:
                    continue
                left, top, w, h = cite['image_region']
                overlap = (max(0, min(x + width, left + w) - max(x, left))
                           * max(0, min(y + height, top + h) - max(y, top)))
                if overlap <= 0 or overlap * 2 < min(width * height, w * h):
                    continue
                for span in cite.get('ocr_ranges', [cite]):
                    first = max(start, span['char_start'])
                    stop = min(end, span['char_end'])
                    if first >= stop:
                        continue
                    original = quote[first - start:stop - start]
                    reviewed = span['raw_text'][first - span['char_start']:stop - span['char_start']]
                    if original == reviewed:
                        return
    raise ValueError(f'Original headword or reading misses the candidate heading anchor: {row["key"]}')


def checked_review(path, data, batch, *, supplement=False):
    root = path.parent.resolve()
    sources = SOURCES | {'3439535'} if supplement else SOURCES
    images = {}
    locations = {}
    for image in batch['images']:
        key = image['source_id'], image['page']
        location = (root / image['file']).resolve()
        if key in images or key[0] not in sources or not location.is_relative_to(root):
            raise ValueError(f'Image differs from the review: {key}')
        images[key] = image
        locations[key] = location

    def verify_image(key):
        if digest(locations[key].read_bytes()) != images[key]['sha256']:
            raise ValueError(f'Image differs from the review: {key}')

    if len(images) < 3:
        for key in images:
            verify_image(key)
    else:
        with ThreadPoolExecutor(max_workers=6) as pool:
            list(pool.map(verify_image, images))
    entries = batch['entries']
    if not entries or len({r['key'] for r in entries}) != len(entries):
        raise ValueError('Empty or duplicate reviewed entries')
    for r in entries:
        key = r['source_id'], r['page']
        image = images[key]
        if (r['inspected'] is not True or not r['note'].strip()
                or r['image_sha256'] != image['sha256'] or len(r['fields']['headword']) != 1
                or any(len(r['fields'].get(name, [])) > 1 for name in ('reading','part_of_speech'))
                or any(name not in FIELDS for name in r['fields'])):
            raise ValueError(f'Unconfirmed original-image review: {r["key"]}')
        pending = r.get('pending_fields', {})
        if (not isinstance(pending, dict)
                or any(name not in FIELDS[1:] or name in r['fields']
                       or not isinstance(reason, str) or not reason.strip()
                       for name, reason in pending.items())):
            raise ValueError(f'Invalid pending fields: {r["key"]}')
        if 'prior_definition_receipt' in r:
            prior = r['prior_definition_receipt']
            if (not supplement or r['source_id'] != KAGAKUSHU_SOURCE or 'definition' not in r['fields']
                    or not isinstance(prior, str) or not re.fullmatch(r'[0-9a-f]{64}', prior)):
                raise ValueError(f'Invalid prior definition receipt: {r["key"]}')
        for proof, field in IROHA_PRIOR_FIELDS.items():
            if proof in r:
                prior = r[proof]
                if (not supplement or r['source_id'] not in IROHA_SOURCES or field not in r['fields']
                        or not isinstance(prior, str) or not re.fullmatch(r'[0-9a-f]{64}', prior)):
                    raise ValueError(f'Invalid prior {field} receipt: {r["key"]}')
        frames = {r['page']: (image, r['crop_bounds'])}
        for page, proof in enumerate(r.get('continuations', []), r['page'] + 1):
            if proof['page'] != page or (r['source_id'], page) not in images:
                raise ValueError(f'Invalid continuation page: {r["key"]} {page}')
            continuation = images[r['source_id'], page]
            if continuation['sha256'] != proof['image_sha256']:
                raise ValueError(f'Continuation image differs from its receipt: {r["key"]} {page}')
            crop = (root / proof['crop_file']).resolve()
            if not crop.is_relative_to(root) or digest(crop.read_bytes()) != proof['crop_sha256']:
                raise ValueError(f'Continuation crop differs from its receipt: {r["key"]} {page}')
            frames[page] = (continuation, proof['crop_bounds'])
        for scan, (l,t,end,bottom) in frames.values():
            if not (0 <= l < end <= scan['size'][0] and 0 <= t < bottom <= scan['size'][1]):
                raise ValueError('Review frame falls outside the original image')
        used_pages = set()
        for name, values in r['fields'].items():
            if not values or not all(v['source_segments'] for v in values):
                raise ValueError(f'Field lacks an original-image citation: {r["key"]} {name}')
            for value in values:
                if not value['text'].strip() or value['text'] != ''.join(c['raw_text'] for c in value['source_segments']):
                    raise ValueError(f'Displayed field differs from its transcribed lines: {r["key"]} {name}')
                if name in ('headword', 'variants'):
                    spelling_pages = [page for page, _ in groupby(c['page'] for c in value['source_segments'])]
                    if spelling_pages != list(range(r['page'], r['page'] + len(spelling_pages))):
                        raise ValueError(f'Heading or variant does not follow original page order: {r["key"]}')
                for c in value['source_segments']:
                    x,y,w,h = c['image_region']
                    page = c['page']
                    if (c['source_id'] != r['source_id'] or page not in frames or
                            (page != r['page'] and name in ('reading', 'part_of_speech'))):
                        raise ValueError(f'Field cites an invalid source page: {r["key"]} {name} {page}')
                    scan, (l,t,end,bottom) = frames[page]
                    if (c['iiif_canvas_id'] != scan['canvas']
                            or not (l <= x < x+w <= end and t <= y < y+h <= bottom)):
                        raise ValueError(f'Field lies outside its source review frame: {r["key"]} {name}')
                    used_pages.add(page)
                    if c.get('ocr_ranges') == [] and (c['char_start'], c['char_end']) != (0, len(c['raw_text'])):
                        raise ValueError(f'Image-only field offsets do not match the transcription: {r["key"]} {name}')
        if used_pages != frames.keys():
            raise ValueError(f'Unused continuation frame: {r["key"]}')
        check_candidate_heading_anchor(r)
    return digest(data), entries


def prepare(rows, identity, filename):
    origins = {}
    for pid in dict.fromkeys(row['source_id'] for row in rows):
        origin = source_config('ndl', pid)
        if origin['rights'] != 'PDM':
            raise ValueError(f'Expected a PDM source: {pid}')
        origins[pid] = origin
    items = []
    for n,row in enumerate(rows):
        pid = row['source_id']
        origin = origins[pid]
        fields = row['fields']
        record = dict(fields=fields)
        key = row['key']
        head = fields['headword'][0]['text']
        read = next(iter(fields.get('reading', [])), {}).get('text')
        pos = next(iter(fields.get('part_of_speech', [])), {}).get('text')
        spans = [c for values in fields.values() for v in values for c in v['source_segments']]
        text = '\n'.join(v['text'] for values in fields.values() for v in values)
        senses = extracted_senses(record, origin)
        for sense in senses:
            if any(c['evidence_kind'] == 'image_transcription_unreviewed' for c in sense['citations']):
                sense['ocr_status'] = 'image_transcription_unreviewed'
        extraction = dict(engine='editorial-registration', source_entry_key=key, record_sha256=digest(canonical(row)),
            run_id=identity, import_id=identity, raw_text=text,
            definition_status='extracted' if senses else 'not_extracted',
            review_status='provisional', citations=public_citations(spans, origin),
            fields=[dict(name=name,values=[dict(text=v['text'],citations=public_citations(v['source_segments'], origin))
                                          for v in values]) for name,values in fields.items()],
            editorial_receipt=dict(receipt=filename, receipt_sha256=identity, receipt_ordinal=n,
                image_sha256=row['image_sha256'], crop=row['crop_bounds'], image_note=row['note'],
                crop_rgb_sha256=row['crop_rgb_sha256']))
        if 'homograph' in row:
            extraction['editorial_receipt']['homograph'] = row['homograph']
        if 'homographs' in row:
            extraction['editorial_receipt']['homographs'] = row['homographs']
        if 'shared_heading' in row:
            extraction['editorial_receipt']['shared_heading'] = row['shared_heading']
        if row.get('continuations'):
            extraction['editorial_receipt']['continuations'] = row['continuations']
        if row.get('pending_fields'):
            extraction['editorial_receipt']['pending_fields'] = row['pending_fields']
        if 'prior_definition_receipt' in row:
            extraction['editorial_receipt']['prior_definition_receipt'] = row['prior_definition_receipt']
        for proof in IROHA_PRIOR_FIELDS.keys() & row.keys():
            extraction['editorial_receipt'][proof] = row[proof]
        detail = dict(id=str(int(digest(key.encode())[:15],16)), extraction_id=key, artifact_id=identity,
                      headword=head, reading=read, part_of_speech=pos, original_text=text,
                      publication_status='provisional', forms=record_forms(record, 'coordinate'),
                      examples=[], senses=senses, machine_extraction=extraction)
        items.append(dict(detail=detail, record=record, added_senses=bool(senses)))
    return items


def source_ranges(rows):
    for row in rows:
        ocr_hashes = {proof['page']: proof['raw_ocr_sha256'] for proof in row.get('continuations', [])}
        ocr_hashes[row['page']] = row['raw_ocr_sha256']
        for name, values in row['fields'].items():
            for value in values:
                for c in value['source_segments']:
                    x,y,w,h = c['image_region']
                    ranges = c.get('ocr_ranges', [c])
                    prefix = (row['key'], row['source_id'], c['page'], ocr_hashes[c['page']], x, y, x+w, y+h)
                    if not ranges:
                        if c.get('evidence_kind') != 'image_transcription_unreviewed':
                            raise ValueError(f'Missing original OCR range: {row["key"]}')
                        yield (*prefix, None, None, None, name)
                    for o in ranges:
                        a,b = o['char_start'],o['char_end']
                        if type(a) is not int or type(b) is not int or not 0 <= a < b:
                            raise ValueError(f'Invalid original OCR range: {row["key"]}')
                        yield (*prefix, a, b, o['raw_text'], name)


def bound_homograph(conn, row, detail, pin):
    peer = conn.execute('''
            SELECT d.detail FROM published.entry_details d JOIN published.entry_rank r USING(lexeme_id)
            WHERE d.lexeme_id=%s AND r.sources ? %s
              AND d.detail->>'reading' IS NOT DISTINCT FROM %s
              AND EXISTS (SELECT 1 FROM published.lookup_forms f WHERE f.lexeme_id=d.lexeme_id
                AND f.form_type='headword' AND f.match_key=published.word_key(%s))
            FOR SHARE OF d''',(pin['existing_id'],row['source_id'],detail['reading'],detail['headword'])).fetchone()
    if not peer or str(pin['existing_id']) == detail['id'] or digest(canonical(peer['detail'])) != pin['detail_sha256']:
        raise ValueError(f'Existing homograph changed: {row["key"]}')
    previous = peer['detail']
    citations = [c for sense in previous['senses'] for c in sense['citations']]
    for field in ('headword_index','machine_extraction','source_transcription'):
        citations.extend((previous.get(field) or {}).get('citations', []))
    bbox = pin['bbox']
    printed = pin['quote']
    if row['source_id'].startswith('1870') and previous['headword'] != printed:
        printed = printed.translate(DAINIHON_READING_SEPARATORS)
    if printed != previous['headword'] or not any(
               c.get('source_id') == row['source_id'] and str(c.get('page')) == str(pin['page'])
               and c.get('bbox') == bbox and c.get('quote') == pin['quote'] for c in citations):
        raise ValueError(f'Existing homograph heading has no cited location: {row["key"]}')
    if published_heading_overlap(row, pin['page'], bbox):
        raise ValueError(f'Homograph headings overlap: {row["key"]}')
    return pin['existing_id']


def bound_homographs(conn, rows, items):
    """Accept a same-form entry only with pinned, distinct printed headings."""
    peers = {}
    for row, item in zip(rows, items, strict=True):
        if 'homograph' in row and 'homographs' in row:
            raise ValueError(f'Conflicting homograph proofs: {row["key"]}')
        pins = [row['homograph']] if 'homograph' in row else row.get('homographs', [])
        if pins:
            ids = [bound_homograph(conn, row, item['detail'], pin) for pin in pins]
            if len(set(ids)) != len(ids):
                raise ValueError(f'Repeated homograph proof: {row["key"]}')
            peers[row['key']] = ids
    return peers


def published_heading_overlap(row, page, bbox):
    x,y,w,h = bbox
    return any(x < l+rw and l < x+w and y < t+rh and t < y+h
               for c in row['fields']['headword'][0]['source_segments']
               if int(c['page']) == int(page)
               for l,t,rw,rh in [c['image_region']])


def shared_heading_spans(conn, rows):
    """Allow a reviewed left/right office to cite a shared printed suffix."""
    owners = {}
    for row in rows:
        pin = row.get('shared_heading')
        if pin is None:
            continue
        key, source, page = row['key'], row['source_id'], row['page']
        segments = row['fields']['headword'][0]['source_segments']
        point = row.get('marker_point')
        if (source != KAGAKUSHU_SOURCE or len(segments) != 2 or not point
                or key != f'kagakushu:{source}_{page}:red:{point[0]}:{point[1]}'):
            raise ValueError(f'Invalid shared-heading marker: {key}')
        prefix, suffix = segments
        if (prefix['raw_text'] not in ('左', '右') or prefix['page'] != page or suffix['page'] != page
                or not placed_below(dict(x=point[0], y=point[1]), prefix['image_region'])
                or prefix['image_region'][1] >= suffix['image_region'][1]):
            raise ValueError(f'Invalid shared-heading prefix: {key}')
        owner_id = pin['owner_id']
        if owner_id not in owners:
            match = conn.execute('''SELECT detail FROM published.entry_details
                WHERE lexeme_id=%s FOR SHARE''', (int(owner_id),)).fetchone()
            owners[owner_id] = match['detail'] if match else None
        owner = owners[owner_id]
        if not owner or digest(canonical(owner)) != pin['detail_sha256']:
            raise ValueError(f'Shared-heading owner changed: {key}')
        ranges = suffix.get('ocr_ranges', [suffix])
        if len(ranges) != 1:
            raise ValueError(f'Shared heading must refer to one original OCR range: {key}')
        span, = ranges
        a, b, quote = (span[k] for k in ('char_start', 'char_end', 'raw_text'))
        citations = [cite for field in owner.get('machine_extraction', {}).get('fields', [])
                     if field['name'] == 'headword' for value in field['values'] for cite in value['citations']]
        if not any((cite['source_id'], cite['page'], cite['canvas_id'], cite['bbox'],
                    cite['span_start'], cite['span_end'], cite['quote'], cite['evidence_kind'])
                   == (source, page, suffix['iiif_canvas_id'], suffix['image_region'], a, b, quote, 'ndl_ocr')
                   and owner['headword'] == quote for cite in citations):
            raise ValueError(f'Shared heading does not match the published original range: {key}')
        l, t, w, h = suffix['image_region']
        yield key, source, page, l, t, l+w, t+h, a, b, quote


def stage_review_spans(conn, rows):
    # Only stage the immutable approval here. All reads of published data
    # and every conflict check still run under the publication lock.
    conn.execute('''CREATE TEMP TABLE facsimile_spans
        (key text,source_id text,page int,page_hash text,
         l double precision,t double precision,r double precision,bot double precision,
         a int,b int,quote text,field text) ON COMMIT DROP''')
    with conn.cursor().copy('COPY facsimile_spans FROM STDIN') as copy:
        for span in source_ranges(rows):
            copy.write_row(span)


def find_conflicts(conn, rows, items, replaced_id=None, *, replaced_ids=()):
    stage_review_spans(conn, rows)
    return staged_conflicts(conn, rows, items, replaced_id, replaced_ids=replaced_ids)


def staged_conflicts(conn, rows, items, replaced_id=None, *, replaced_ids=(), recheck_ids=None):
    replacements = {int(identifier) for identifier in replaced_ids}
    if replaced_id is not None:
        replacements.add(int(replaced_id))
    if replacements - {int(i['detail']['id']) for i in items}:
        raise ValueError('Replacement ID is missing from the reviewed entries')
    replacements = sorted(replacements)
    bad = conn.execute('''WITH pages AS MATERIALIZED (
      SELECT p.source_id,p.page,p.raw_text,encode(sha256(convert_to(p.raw_text,'UTF8')),'hex') hash
      FROM published.ocr_pages p JOIN (SELECT DISTINCT source_id,page FROM facsimile_spans) t
      USING(source_id,page)
    ) SELECT t.key FROM facsimile_spans t LEFT JOIN pages p USING(source_id,page)
      WHERE p.hash IS DISTINCT FROM t.page_hash OR (t.a IS NOT NULL AND
        (t.a<0 OR t.b<=t.a OR t.b>length(p.raw_text)
         OR substr(p.raw_text,t.a+1,t.b-t.a) IS DISTINCT FROM t.quote))
      LIMIT 1''').fetchone()
    if bad:
        raise ValueError(f'Original OCR citation changed: {bad["key"]}')
    # Keep the reused text in the review and public citation. Its current
    # owner is pinned separately, so only the new prefix claims the source.
    for span in shared_heading_spans(conn, rows):
        removed = conn.execute('''DELETE FROM facsimile_spans WHERE field='headword'
            AND (key,source_id,page,l,t,r,bot,a,b,quote)=(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)''', span).rowcount
        if removed != 1:
            raise ValueError(f'Expected one shared heading span: {span[0]}')
    homographs = bound_homographs(conn, rows, items)
    wanted = [(r['source_id'],i['detail']['id'],r['key'],i['detail']['headword'],i['detail']['reading'],
               ','.join(map(str, homographs.get(r['key'], []))))
              for r,i in zip(rows,items,strict=True)]
    # Independent equality joins use the primary, extraction, and form
    # indexes. An OR across identity columns repeatedly scans entry_details.
    duplicates = conn.execute('''WITH wanted AS (
      SELECT * FROM unnest(%s::text[],%s::bigint[],%s::text[],%s::text[],%s::text[],%s::text[])
        w(source_id,id,key,head,reading,homograph_ids)
    ), replaced AS (SELECT unnest(%s::bigint[]) AS id)
    SELECT w.key,d.lexeme_id::text AS existing_id,NULL::text AS other_key
    FROM wanted w JOIN published.entry_details d ON d.lexeme_id=w.id
      WHERE NOT EXISTS (SELECT 1 FROM replaced a WHERE a.id=d.lexeme_id)
    UNION SELECT w.key,extracted.lexeme_id::text,NULL::text FROM wanted w CROSS JOIN LATERAL (
      SELECT d.lexeme_id FROM published.entry_details d
      WHERE d.detail->>'extraction_id'=w.key AND d.detail->>'extraction_id' IS NOT NULL
        AND NOT EXISTS (SELECT 1 FROM replaced a WHERE a.id=d.lexeme_id)
      -- Keep this correlated so a short batch probes entry_extraction_id.
      OFFSET 0
    ) extracted
    UNION SELECT w.key,a.current_id::text,NULL::text
      FROM wanted w JOIN published.entry_redirects a ON a.previous_id=w.id
    UNION SELECT w.key,a.current_id::text,NULL::text
      FROM wanted w JOIN published.entry_redirects a ON a.current_id=w.id
      WHERE NOT EXISTS (SELECT 1 FROM replaced approved WHERE approved.id=a.current_id)
    UNION SELECT w.key,d.lexeme_id::text,NULL::text FROM wanted w JOIN published.lookup_forms f
      ON f.match_key=published.word_key(w.head) AND f.form_type='headword'
    JOIN published.entry_rank r ON r.lexeme_id=f.lexeme_id AND r.sources ? w.source_id
    JOIN published.entry_details d ON d.lexeme_id=f.lexeme_id
    WHERE (d.detail->>'reading') IS NOT DISTINCT FROM w.reading
      AND NOT EXISTS (SELECT 1 FROM replaced a WHERE a.id=d.lexeme_id)
      AND d.lexeme_id <> ALL(string_to_array(w.homograph_ids, ',')::bigint[])
    UNION SELECT a.key,NULL::text,b.key FROM wanted a JOIN wanted b ON a.key<>b.key AND a.source_id=b.source_id
      AND published.word_key(a.head)=published.word_key(b.head)
      AND a.reading IS NOT DISTINCT FROM b.reading
    ORDER BY key,existing_id,other_key''',(*map(list,zip(*wanted,strict=True)),replacements)).fetchall()
    # LLVM compilation outweighed the actual checks on review-sized batches.
    # Restore the caller's setting before any subsequent publication queries.
    settings = conn.execute(f"SELECT current_setting('jit') AS mode, {AVAILABLE} AS indexed").fetchone()
    previous_jit = settings['mode']
    conn.execute('SET LOCAL jit = off')
    try:
        overlap = citation_overlaps(conn, replacements, recheck_ids=recheck_ids, indexed=settings['indexed'])
    finally:
        if conn.info.transaction_status.name != 'INERROR':
            conn.execute("SELECT set_config('jit', %s, true)", (previous_jit,))
    if not (duplicates or overlap):
        return {}
    conflicts = {}
    for kind, matches in (('duplicate', duplicates), ('overlap', overlap)):
        conflicts[kind] = sorted({r['key'] for r in matches})
        pairs = dict.fromkeys((r['key'],r['existing_id'],r['other_key']) for r in matches)
        conflicts[f'{kind}_with'] = [
            {k: v for k, v in zip(('key','existing_id','other_key'), pair, strict=True) if v is not None}
            for pair in pairs
        ]
    if overlap:
        conflicts['overlap_evidence'] = overlap
    return conflicts


def citation_overlaps(conn, replacements, *, recheck_ids=None, indexed=False):
    # For the compact editions, read each source's entries once. Looking up
    # each page separately also fetches citations from unrelated dictionaries.
    prior = '''small_sources AS MATERIALIZED (
      SELECT source_id FROM wanted GROUP BY source_id
      HAVING source_id IN ('2538644','3438233','3438234','3438235')
          OR (source_id='3439535' AND count(*) >= 8)
    ), small_entries AS MATERIALIZED (
      SELECT w.source_id,d.lexeme_id,d.detail,
          jsonb_path_query_array(d.detail,'$.senses[*].citations[*].page')
          || jsonb_path_query_array(d.detail,'$.machine_extraction.citations[*].page')
          || jsonb_path_query_array(d.detail,'$.headword_index.citations[*].page')
          || jsonb_path_query_array(d.detail,'$.source_transcription.citations[*].page') AS pages
      FROM small_sources w
      CROSS JOIN LATERAL (
        SELECT r.lexeme_id FROM published.entry_rank r WHERE r.sources ? w.source_id
          AND r.lexeme_id <> ALL(%s::bigint[])
        OFFSET 0
      ) r
      JOIN published.entry_details d USING(lexeme_id)
    ),
    old AS MATERIALIZED (
      SELECT w.source_id,w.page,e.lexeme_id,e.detail FROM wanted w JOIN small_entries e USING(source_id)
      WHERE e.pages @> jsonb_build_array(w.page) OR e.pages @> jsonb_build_array(w.page::text)
      UNION ALL
      SELECT w.source_id,w.page,d.lexeme_id,d.detail FROM wanted w
      CROSS JOIN LATERAL (
        SELECT s.lexeme_id,s.detail FROM published.entry_details s
        CROSS JOIN LATERAL (SELECT
          jsonb_path_query_array(s.detail,'$.senses[*].citations[*].page')
          || jsonb_path_query_array(detail,'$.machine_extraction.citations[*].page')
          || jsonb_path_query_array(detail,'$.headword_index.citations[*].page')
          || jsonb_path_query_array(detail,'$.source_transcription.citations[*].page') AS pages) evidence
        WHERE s.lexeme_id <> ALL(%s::bigint[])
          AND (evidence.pages @> jsonb_build_array(w.page)
            OR evidence.pages @> jsonb_build_array(w.page::text))
        OFFSET 0
      ) d
      -- Probe just the IDs on this page instead of hashing the entire volume per page.
      JOIN LATERAL (
        SELECT 1 FROM published.entry_rank r WHERE r.lexeme_id=d.lexeme_id AND r.sources ? w.source_id
        OFFSET 0
      ) matched_source ON true
      WHERE NOT EXISTS (SELECT 1 FROM small_sources small WHERE small.source_id=w.source_id)
    )'''
    params = (replacements, replacements)
    if recheck_ids is not None:
        # Only these previous owners were absent from the first pass.
        # The actual citation predicates below are shared by both queries.
        prior = '''old AS MATERIALIZED (
          SELECT w.source_id,w.page,d.lexeme_id,d.detail
          FROM published.entry_details d JOIN published.entry_rank r USING(lexeme_id)
          JOIN wanted w ON r.sources ? w.source_id
          WHERE d.lexeme_id=ANY(%s::bigint[])
        )'''
        params = (recheck_ids,)
    elif indexed:
        # Each probe now selects one volume and page. Keep the exact checks
        # below, including string and numeric pages and image-only citations.
        prior = '''old AS MATERIALIZED (
          SELECT w.source_id,w.page,d.lexeme_id,d.detail FROM wanted w
          CROSS JOIN LATERAL (
            SELECT s.lexeme_id,s.detail FROM published.entry_details s
            WHERE published.editorial_citation_keys(s.detail) &&
                  ARRAY[w.source_id||':'||w.page::text,w.source_id||':*']
              AND s.lexeme_id <> ALL(%s::bigint[])
            OFFSET 0
          ) d
          JOIN LATERAL (
            SELECT 1 FROM published.entry_rank r
            WHERE r.lexeme_id=d.lexeme_id AND r.sources ? w.source_id OFFSET 0
          ) ranked ON true
        )'''
        params = (replacements,)
    return conn.execute('''WITH wanted AS MATERIALIZED (
      SELECT DISTINCT source_id,page FROM facsimile_spans
    ), ''' + prior + ''', citations AS (
      SELECT old.lexeme_id,old.detail->>'headword' AS headword,c
      FROM old CROSS JOIN LATERAL jsonb_array_elements(
        jsonb_path_query_array(detail,'$.senses[*].citations[*]') ||
        coalesce(detail#>'{machine_extraction,citations}','[]'::jsonb) ||
        coalesce(detail#>'{headword_index,citations}','[]'::jsonb) ||
        coalesce(detail#>'{source_transcription,citations}','[]'::jsonb)) c
      WHERE c->>'source_id'=old.source_id AND (c->>'page')::int=old.page
    ), spans AS MATERIALIZED (
      SELECT citations.*,s
    FROM citations CROSS JOIN LATERAL jsonb_array_elements(CASE
      WHEN jsonb_typeof(c->'ocr_ranges')='array' THEN c->'ocr_ranges'
      ELSE jsonb_build_array(jsonb_build_object('char_start',c->>'span_start','char_end',c->>'span_end')) END) s
    ), matches AS (
    SELECT t.key,citations.lexeme_id::text AS existing_id,NULL::text AS other_key,
      t.source_id,t.page,t.field,t.l,t.t,t.r,t.bot,t.a,t.b,
      c->'bbox' AS competing_bbox,c->>'quote' AS competing_quote,headword AS existing_headword,
      (s->>'char_start')::int AS competing_start,(s->>'char_end')::int AS competing_end,'ocr' AS basis
    FROM spans citations
    JOIN facsimile_spans t ON c->>'source_id'=t.source_id AND (c->>'page')::int=t.page
      AND t.a<(s->>'char_end')::int AND (s->>'char_start')::int<t.b
    UNION SELECT t.key,citations.lexeme_id::text,NULL::text,
      t.source_id,t.page,t.field,t.l,t.t,t.r,t.bot,t.a,t.b,
      c->'bbox',c->>'quote',headword,NULL::int,NULL::int,'image'
    FROM citations JOIN facsimile_spans t
      ON c->>'source_id'=t.source_id AND (c->>'page')::int=t.page
      AND (t.a IS NULL OR c->'ocr_ranges'='[]'::jsonb)
      AND t.l<(c->'bbox'->>0)::double precision+(c->'bbox'->>2)::double precision
      AND (c->'bbox'->>0)::double precision<t.r
      AND t.t<(c->'bbox'->>1)::double precision+(c->'bbox'->>3)::double precision
      AND (c->'bbox'->>1)::double precision<t.bot
    UNION SELECT a.key,NULL::text,b.key,
      a.source_id,a.page,a.field,a.l,a.t,a.r,a.bot,a.a,a.b,
      jsonb_build_array(b.l,b.t,b.r-b.l,b.bot-b.t),b.quote,NULL::text,b.a,b.b,
      CASE WHEN a.a<b.b AND b.a<a.b THEN 'ocr' ELSE 'image' END
    FROM facsimile_spans a JOIN facsimile_spans b
      ON a.key<>b.key AND a.source_id=b.source_id AND a.page=b.page
      AND ((a.a<b.b AND b.a<a.b) OR
        ((a.a IS NULL OR b.a IS NULL) AND a.l<b.r AND b.l<a.r AND a.t<b.bot AND b.t<a.bot))
    ), numbered AS (
      SELECT matches.*,row_number() OVER (
        PARTITION BY key,existing_id,other_key ORDER BY page,t,l,basis,field,a,b,competing_bbox
      ) AS sample_number FROM matches
    )
    SELECT key,existing_id,other_key,jsonb_strip_nulls(jsonb_build_object(
      'source_id',source_id,'page',page,'field',field,'basis',basis,
      'bbox',jsonb_build_array(l,t,r-l,bot-t),'start',a,'end',b,
      'competing_bbox',competing_bbox,'competing_quote',competing_quote,'existing_headword',existing_headword,
      'competing_start',competing_start,'competing_end',competing_end
    )) AS evidence
    FROM numbered WHERE sample_number<=3 ORDER BY key,existing_id,other_key,sample_number
    ''',params,prepare=False).fetchall()


def validate(conn, rows, items, replaced_id=None, *, replaced_ids=()):
    conflicts = find_conflicts(conn, rows, items, replaced_id, replaced_ids=replaced_ids)
    if conflicts:
        raise ValueError('Conflicting facsimile entries: ' + json.dumps(conflicts, ensure_ascii=False))


def conflicting_keys(conflicts, *, kinds=('duplicate', 'overlap')):
    held = set()
    for kind in kinds:
        held.update(conflicts.get(kind, ()))
        held.update(row['other_key'] for row in conflicts.get(f'{kind}_with', ()) if 'other_key' in row)
    return held


def separate_conflicting_fields(row, conflicts):
    """Keep an independently anchored heading while deferring conflicting fields."""
    if row['key'] in conflicting_keys(conflicts, kinds=('duplicate',)):
        return None
    fields = {claim['evidence']['field'] for claim in conflicts.get('overlap_evidence', ())
              if claim['key'] == row['key']}
    if not fields or 'headword' in fields:
        return None
    remaining = {name: values for name, values in row['fields'].items() if name not in fields}
    pending = dict(row.get('pending_fields', {}))
    pending.update(dict.fromkeys(sorted(fields), 'source_overlap'))
    reduced = dict(row, fields=remaining, pending_fields=pending)
    if 'continuations' in reduced:
        used_pages = {c['page'] for values in remaining.values() for value in values
                      for c in value['source_segments']}
        continuations = [proof for proof in reduced['continuations'] if proof['page'] in used_pages]
        if [proof['page'] for proof in continuations] != list(range(row['page'] + 1, row['page'] + 1 + len(continuations))):
            return None
        reduced['continuations'] = continuations
    try:
        check_candidate_heading_anchor(reduced)
    except ValueError:
        return None
    return reduced


def partition_review(conn, path, output, *, keep_confirmed_fields=False):
    """Retain conflict-free entries and optionally their independently confirmed fields."""
    if conn.info.host != '127.0.0.1' or conn.info.dbname not in (DATABASE, 'kokusho'):
        raise ValueError('Expected a local editorial or production database')
    if path.resolve() == output.resolve() or path.parent.resolve() != output.parent.resolve():
        raise ValueError('The eligible approval needs a new filename beside the original')
    raw = path.read_bytes()
    batch = json.loads(raw)
    identity, rows = checked_review(path, raw, batch)
    items = prepare(rows, identity, path.name)
    with conn.transaction(force_rollback=True):
        conflicts = find_conflicts(conn, rows, items)
    held = conflicting_keys(conflicts)
    eligible = [row for row in rows if row['key'] not in held]
    partial = {}
    if keep_confirmed_fields and held:
        reduced = {row['key']: candidate for row in rows
                   if row['key'] in held and (candidate := separate_conflicting_fields(row, conflicts))}
        if reduced:
            working = [reduced.get(row['key'], row) for row in rows
                       if row['key'] in reduced or row['key'] not in held]
            with conn.transaction(force_rollback=True):
                remaining = find_conflicts(conn, working, prepare(working, identity, path.name))
            still_held = conflicting_keys(remaining)
            eligible = [row for row in working if row['key'] not in still_held]
            held = {row['key'] for row in rows} - {row['key'] for row in eligible}
            partial = {key: row['pending_fields'] for key, row in reduced.items() if key not in held}
    result = dict(approval_sha256=identity, eligible=[row['key'] for row in eligible],
                  held=sorted(held), conflicts=conflicts)
    if keep_confirmed_fields:
        result['retained_with_pending_fields'] = partial
    if eligible:
        used_images = {(row['source_id'], row['page']) for row in eligible}
        used_images.update((row['source_id'], proof['page'])
                           for row in eligible for proof in row.get('continuations', ()))
        images = [image for image in batch['images'] if (image['source_id'], image['page']) in used_images]
        selected = canonical(dict(batch, entries=eligible, images=images))
        save_immutable(output, selected)
        result['eligible_approval_sha256'] = digest(selected)
    return result


def search_hit(conn, function, term, source, identifier, sense_id=None):
    # verify already checked 12 hits plus the API lookahead row.
    offset = 13
    page_size = 100
    while True:
        results = conn.execute(function,(term,page_size,offset,[source])).fetchall()
        if any(r['id'] == identifier and (sense_id is None or r['sense_id'] == sense_id) for r in results):
            return True
        if len(results) <= page_size or offset == 5000:
            return False
        offset = min(offset + len(results), 5000)


def verify(conn, rows, items):
    verify_search(conn, items)
    expected = {item['detail']['id']: (row, item['detail']) for row,item in zip(rows, items, strict=True)}
    queries = [(d['id'], row['source_id'], d['headword'], d['reading'],
                Jsonb([dict(id=s['id'], body=sense_search_term(s['definition_original'])) for s in d['senses']]))
               for row,d in expected.values()]
    previous_plan = None
    single_character_lookup = any(len(term.strip()) == 1 for _, _, heading, reading, _ in queries
                                  for term in (heading, reading) if term)
    if use_generic_plan({row['source_id'] for row in rows}, single_character_lookup=single_character_lookup):
        previous_plan = conn.execute("SELECT current_setting('plan_cache_mode') AS mode").fetchone()['mode']
        conn.execute('SET LOCAL plan_cache_mode = force_generic_plan')
    conn.execute('SET LOCAL ROLE kokusho_anon')
    try:
        checks = conn.execute('''SELECT q.id,api.get_entry(q.id,'','literal') AS detail,
          EXISTS (SELECT 1 FROM api.search_entries(q.head,'literal',12,0,ARRAY[q.source]) e WHERE e.id=q.id) head,
          (q.reading IS NULL OR q.reading=q.head OR EXISTS (
            SELECT 1 FROM api.search_entries(q.reading,'literal',12,0,ARRAY[q.source]) e WHERE e.id=q.id
          )) reading,
          ARRAY(SELECT s.id FROM jsonb_to_recordset(q.senses) s(id text,body text)
            WHERE NOT EXISTS (SELECT 1 FROM api.search_senses(s.body,false,12,0,ARRAY[q.source]) result
              WHERE result.id=q.id AND result.sense_id=s.id)) missing_senses
          FROM unnest(%s::text[],%s::text[],%s::text[],%s::text[],%s::jsonb[]) q(id,source,head,reading,senses)''',
          tuple(map(list,zip(*queries,strict=True)))).fetchall()
        for public in checks:
            row,d = expected.pop(public['id'])
            if public['detail'] != d:
                raise ValueError(f'Anonymous detail changed: {row["key"]}')
            for field,key in (('head',d['headword']),('reading',d['reading'])):
                if not public[field] and not search_hit(
                        conn,"SELECT id FROM api.search_entries(%s,'literal',%s,%s,%s)",
                        key,row['source_id'],d['id']):
                    raise ValueError(f'Anonymous heading or reading not indexed: {row["key"]}')
            for sense in d['senses']:
                if sense['id'] in public['missing_senses'] and not search_hit(
                        conn,'SELECT id,sense_id FROM api.search_senses(%s,false,%s,%s,%s)',
                        sense_search_term(sense['definition_original']),row['source_id'],d['id'],sense['id']):
                    raise ValueError(f'Anonymous original meaning not indexed: {row["key"]}')
        if expected:
            raise ValueError('Anonymous verification omitted reviewed facsimile entries')
    finally:
        if conn.info.transaction_status.name != 'INERROR':
            conn.execute('RESET ROLE')
            if previous_plan is not None:
                conn.execute("SELECT set_config('plan_cache_mode', %s, true)", (previous_plan,))


def register(conn, rows, items, identity, apply):
    if conn.info.host != '127.0.0.1' or conn.info.dbname != DATABASE:
        raise ValueError('Expected the editorial isolation database')
    release = f'facsimile-reviewed-qa:{identity}'
    ids = [item['detail']['id'] for item in items]
    sense_count = sum(len(item['detail']['senses']) for item in items)
    result = dict(sha256=identity, registered=len(items), senses=sense_count, entry_ids=ids)
    with conn.transaction(force_rollback=not apply):
        conn.execute('SELECT pg_advisory_xact_lock(724019)')
        saved = conn.execute('SELECT detail FROM published.provisional_releases WHERE source_id=%s',(release,)).fetchone()
        if saved:
            if saved['detail'] != result:
                raise ValueError('The saved facsimile release changed')
            bound_homographs(conn, rows, items)
            verify(conn, rows, items)
            return dict(result,status='verified_replay')
        validate(conn, rows, items)
        write_publication(conn,items,dict(id=identity,parameters=dict(profile=dict(dictionary='coordinate'))))
        link_candidates(conn, ((row['source_id'], item['detail']) for row, item in zip(rows, items, strict=True)))
        for pid in sorted({r['source_id'] for r in rows}):
            n = sum(r['source_id'] == pid for r in rows)
            changed = conn.execute("""UPDATE published.sources SET detail=jsonb_set(detail,'{entry_count}',
                to_jsonb((detail->>'entry_count')::int+%s)) WHERE id=%s""",(n,int(pid)))
            if changed.rowcount != 1:
                raise ValueError(f'Missing source card: {pid}')
        conn.execute("""UPDATE published.release_info SET detail=detail||jsonb_build_object(
          'entry_count',(detail->>'entry_count')::int+%s,'sense_count',(detail->>'sense_count')::int+%s)
          WHERE singleton""",(len(items),sense_count))
        verify(conn, rows, items)
        conn.execute('INSERT INTO published.provisional_releases VALUES(%s,%s,%s)',(release,identity,Jsonb(result)))
    return dict(result,status='applied' if apply else 'rolled_back')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('batch',type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--apply',metavar='PREVIEW_SHA256')
    mode.add_argument('--partition',type=Path,metavar='ELIGIBLE_APPROVAL')
    parser.add_argument('--keep-confirmed-fields', action='store_true')
    args = parser.parse_args()
    if args.keep_confirmed_fields and not args.partition:
        parser.error('--keep-confirmed-fields requires --partition')
    if args.partition:
        with connect() as conn:
            print(json.dumps(partition_review(conn, args.batch, args.partition,
                                              keep_confirmed_fields=args.keep_confirmed_fields),
                             ensure_ascii=False,indent=2))
        return
    identity, rows = load_review(args.batch)
    if args.apply and args.apply != identity:
        raise ValueError('The reviewed batch differs from its preview')
    items = prepare(rows, identity, args.batch.name)
    with connect() as conn:
        print(json.dumps(register(conn, rows, items, identity, bool(args.apply)),ensure_ascii=False,indent=2))


if __name__ == '__main__':
    main()
