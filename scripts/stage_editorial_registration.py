"""Load source-bound editorial candidates into the isolated Kojimaru database."""

import argparse
from collections import Counter, defaultdict
from contextlib import nullcontext
from copy import deepcopy
from functools import cache
from graphlib import TopologicalSorter
import json
from pathlib import Path
import re

from psycopg.types.json import Jsonb

from kokusho_etl.database import connect
from kokusho_etl.langextract.genkai_reconciliation import finalize_partitions, move_legacy, verified_legacy_forms
from kokusho_etl.langextract.publication import extracted_senses, public_citations, record_forms, write_publication
from kokusho_etl.providers import source_config
from kokusho_etl.storage import canonical, digest
from scripts.import_coordinates import verify_search
from scripts.editorial_citation_index import AVAILABLE
from scripts.prepare_editorial_registration import (
    GENKAI_CORRECTED_MERGES, GENKAI_INDEXED_TAIL_SPLITS, GENKAI_LEGACY_PARTITIONS, GENKAI_REGISTRATION_MERGES,
    SETSUYO_REGISTRATION_HOLDS,
    SETSUYO_NOTE_SUPPLEMENTS, SETSUYO_READING_SUPPLEMENTS, genkai_citation_position, genkai_partition_peer_pins, read_rows,
    setsuyo_note_parts, setsuyo_note_segments,
)


DATABASE = 'kojimaru_editorial_qa'
SOURCE_IDS = {'genkai': '992954', 'setsuyo': '3439535'}
GENKAI_REVIEWED_PEER_KEYS = {'corrected_legacy_previous_id', 'partition_legacy_previous_id'}


@cache
def source(dictionary):
    return source_config('ndl', SOURCE_IDS[dictionary])


def intervals(row):
    if row['dictionary'] == 'genkai':
        return [part for field in row['senses'] + row.get('variants', []) + row.get('printed_context', [])
                for part in field['source_segments']]
    parts = [row['headword_citation']]
    if 'abbreviation_exemplar' in row:
        parts.append(row['abbreviation_exemplar'])
    if 'reading_citation' in row:
        parts.append(row['reading_citation'])
    if 'reading_supplement' in row:
        parts.append(row['reading_supplement']['citation'])
    if 'note_supplement' in row:
        parts.extend(setsuyo_note_segments(row['note_supplement']))
    return parts


def ocr_intervals(row, *, include_heading=False):
    headings = row.get('scan_transcription_heading', []) + row.get('reference_target_heading', [])
    headings += row.get('reference_target_tail', [])
    segments = intervals(row) + (headings if include_heading else [])
    for part in segments:
        for span in part.get('ocr_ranges', [part]):
            yield part['source_id'], part['page'], span


def legacy_source_segments(row):
    proof = row.get('corrected_legacy_ocr') or row.get('legacy_ocr_partition') or row.get('indexed_tail_split')
    return (proof['source_segments'] + proof.get('previous_ocr', [])) if proof else []


def index_details(conn, expected, *, keys_only=False):
    rows = conn.execute("""SELECT CASE WHEN %s THEN NULL ELSE detail END AS detail,
        detail#>>'{headword_index,entry_id}' AS key
        FROM published.entry_details WHERE detail ? 'headword_index'
        AND (detail->'senses' = '[]'::jsonb OR detail#>>'{machine_extraction,engine}' = 'editorial-registration')
        AND coalesce(detail#>>'{machine_extraction,image_correction,indexed_tail_role}','') <> 'preceding'""", (keys_only,))
    details = {}
    for row in rows:
        if row['key'] in details:
            raise ValueError(f"Duplicate Genkai index identity: {row['key']}")
        details[row['key']] = row['detail']
    if details.keys() != expected:
        raise ValueError(f'Genkai queue differs from database: {len(details.keys() ^ expected)} IDs')
    return details


def check_source_pages(conn, ready):
    pids = list(SOURCE_IDS.values())
    valid_sources = {r['id'] for r in conn.execute("""SELECT id FROM published.ocr_sources
        WHERE id=ANY(%s) AND detail#>>'{rights,label}'='PDM'""", (pids,))}
    if valid_sources != set(pids):
        raise ValueError('Missing PDM source in the isolation database')
    target_ids = {r['indexed_reference']['index_id'] for r in ready if 'indexed_reference' in r}
    if target_ids:
        # A large ANY array can be estimated as most of entry_details. Probe
        # the partial expression index per key, retaining duplicate hits.
        found = conn.execute("""SELECT requested.key FROM unnest(%s::text[]) requested(key)
            CROSS JOIN LATERAL (
                SELECT 1 FROM published.entry_details
                WHERE detail#>>'{headword_index,entry_id}'=requested.key LIMIT 2
            ) matching""", (sorted(target_ids),)).fetchall()
        if Counter(r['key'] for r in found) != dict.fromkeys(target_ids, 1):
            raise ValueError('Genkai reference target is missing or ambiguous in the database')
    variants = [(r['key'], r['headword'], r['draft_headword']) for r in ready if 'draft_headword' in r]
    if variants:
        mismatch = conn.execute("""SELECT key FROM unnest(%s::text[],%s::text[],%s::text[]) v(key,head,draft)
            WHERE (published.word_key(head)=published.word_key(draft)) IS NOT TRUE LIMIT 1""",
            tuple(map(list, zip(*variants)))).fetchone()
        if mismatch:
            raise ValueError(f"Setsuyo source and search variant diverged: {mismatch['key']}")
    checks = []
    page_keys = set()
    for row in ready:
        headings = row.get('scan_transcription_heading', []) + row.get('reference_target_heading', [])
        headings += row.get('reference_target_tail', [])
        split = row.get('indexed_tail_split') or row.get('legacy_ocr_partition', {})
        marks = split.get('archived_page_marks', [])
        old_spans = legacy_source_segments(row) + marks + split.get('archived_peer_citations', [])
        old_spans.extend(span for group in split.get('archived_peer_citation_groups', []) for span in group)
        source_id = SOURCE_IDS[row['dictionary']]
        segments = intervals(row) + headings
        checks.append((row['key'], source_id, segments, old_spans))
        page_keys.update((source_id, s['page']) for s in segments + old_spans)
        page_keys.update((SOURCE_IDS['genkai'], s['page']) for s in old_spans)
    sources, numbers = zip(*sorted(page_keys)) if page_keys else ((), ())
    pages = {(r['source_id'], r['page']): r for r in conn.execute("""SELECT p.source_id,p.page,p.raw_text,p.source_url,p.canvas_id
        FROM unnest(%s::text[],%s::integer[]) AS wanted(source_id,page)
        JOIN published.ocr_pages p USING(source_id,page)""", (list(sources), list(numbers)))}
    for key, source_id, segments, old_spans in checks:
        for segment in segments + old_spans:
            page = pages.get((source_id, segment['page']))
            if (page is None or segment['source_id'] != page['source_id'] or page['source_url'] != segment['source_url']
                    or page['canvas_id'] != segment['iiif_canvas_id']):
                raise ValueError(f'Isolation database has a different source: {key}')
        for segment in segments:
            text = pages[source_id, segment['page']]['raw_text']
            for span in segment.get('ocr_ranges', [segment]):
                a, b = span['char_start'], span['char_end']
                if not 0 <= a < b <= len(text) or text[a:b] != span['raw_text']:
                    raise ValueError(f'Isolation database has different OCR: {key}')
        for span in old_spans:
            raw = pages[(SOURCE_IDS['genkai'], span['page'])]['raw_text']
            a, b = span['char_start'], span['char_end']
            if not 0 <= a < b <= len(raw) or raw[a:b] != span['raw_text']:
                raise ValueError(f'Isolation database has different legacy OCR: {key}')


def setsuyo_marker_conflicts(conn, candidates):
    conn.execute('''CREATE TEMP TABLE editorial_setsuyo_marks
        (key text, page int, x int, y int, intended_id bigint) ON COMMIT DROP''')
    with conn.cursor().copy('COPY editorial_setsuyo_marks FROM STDIN') as stream:
        for row, intended_id in candidates:
            if row['dictionary'] == 'setsuyo':
                x, y, w, h = row['marker_bbox']
                stream.write_row((row['key'], row['page'], x + w // 2, y + h // 2, intended_id))
    matches = conn.execute("""WITH prior AS MATERIALIZED (
        SELECT lexeme_id, coalesce(detail#>>'{machine_extraction,citations,0,page}',
                                   detail#>>'{senses,0,citations,0,page}')::int AS page,
               detail#>'{machine_extraction,red_mark}' AS mark,
               regexp_match(detail->>'extraction_id','^3439535_[0-9]+_([0-9]+)_([0-9]+)$') AS legacy
        FROM published.entry_details
        WHERE (detail#>>'{machine_extraction,citations,0,source_id}'='3439535'
           OR detail#>>'{senses,0,citations,0,source_id}'='3439535')
          AND coalesce(detail#>>'{machine_extraction,citations,0,page}',
                       detail#>>'{senses,0,citations,0,page}')::int
              IN (SELECT page FROM editorial_setsuyo_marks)
    ), located AS (
        SELECT lexeme_id, page, coalesce((mark->>0)::int+(mark->>2)::int/2, legacy[1]::int) AS x,
                                coalesce((mark->>1)::int+(mark->>3)::int/2, legacy[2]::int) AS y
        FROM prior
    ) SELECT DISTINCT s.key, p.lexeme_id::text AS other FROM editorial_setsuyo_marks s
        JOIN located p ON p.page=s.page AND p.lexeme_id<>s.intended_id
        AND (p.x IS NULL OR p.y IS NULL OR (abs(p.x-s.x)<=12 AND abs(p.y-s.y)<=12))
      UNION SELECT a.key,b.key FROM editorial_setsuyo_marks a JOIN editorial_setsuyo_marks b
        ON a.page=b.page AND a.key<>b.key AND abs(a.x-b.x)<=12 AND abs(a.y-b.y)<=12""").fetchall()
    conn.execute('DROP TABLE pg_temp.editorial_setsuyo_marks')
    return matches


def conflicts(conn, candidates):
    """Check only overlapping source intervals, preserving distinct homographs."""
    if not candidates:
        return {}
    conn.execute('''CREATE TEMP TABLE editorial_intervals
        (key text, pid text, page int, a int, b int, intended_id bigint) ON COMMIT DROP''')
    with conn.cursor().copy('COPY editorial_intervals FROM STDIN') as stream:
        for row, intended_id in candidates:
            for pid, n, span in ocr_intervals(row):
                stream.write_row((row['key'], pid, n, span['char_start'], span['char_end'], intended_id))
            split = row.get('indexed_tail_split')
            spans = split['source_segments'] if split else legacy_source_segments(row)
            peer = row.get('corrected_legacy_ocr', {}).get('audit', {}).get('indexed_peer', {})
            if peer.get('correction_audit_sha256'):
                spans = spans[:-peer['citation_count']]
            for span in spans:
                stream.write_row((row['key'], span['source_id'], span['page'], span['char_start'],
                                  span['char_end'], intended_id))
    conn.execute('ANALYZE editorial_intervals')
    held = defaultdict(set)
    for pair in conn.execute('''SELECT DISTINCT a.key, b.key AS other FROM editorial_intervals a
        JOIN editorial_intervals b ON a.pid=b.pid AND a.page=b.page AND a.key<>b.key
        AND a.a < b.b AND b.a < a.b'''):
        held[pair['key']].add(pair['other'])
    # Image transcriptions use their own character offsets. Only use their
    # explicit retained OCR ranges for overlap, never the transcription offsets.
    pids = list(SOURCE_IDS.values())
    targets = conn.execute(f'''SELECT DISTINCT pid,page,{AVAILABLE} AS indexed
        FROM editorial_intervals ORDER BY pid,page''').fetchall()
    pages = sorted({row['page'] for row in targets})
    params = (pids, pids)
    page_filter = ''
    if not targets:
        page_filter = 'AND FALSE'
    elif targets[0]['indexed']:
        probes = {f"{row['pid']}:{suffix}" for row in targets for suffix in (row['page'],'*')}
        page_filter = "AND published.editorial_citation_keys(detail) && %s::text[]"
        params += (sorted(probes),)
    elif len(pages) <= 32:
        # Match the citation-pages index for small batches. Historical rows
        # use both numbers and strings for the same page.
        page_filter = """AND (jsonb_path_query_array(detail,'$.senses[*].citations[*].page')
          || jsonb_path_query_array(detail,'$.machine_extraction.citations[*].page')
          || jsonb_path_query_array(detail,'$.headword_index.citations[*].page')
          || jsonb_path_query_array(detail,'$.source_transcription.citations[*].page')) @> ANY(%s::jsonb[])"""
        params += ([Jsonb([value]) for page in pages for value in (page, str(page))],)
    sql = f"""WITH prior AS MATERIALIZED (
        SELECT lexeme_id, detail FROM published.entry_details
        WHERE (detail#>>'{{senses,0,citations,0,source_id}}'=ANY(%s)
           OR detail#>>'{{machine_extraction,citations,0,source_id}}'=ANY(%s))
        {page_filter}
    ), citations AS (
        SELECT p.lexeme_id, c->>'source_id' AS pid, (c->>'page')::int AS page,
            (r->>'char_start')::int AS a, (r->>'char_end')::int AS b
        FROM prior p CROSS JOIN LATERAL jsonb_array_elements(
            jsonb_path_query_array(p.detail,'$.senses[*].citations[*]') ||
            coalesce(p.detail#>'{{machine_extraction,citations}}', '[]'::jsonb)) c
        CROSS JOIN LATERAL jsonb_array_elements(CASE
            WHEN jsonb_typeof(c->'ocr_ranges')='array' THEN c->'ocr_ranges'
            WHEN coalesce(c->>'evidence_kind','ndl_ocr')='ndl_ocr' THEN jsonb_build_array(
                jsonb_build_object('char_start',c->'span_start','char_end',c->'span_end'))
            ELSE '[]'::jsonb END) r
    ) SELECT DISTINCT s.key, c.lexeme_id::text AS other FROM citations c
      JOIN editorial_intervals s ON s.pid=c.pid AND s.page=c.page AND s.intended_id<>c.lexeme_id
      AND s.a < c.b AND c.a < s.b"""
    for pair in conn.execute(sql, params):
        held[pair['key']].add(pair['other'])
    if any(row['dictionary'] == 'setsuyo' for row, _ in candidates):
        for pair in setsuyo_marker_conflicts(conn, candidates):
            held[pair['key']].add(pair['other'])
    conn.execute('DROP TABLE pg_temp.editorial_intervals')
    return {key: sorted(values) for key, values in held.items()}


def stable_id(key):
    return str(int(digest(key.encode())[:15], 16))


def make_item(row, base, plan):
    genkai = row['dictionary'] == 'genkai'
    origin = source(row['dictionary'])
    if genkai:
        if base.get('senses') or 'machine_extraction' in base or base['reading'] != row['reading']:
            raise ValueError(f"Genkai base changed or already has evidence: {row['key']}")
        first, *variants = row['headword'].split(';')
        attested_variants = {f['text'] for f in base['forms'] if f['type'] == 'variant'}
        if first and (base['headword'] != first or set(variants) - attested_variants):
            raise ValueError(f"Indexed Genkai spelling changed: {row['key']}")
        fields = {'definition': row['senses']}
        if 'variants' in row:
            fields['variants'] = row['variants']
        if 'printed_context' in row:
            fields['printed_context'] = row['printed_context']
        raw_text = ''.join(s['text'] for s in row['senses'] + row.get('printed_context', []))
        detail = dict(base)
        detail['forms'] = [*base['forms'], *(f for f in record_forms({'fields': fields}, 'genkai')
                                              if f not in base['forms'])]
    else:
        heading = row['headword_citation']
        raw_text = (heading['raw_text'] if 'abbreviation_exemplar' in row or 'expanded_iteration' in row
                    else row['headword'])
        fields = {'headword': [dict(text=raw_text, source_segments=[heading])]}
        if exemplar := row.get('abbreviation_exemplar'):
            fields['printed_context'] = [dict(text=exemplar['raw_text'], source_segments=[exemplar])]
        detail = dict(id=stable_id(row['key']), extraction_id=row['key'], artifact_id=plan,
                      headword=row['headword'], reading=row.get('reading'), part_of_speech=None, examples=[],
                      original_text=raw_text, publication_status='provisional',
                      forms=[dict(text=row['headword'], type='headword')])
        if 'reading_citation' in row:
            fields['reading'] = [dict(text=row['reading'], source_segments=[row['reading_citation']])]
            detail['forms'].append(dict(text=row['reading'], type='reading'))
        if expanded := row.get('expanded_iteration'):
            fields['variants'] = [dict(text=expanded, source_segments=[heading])]
            detail['forms'].append(dict(text=expanded, type='variant'))
    evidence = dict(source_entry_key=row['key'], record_sha256=digest(canonical(row)), run_id=plan, import_id=plan,
                    engine='editorial-registration', review_status='provisional', raw_text=raw_text,
                    definition_status='extracted' if genkai else 'not_extracted',
                    citations=public_citations(intervals(row), origin),
                    fields=[dict(name=name, values=[dict(text=v['text'], citations=public_citations(
                        v['source_segments'], origin)) for v in values]) for name, values in fields.items()],
                    editorial_receipt={k: row[k] for k in ('receipt', 'receipt_sha256', 'receipt_ordinal', 'image_sha256')})
    if not genkai:
        evidence['red_mark'] = row['marker_bbox']
        evidence['editorial_receipt']['crop'] = row['crop']
    if 'image_note' in row:
        evidence['editorial_receipt']['image_note'] = row['image_note']
    if 'scan_transcription_heading' in row:
        evidence['editorial_receipt']['scan_transcription_heading'] = public_citations(
            row['scan_transcription_heading'], origin)
    if 'registration_basis' in row:
        evidence['editorial_receipt']['registration_basis'] = row['registration_basis']
    if 'indexed_reference' in row:
        evidence['editorial_receipt']['indexed_reference'] = row['indexed_reference']
    if 'reference_target_heading' in row:
        evidence['editorial_receipt']['reference_target_heading'] = public_citations(row['reference_target_heading'], origin)
    if 'reference_target_tail' in row:
        evidence['editorial_receipt']['reference_target_tail'] = public_citations(row['reference_target_tail'], origin)
    if 'rejected_ocr_alternatives' in row:
        evidence['editorial_receipt']['rejected_ocr_alternatives'] = row['rejected_ocr_alternatives']
    for key in ('reviewed_heading_statement', 'draft_headword', 'retained_ocr_candidates', 'verified_glyph',
                'source_receipt_chain', 'detached_definition', 'printed_reference_unresolved', 'frame_review',
                'relocated_definition', 'adjudication', 'quote_amendment'):
        if key in row:
            evidence['editorial_receipt'][key] = row[key]
    detail.update(machine_extraction=evidence, senses=extracted_senses({'fields': fields}, origin))
    for sense in detail['senses']:
        if any(c['evidence_kind'] == 'image_transcription_unreviewed' for c in sense['citations']):
            sense['ocr_status'] = 'image_transcription_unreviewed'
    indexed_fields = fields
    if exemplar := row.get('abbreviation_exemplar'):
        indexed_fields = dict(fields, headword=[dict(
            text=row['headword'], source_segments=[row['headword_citation'], exemplar])])
    if 'expanded_iteration' in row:
        indexed_fields = dict(fields, headword=[dict(text=row['headword'], source_segments=[heading])])
    return dict(detail=detail, record=dict(fields=indexed_fields), added_senses=genkai)


def genkai_quote_update(row, detail, plan):
    """Correct one printed fragment without changing its original OCR or geometry."""
    key = row['key']
    pin = row['quote_amendment']
    target = {k: v for k, v in row.items() if k != 'quote_amendment'}
    previous = deepcopy(target)
    name, number, part = (pin[k] for k in ('field', 'value', 'part'))
    if (name not in ('senses', 'printed_context') or not pin['note'].strip()
            or detail['extraction_id'] != key or 'scan_transcription_heading' not in row
            or {'indexed_tail_split', 'legacy_ocr_partition', 'corrected_legacy_ocr'} & row.keys()
            or not 0 <= number < len(row.get(name, ()))
            or not 0 <= part < len(row[name][number]['source_segments'])):
        raise ValueError(f'Invalid Genkai transcription correction: {key}')
    value = previous[name][number]
    segment = value['source_segments'][part]
    if (segment['raw_text'] != pin['corrected_quote'] or pin['previous_quote'] == pin['corrected_quote']
            or not pin['previous_quote'].strip() or not pin['corrected_quote'].strip()
            or digest(canonical(previous)) != pin['corrected_row_sha256']):
        raise ValueError(f'Genkai transcription correction differs from its source proof: {key}')
    segment.update(raw_text=pin['previous_quote'], char_end=len(pin['previous_quote']))
    value['text'] = ''.join(fragment['raw_text'] for fragment in value['source_segments'])
    if digest(canonical(previous)) != pin['previous_row_sha256']:
        raise ValueError(f'Genkai transcription correction changes a second field or its citation: {key}')
    evidence = detail['machine_extraction']
    base = {k: v for k, v in detail.items() if k != 'machine_extraction'}
    base['senses'] = []
    if evidence['record_sha256'] == digest(canonical(row)):
        item = make_item(row, base, evidence['run_id'])
        if item['detail'] != detail:
            raise ValueError(f'Corrected Genkai transcription has changed: {key}')
        return None
    if (digest(canonical(detail)) != pin['previous_detail_sha256']
            or make_item(previous, base, evidence['run_id'])['detail'] != detail):
        raise ValueError(f'Genkai transcription correction has a different prior detail: {key}')
    item = make_item(row, base, plan)
    if item['detail']['forms'] != detail['forms'] or len(item['detail']['senses']) != len(detail['senses']):
        raise ValueError(f'Genkai transcription correction changes search forms or sense boundaries: {key}')
    item['previous_detail'] = detail
    return item


def genkai_quote_search(conn, identifier, pin, write):
    """Preserve the indexed text around a corrected scan fragment."""
    previous, corrected = (pin[k] for k in ('previous_quote', 'corrected_quote'))
    if write:
        conn.execute("""UPDATE published.entry_documents
            SET search_text=replace(search_text,%s,%s) WHERE lexeme_id=%s
            AND position(%s in search_text)>0""", (previous, corrected, int(identifier), previous))
    found = conn.execute("""SELECT position(%s in search_text)=0 AND position(%s in search_text)>0 AS corrected
        FROM published.entry_documents WHERE lexeme_id=%s""", (previous, corrected, int(identifier))).fetchone()
    if not found or not found['corrected']:
        raise ValueError(f'Genkai transcription correction is missing from search: {identifier}')


def genkai_image_note_update(row, detail):
    """Correct the editorial note while preserving the lexical detail and source citations."""
    key = row['key']
    proof = row['image_note_amendment']
    previous_note, corrected_note = (proof[k] for k in ('previous_note', 'corrected_note'))
    if (row['dictionary'] != 'genkai' or detail.get('extraction_id') != key
            or 'scan_transcription_heading' not in row or 'quote_amendment' in row
            or previous_note == corrected_note or not previous_note.strip() or not corrected_note.strip()
            or row['image_note'] != corrected_note):
        raise ValueError(f'Invalid Genkai editorial note correction: {key}')
    evidence = detail['machine_extraction']
    receipt = evidence['editorial_receipt']
    row_sha = digest(canonical(row))
    if evidence['record_sha256'] == row_sha:
        if receipt.get('image_note_amendment') != proof or receipt.get('image_note') != corrected_note:
            raise ValueError(f'Genkai editorial note correction has changed: {key}')
        return None
    before = {k: v for k, v in row.items() if k != 'image_note_amendment'}
    before['image_note'] = previous_note
    if (receipt.get('image_note') != previous_note or 'image_note_amendment' in receipt
            or evidence['record_sha256'] != digest(canonical(before))
            or digest(canonical(detail)) != proof['previous_detail_sha256']):
        raise ValueError(f'Genkai editorial note correction has a different prior detail: {key}')
    revised_receipt = dict(receipt, image_note=corrected_note, image_note_amendment=proof)
    return dict(detail, machine_extraction=dict(evidence, record_sha256=row_sha,
                                                 editorial_receipt=revised_receipt))


def genkai_citation_frame_update(row, detail):
    """Change only the reviewed bounds on active citations and leave archived OCR intact."""
    key = row['key']
    proof = row['citation_frame_amendment']
    target = {name: value for name, value in row.items() if name != 'citation_frame_amendment'}
    previous = deepcopy(target)
    evidence = detail['machine_extraction']
    receipt = evidence['editorial_receipt']
    row_sha = digest(canonical(row))
    if (row['dictionary'] != 'genkai' or detail.get('extraction_id') != key
            or 'scan_transcription_heading' not in row or not proof['corrections']
            or not proof['note'].strip() or proof['image_sha256'] != row['image_sha256']
            or {'quote_amendment', 'image_note_amendment', 'indexed_tail_split'} & row.keys()):
        raise ValueError(f'Invalid Genkai citation frame amendment: {key}')

    def bbox(bounds):
        left, top, right, bottom = bounds
        if (any(type(n) is not int for n in bounds)
                or not (0 <= left < right and 0 <= top < bottom)):
            raise ValueError(f'Invalid Genkai citation frame bounds: {key}')
        return [left, top, right-left, bottom-top]

    for change in proof['corrections']:
        field, value, part = genkai_citation_position(change, key)
        groups = ([dict(source_segments=previous['scan_transcription_heading'])]
                  if field == 'printed_heading' else previous.get(field, []))
        if value >= len(groups) or part >= len(groups[value]['source_segments']):
            raise ValueError(f'Invalid Genkai citation frame position: {key}')
        segment = groups[value]['source_segments'][part]
        old, revised = bbox(change['old_xyxy']), bbox(change['new_xyxy'])
        if (segment['image_region'] != revised or old == revised
                or segment['page'] != change['page'] or segment['raw_text'] != change['quote']
                or change['box'] not in {r['box'] for r in segment['ocr_ranges']}):
            raise ValueError(f'Genkai citation frame differs from its source proof: {key}')
        segment['image_region'] = old

    current = evidence['record_sha256'] == row_sha
    if current:
        if receipt.get('citation_frame_amendment') != proof:
            raise ValueError(f'Genkai citation frame amendment has changed: {key}')
    elif (evidence['record_sha256'] != digest(canonical(previous))
            or digest(canonical(detail)) != proof['previous_detail_sha256']):
        raise ValueError(f'Genkai citation frame amendment has a different prior detail: {key}')

    before = target if current else previous
    after = deepcopy(detail)
    extracted = after['machine_extraction']
    origin = source('genkai')

    def cite(container, field, prior, revised):
        if container[field] != public_citations(prior, origin):
            raise ValueError(f'Genkai citation frame amendment lost an active citation: {key}')
        container[field] = public_citations(revised, origin)

    cite(extracted, 'citations', intervals(before), intervals(target))
    cite(extracted['editorial_receipt'], 'scan_transcription_heading',
         before['scan_transcription_heading'], target['scan_transcription_heading'])
    fields = {f['name']: f['values'] for f in extracted['fields']}
    for name, row_field in (('definition', 'senses'), ('printed_context', 'printed_context'),
                            ('variants', 'variants')):
        for active, prior, revised in zip(fields.get(name, []), before.get(row_field, []),
                                          target.get(row_field, []), strict=True):
            cite(active, 'citations', prior['source_segments'], revised['source_segments'])
    for sense, prior, revised in zip(after['senses'], before['senses'], target['senses'], strict=True):
        cite(sense, 'citations', prior['source_segments'], revised['source_segments'])
    if current:
        return None
    extracted['record_sha256'] = row_sha
    extracted['editorial_receipt']['citation_frame_amendment'] = proof
    return after


def setsuyo_reading_update(row, detail, pin):
    """Add a source-bound reading only to the exact earlier headword registration."""
    key, proof = row['key'], row['reading_supplement']
    source_row = {k: v for k, v in row.items() if k != 'reading_supplement'}
    if (proof['audit'] != pin or row['dictionary'] != 'setsuyo' or detail['id'] != stable_id(key)
            or detail['extraction_id'] != key or detail['headword'] != row['headword']
            or digest(canonical(source_row)) != pin['registration_sha256']
            or detail['machine_extraction']['record_sha256'] != pin['registration_sha256']):
        raise ValueError(f'Setsuyo reading does not belong to this registration: {key}')
    segment = proof['citation']
    text = pin['reading']['quote']
    if not setsuyo_literal_segment(segment, text, pin['reading']['xyxy'], pin['page']):
        raise ValueError(f'Setsuyo reading no longer matches its image proof: {key}')
    evidence = detail['machine_extraction']
    receipt = evidence['editorial_receipt']
    citations = public_citations([segment], source('setsuyo'))
    value = dict(text=text, citations=citations)
    field = dict(name='reading', values=[value])
    lookup = dict(text=text, type='reading')
    if receipt.get('reading_supplement') == pin:
        heading_citations = evidence['citations'][:-1]
        base_receipt = {name: data for name, data in receipt.items() if name != 'reading_supplement'}
        original = dict(detail, reading=None, forms=detail['forms'][:-1],
                        machine_extraction=dict(evidence, fields=evidence['fields'][:-1], citations=heading_citations,
                                                editorial_receipt=base_receipt))
        if (detail['reading'] == text and detail['forms'][-1:] == [lookup] and evidence['fields'][-1:] == [field]
                and evidence['citations'][-1:] == [dict(citations[0], id=str(len(heading_citations) + 1))]
                and digest(canonical(original)) == pin['previous_detail_sha256']):
            return None
        raise ValueError(f'Setsuyo registered reading has changed: {key}')
    if (detail['reading'] is not None or 'reading_supplement' in receipt
            or digest(canonical(detail)) != pin['previous_detail_sha256']):
        raise ValueError(f'Setsuyo prior detail changed before adding its reading: {key}')
    appended = dict(citations[0], id=str(len(evidence['citations']) + 1))
    updated = dict(detail, reading=text, forms=[*detail['forms'], lookup],
                   machine_extraction=dict(evidence, fields=[*evidence['fields'], field],
                                           citations=[*evidence['citations'], appended],
                                           editorial_receipt=dict(receipt, reading_supplement=pin)))
    return dict(detail=updated, record=dict(fields={'reading': [dict(text=text, source_segments=[segment])]}),
                added_senses=False, added_reading=True)


def setsuyo_literal_segment(segment, text, rect, page):
    x, y, right, bottom = rect
    return (segment['raw_text'] == text and segment['image_region'] == [x, y, right - x, bottom - y]
            and segment['evidence_kind'] == 'image_transcription_unreviewed' and not segment['ocr_ranges']
            and segment['page'] == page and segment['source_id'] == SOURCE_IDS['setsuyo']
            and segment['char_start'] == 0 and segment['char_end'] == len(text))


def setsuyo_note_update(row, detail, pin):
    """Check the exact preceding detail, then attach the printed definition or note."""
    key, proof = row['key'], row['note_supplement']
    previous_row = {k: v for k, v in row.items() if k != 'note_supplement'}
    text, kind = pin['text'], pin['kind']
    parts, segments = setsuyo_note_parts(pin), setsuyo_note_segments(proof)
    if (proof['audit'] != pin or row['dictionary'] != 'setsuyo' or detail['id'] != stable_id(key)
            or detail['extraction_id'] != key or detail['headword'] != row['headword']
            or digest(canonical(previous_row)) != pin['registration_sha256']
            or kind not in ('annotations', 'definition') or not segments
            or len(parts) != len(segments) or ''.join(part['text'] for part in parts) != text
            or not all(setsuyo_literal_segment(segment, part['text'], part['xyxy'], pin['page'])
                       for segment, part in zip(segments, parts))):
        raise ValueError(f'Setsuyo note does not belong to this registration: {key}')
    evidence = detail['machine_extraction']
    receipt = evidence['editorial_receipt']
    original = detail
    if receipt.get('note_supplement') == pin:
        original = dict(detail, senses=[], machine_extraction=dict(
            evidence, definition_status='not_extracted', fields=evidence['fields'][:-1],
            citations=evidence['citations'][:-len(segments)],
            editorial_receipt={k: v for k, v in receipt.items() if k != 'note_supplement'}))
    if (digest(canonical(original)) != pin['previous_detail_sha256'] or original['senses']
            or original['machine_extraction']['definition_status'] != 'not_extracted'):
        raise ValueError(f'Setsuyo prior detail changed before adding its note: {key}')
    previous = original['machine_extraction']
    citations = public_citations(segments, source('setsuyo'))
    field = dict(name=kind, values=[dict(text=text, citations=citations)])
    fields = {kind: [dict(text=text, source_segments=segments)]}
    senses = extracted_senses({'fields': fields}, source('setsuyo'))
    for sense in senses:
        sense['ocr_status'] = 'image_transcription_unreviewed'
    combined_cites = [*previous['citations'], *(dict(citation, id=str(i))
                      for i, citation in enumerate(citations, start=len(previous['citations']) + 1))]
    updated = dict(original, senses=senses, machine_extraction=dict(
        previous, fields=[*previous['fields'], field], citations=combined_cites,
        definition_status='extracted' if senses else 'not_extracted',
        editorial_receipt=dict(previous['editorial_receipt'], note_supplement=pin)))
    if original is not detail:
        if updated != detail:
            raise ValueError(f'Setsuyo registered note has changed: {key}')
        return original, None
    return original, dict(detail=updated, record=dict(fields=fields), added_senses=bool(senses), added_note=True)


def contains_legacy_source(span, legacy):
    start, end = span['char_start'], span['char_end']
    return any(c['source_id'] == span['source_id'] and c['page'] == span['page']
               and c['span_start'] <= start < end <= c['span_end']
               and c['quote'][start-c['span_start']:end-c['span_start']] == span['raw_text'] for c in legacy)


def comparable_genkai_legacy_text(text, allow_ocr_line_breaks):
    return text.replace('\r', '').replace('\n', '') if allow_ocr_line_breaks else text


def merge_genkai_legacy(conn, item, row, pin):
    """Carry over the older source, keeping the indexed identity and exact definition spans."""
    key, detail = row['key'], item['detail']
    pid = SOURCE_IDS['genkai']
    old_id, new_id = int(pin['previous_id']), int(detail['id'])
    previous = conn.execute('SELECT detail FROM published.entry_details WHERE lexeme_id=%s', (old_id,)).fetchone()
    if not previous:
        raise ValueError(f'Genkai legacy entry is missing: {key}')
    old = previous['detail']
    allow_breaks = pin.get('allow_ocr_line_breaks', False)
    old_original = comparable_genkai_legacy_text(old['original_text'], allow_breaks)
    old_senses = [comparable_genkai_legacy_text(s['definition_original'], allow_breaks) for s in old['senses']]
    if (digest(canonical(old)) != pin['previous_sha256'] or old_id == new_id
            or old.get('headword_index') or old.get('machine_extraction') or old['examples']
            or (old['headword'], old['reading']) != (detail['headword'], detail['reading'])
            or pin['receipt_sha256'] != row['receipt_sha256'] or pin['page'] != row['page']
            or detail['part_of_speech'] != pin['printed_part_of_speech']
            or any(s['definition_modern'] for s in old['senses'])
            or old_senses != [s['text'] for s in row['senses']]):
        raise ValueError(f'Genkai legacy entry is no longer an exact merge: {key}')
    if old['part_of_speech'] != detail['part_of_speech']:
        prefix, found, _tail = old_original.partition(row['senses'][0]['text'])
        typography = str.maketrans('.．·、', '・・・・' if allow_breaks else '・・·、')
        printed = [t.translate(typography) for t in re.findall(r'[（(]([^()（）]+)[）)]', prefix)]
        if (not found or not old['part_of_speech'] or detail['part_of_speech'] not in printed
                or not detail['part_of_speech'].startswith(old['part_of_speech'])):
            raise ValueError(f'Genkai printed part of speech is not present in the legacy source: {key}')
    source_page = conn.execute('''SELECT raw_text,source_url,canvas_id FROM published.ocr_pages
        WHERE source_id=%s AND page=%s''', (pid, pin['page'])).fetchone()
    legacy = old['senses'][0]['citations']
    if (not legacy or any(s['citations'] != legacy for s in old['senses'])
            or comparable_genkai_legacy_text(''.join(c['quote'] for c in legacy), allow_breaks) != old_original
            or not all(contains_legacy_source(s, legacy) for s in intervals(row))):
        raise ValueError(f'Genkai original citation does not cover the new sense: {key}')
    for c in legacy:
        a, b = c['span_start'], c['span_end']
        if (c['source_id'] != pid or c['page'] != pin['page'] or c['source_url'] != source_page['source_url']
                or c.get('canvas_id') not in (None, source_page['canvas_id'])
                or not 0 <= a < b <= len(source_page['raw_text']) or source_page['raw_text'][a:b] != c['quote']):
            raise ValueError(f'Genkai legacy citation differs from the pinned OCR: {key}')
    forms = conn.execute('''SELECT surface,form_type,conjugation FROM published.lookup_forms WHERE lexeme_id=%s
        EXCEPT SELECT surface,form_type,conjugation FROM published.lookup_forms WHERE lexeme_id=%s''',
                         (old_id, new_id)).fetchone()
    if forms:
        raise ValueError(f'Genkai legacy merge would lose a searchable form: {key}')
    evidence = detail['machine_extraction']
    evidence['fields'].append(dict(name='citations', values=[dict(text=old['original_text'], citations=legacy)]))
    evidence['raw_text'] = old['original_text']
    evidence['editorial_receipt']['legacy_ocr_merge'] = pin
    item['redirect'] = dict(pin, method='exact_indexed_entry_and_source')


def legacy_citations_match(spans, citations):
    """Require all of the old boxes, in the order of the original citation."""
    return len(spans) == len(citations) and all(
        c.get('evidence_kind', 'ndl_ocr') == 'ndl_ocr'
        and c['source_id'] == s['source_id'] and c['page'] == s['page']
        and c['source_url'] == s['source_url'] and c.get('canvas_id') in (None, s['iiif_canvas_id'])
        and c['span_start'] == s['char_start'] and c['span_end'] == s['char_end'] and c['quote'] == s['raw_text']
        and c['bbox'] == s['image_region'] for s, c in zip(spans, citations))


def genkai_peer_ruby_matches(detail, original, ruby):
    """Bind a ruby column to an already cited printed word on the same scan."""
    fields = {field['name']: field['values'] for field in detail['machine_extraction']['fields']}
    if (ruby['field'] not in ('definition', 'printed_context', 'variants')
            or not re.fullmatch(r'[ァ-ヶー]+', ruby['printed'])):
        return False
    values = fields.get(ruby['field'], [])
    position, part = ruby['value'], ruby['citation']
    if not (type(position) is int and 0 <= position < len(values)):
        return False
    citations = values[position]['citations']
    if not (type(part) is int and 0 <= part < len(citations)):
        return False
    anchor = citations[part]
    x, y, width, height = original['bbox']
    left, top, anchor_width, anchor_height = anchor['bbox']
    return (ruby['anchor'] in anchor['quote'] and anchor['source_id'] == original['source_id']
            and anchor['page'] == original['page'] and anchor['source_url'] == original['source_url']
            and left + anchor_width / 2 <= x <= left + anchor_width + width / 2
            and 0 < width < anchor_width and top <= y < y + height <= top + anchor_height)


def genkai_peer_citations(legacy, peer):
    count = peer['citation_count']
    positions = peer.get('citation_positions', list(range(len(legacy) - count, len(legacy))))
    if (not 0 < count < len(legacy) or len(positions) != count
            or ('citation_positions' in peer and not GENKAI_REVIEWED_PEER_KEYS & peer.keys())
            or GENKAI_REVIEWED_PEER_KEYS <= peer.keys()
            or any(type(position) is not int or not 0 <= position < len(legacy) for position in positions)
            or positions != sorted(set(positions))):
        raise ValueError(f'Invalid Genkai neighbouring citation positions: {peer["index_id"]}')
    selected = [legacy[position] for position in positions]
    if digest(canonical(selected)) != peer['citations_sha256']:
        raise ValueError(f'Indexed Genkai neighbour has changed: {peer["index_id"]}')
    return selected, [citation for position, citation in enumerate(legacy) if position not in positions]


def genkai_peer_has_corrected_source(detail, peer, citations):
    """Require the previous archive and complete OCR coverage by the reviewed neighbour."""
    extraction = detail.get('machine_extraction', {})
    if previous := peer.get('partition_legacy_previous_id'):
        proof = extraction.get('image_correction', {})
        if proof.get('previous_id') != previous or peer['index_id'] not in proof.get('parts', []):
            return False
    else:
        proof = extraction.get('editorial_receipt', {}).get('corrected_legacy_ocr', {})
        if proof.get('previous_id') != peer['corrected_legacy_previous_id']:
            return False
    heading = extraction.get('editorial_receipt', {}).get('scan_transcription_heading', [])
    source_fields = [*detail['senses'], {'citations': heading}]
    source_fields.extend(value for field in extraction.get('fields', [])
                         if field['name'] in ('printed_context', 'variants') for value in field['values'])
    source_spans = defaultdict(set)
    for field in source_fields:
        for ref in field['citations']:
            origin = ref['page'], ref['source_id'], ref['source_url']
            source_spans[origin].update((span['char_start'], span['char_end'], span['raw_text'])
                                        for span in ref.get('ocr_ranges', []))
    for citation in citations:
        origin = citation['page'], citation['source_id'], citation['source_url']
        first, last, quote = citation['span_start'], citation['span_end'], citation['quote']
        spans = source_spans[origin]
        if (first, last, quote) in spans:
            continue
        if last - first != len(quote):
            return False
        # An old OCR line can include a heading, a label, and part of a sense.
        # Reassemble only contiguous pieces whose literal OCR text matches it.
        cursor = first
        for start, end, text in sorted(spans):
            if first <= start <= cursor < end <= last and text == quote[start - first:end - first]:
                cursor = end
        if cursor != last:
            return False
    return True


def genkai_indexed_peer(conn, pin, legacy, staged_peer=None):
    """Verify that the archived citations are covered by a different indexed entry."""
    peer = pin['indexed_peer']
    selected, kept = genkai_peer_citations(legacy, peer)
    record = (dict(detail=staged_peer) if staged_peer is not None else conn.execute(
        'SELECT detail FROM published.entry_details WHERE lexeme_id=%s', (int(peer['id']),)).fetchone())
    detail = record['detail'] if record else {}
    if detail.get('id') != peer['id'] or detail.get('headword_index', {}).get('entry_id') != peer['index_id']:
        raise ValueError(f'Indexed Genkai neighbour has changed: {peer["index_id"]}')
    if GENKAI_REVIEWED_PEER_KEYS & peer.keys():
        if not genkai_peer_has_corrected_source(detail, peer, selected):
            raise ValueError(f'Genkai corrected neighbour does not cover the old citation: {peer["index_id"]}')
        return detail, kept
    if audit := peer.get('correction_audit_sha256'):
        extraction = detail.get('machine_extraction', {})
        copied = [v['citations'] for f in extraction.get('fields', []) if f['name'] == 'citations'
                  for v in f['values']]
        if (extraction.get('image_correction', {}).get('audit_sha256') != audit or selected not in copied):
            raise ValueError(f'Genkai neighbour is missing the reassigned OCR: {peer["index_id"]}')
        return detail, kept
    if digest(canonical(detail)) != peer['detail_sha256']:
        raise ValueError(f'Indexed Genkai neighbour has changed: {peer["index_id"]}')
    if rubies := peer.get('ruby'):
        if len(rubies) != len(selected) or not all(
                genkai_peer_ruby_matches(detail, c, ruby) for c, ruby in zip(selected, rubies)):
            raise ValueError(f'Indexed Genkai neighbour does not cover the old ruby: {peer["index_id"]}')
        return detail, kept
    sources = [c for s in detail['senses'] for c in s['citations'] if c.get('bbox')]
    for c in selected:
        x, y, w, h = c['bbox']
        if not any(
                ref['source_id'] == c['source_id'] and ref['page'] == c['page']
                and l <= x + w / 2 <= l + width and t <= y < y + h <= t + height
                for ref in sources for l, t, width, height in [ref['bbox']]):
            raise ValueError(f'Indexed Genkai neighbour does not cover the old citation: {peer["index_id"]}')
    return detail, kept


def genkai_definition_only_archive(row, old, detail, spans, *, clipped=False, prefix=False,
                                   corrected_prefix=None):
    """Match an old OCR definition against the independently verified definition."""
    if len(old['senses']) != 1 or len(row['senses']) != 1:
        return False
    definition, = row['senses']
    old_text = old['senses'][0]['definition_original']
    if prefix:
        if corrected_prefix is not None:
            return False
        return genkai_definition_prefix_matches(row, old, detail['reading'], definition, old_text, spans)
    if old['headword'] != detail['reading'] or old['reading'] != detail['reading']:
        return False
    if corrected_prefix is not None:
        first = definition['source_segments'][0]
        return (clipped and isinstance(corrected_prefix, str) and len(spans) == 1
                and len(corrected_prefix) == len(old_text)
                and sum(source != printed for source, printed in zip(old_text, corrected_prefix)) == 1
                and spans[0]['raw_text'] == old_text
                and first['raw_text'].startswith(corrected_prefix)
                and (first['source_id'], first['page']) == (spans[0]['source_id'], spans[0]['page'])
                and any(r['char_start'] == spans[0]['char_start']
                        and spans[0]['char_end'] == r['char_start'] + len(old_text)
                        and r['char_end'] > spans[0]['char_end'] and r['raw_text'].startswith(old_text)
                        for r in first['ocr_ranges']))
    if clipped:
        # A legacy sense may cite only the tail of the same printed definition.
        # Require both the literal tail and its exact OCR offsets on the last box.
        last = definition['source_segments'][-1]
        return (len(spans) == 1 and spans[0]['raw_text'] == old_text
                and definition['text'].endswith(old_text) and last['raw_text'].endswith(old_text)
                and any((last['source_id'], last['page'], r['char_end']) ==
                        (spans[0]['source_id'], spans[0]['page'], spans[0]['char_end'])
                        and r['char_end'] - len(old_text) == spans[0]['char_start']
                        and r['char_start'] < spans[0]['char_start'] and r['raw_text'].endswith(old_text)
                        for r in last['ocr_ranges']))
    if old_text != definition['text']:
        return False
    original = [(s['source_id'], s['page'], s['char_start'], s['char_end'], s['raw_text']) for s in spans]
    bound = [(s['source_id'], s['page'], r['char_start'], r['char_end'], r['raw_text'])
             for s in definition['source_segments'] for r in s['ocr_ranges']]
    return bool(bound) and original == bound


def genkai_definition_prefix_matches(row, old, reading, definition, old_text, spans):
    headings = row.get('scan_transcription_heading', [])
    segments = definition['source_segments']
    if (not headings or not spans or len(spans) > len(segments)
            or old['reading'] != old['headword'] or old['reading'] not in (reading, headings[0]['raw_text'])
            or old_text != ''.join(span['raw_text'] for span in spans)):
        return False
    for position, (span, segment) in enumerate(zip(spans, segments), 1):
        final = position == len(spans)
        literal = span['raw_text']
        if ((span['source_id'], span['page']) != (segment['source_id'], segment['page'])
                or span['char_end'] - span['char_start'] != len(literal)):
            return False
        if not any(r['char_start'] == span['char_start'] and
                   (r['char_end'] > span['char_end'] and r['raw_text'].startswith(literal)
                    if final else r['char_end'] == span['char_end'] and r['raw_text'] == literal)
                   for r in segment['ocr_ranges']):
            return False
        if final:
            return segment['raw_text'].startswith(literal)
        if segment['raw_text'] != literal:
            return False
    return False


GENKAI_SENSE_NUMBER = re.compile(r'^[（(][一二三四五六七八九十]+[）)]')
GENKAI_REPEATED_HEADWORD_MARKS = str.maketrans('―ー', '--')


def genkai_sense_source_matches(definition, trailing, citations, old_text, *, period_at=None,
                                prefix_parts=None, suffix_parts=None, corrected_glyph_at=None,
                                restored_glyph_at=None):
    """Match an old sense to the attested fragments of its printed definition."""
    definition_parts = definition['source_segments']
    if prefix_parts is not None or suffix_parts is not None:
        count = prefix_parts if prefix_parts is not None else suffix_parts
        if (type(count) is not int or not 0 < count < len(definition_parts) or trailing
                or (prefix_parts is not None and suffix_parts is not None)):
            return False
        definition_parts = definition_parts[:count] if prefix_parts is not None else definition_parts[-count:]
        text = ''.join(part['raw_text'] for part in definition_parts)
    else:
        text = definition['text']
    printed_definition = GENKAI_SENSE_NUMBER.sub('', text)
    reprint = printed_definition + trailing.get('text', '')
    missing_at = period_at if period_at is not None else restored_glyph_at
    if missing_at is not None:
        if (type(missing_at) is not int or not 0 < missing_at < len(printed_definition) - 1
                or (period_at is not None and (restored_glyph_at is not None or reprint[missing_at] != '。'))
                or corrected_glyph_at is not None):
            return False
        reprint = reprint[:missing_at] + reprint[missing_at + 1:]
    if corrected_glyph_at is not None:
        i = corrected_glyph_at
        if (type(i) is not int or not 0 <= i < min(len(printed_definition), len(reprint), len(old_text))
                or reprint[i] == old_text[i]):
            return False
        reprint = reprint[:i] + old_text[i] + reprint[i + 1:]
    if (reprint.translate(GENKAI_REPEATED_HEADWORD_MARKS).removesuffix('。')
            != old_text.translate(GENKAI_REPEATED_HEADWORD_MARKS).removesuffix('。')):
        return False
    parts = definition_parts + trailing.get('source_segments', [])
    ocr = []
    for position, part in enumerate(parts):
        numbered = position == 0 and GENKAI_SENSE_NUMBER.match(part['raw_text'])
        if numbered and numbered.end() == len(part['raw_text']):
            continue
        matching = []
        for span in part['ocr_ranges']:
            label = GENKAI_SENSE_NUMBER.match(span['raw_text']) if numbered else None
            offset = label.end() if label else 0
            clipped = dict(span, source_id=part['source_id'], page=part['page'],
                           char_start=span['char_start'] + offset, raw_text=span['raw_text'][offset:])
            if contains_legacy_source(clipped, citations):
                matching.append(clipped['raw_text'])
        if len(matching) != 1:
            return False
        ocr.extend(matching)
    return ''.join(ocr) == old_text


def genkai_sense_transfers(row, old, detail):
    """Resolve old sense citations to distinct, ordered positions on the verified entry."""
    proof = row['corrected_legacy_ocr']
    transfers, groups = proof['audit']['sense_transfers'], proof['sense_sources']
    positions = [p['position'] for p in transfers]
    trailing_fields = {'context_position': row.get('printed_context', []),
                       'variant_position': row.get('variants', [])}
    trailing = [[(name, p[name]) for name in trailing_fields if name in p] for p in transfers]
    following = [ref for refs in trailing for ref in refs]
    if (not old['headword'] == old['reading'] == detail['reading']
            or not len(transfers) == len(groups) == len(old['senses']) >= 1
            or any(len(refs) > 1 for refs in trailing)
            or any(type(i) is not int or not 1 <= i <= len(row['senses']) for i in positions)
            or positions != sorted(set(positions))
            or any(type(i) is not int or not 1 <= i <= len(trailing_fields[name]) for name, i in following)
            or len(following) != len(set(following))
            or [s for group in groups for s in group] != proof['source_segments']):
        raise ValueError(f'Invalid Genkai legacy sense destinations: {row["key"]}')
    bound = []
    original = comparable_genkai_legacy_text(old['original_text'], True)
    for prior, spans, transfer, refs in zip(old['senses'], groups, transfers, trailing):
        position = transfer['position'] - 1
        tail = next((trailing_fields[name][i - 1] for name, i in refs), {})
        text, citations = prior['definition_original'], prior['citations']
        if (not citations or digest(canonical(spans)) != transfer['old_source_sha256']
                or not legacy_citations_match(spans, citations)
                or ''.join(c['quote'] for c in citations) != text or original.count(text) != 1
                or not genkai_sense_source_matches(
                    row['senses'][position], tail, citations, text,
                    period_at=transfer.get('restored_period_at'), prefix_parts=transfer.get('prefix_parts'),
                    suffix_parts=transfer.get('suffix_parts'), corrected_glyph_at=transfer.get('corrected_glyph_at'),
                    restored_glyph_at=transfer.get('restored_glyph_at'))):
            raise ValueError(f'Genkai legacy sense has different original evidence: {row["key"]}:{position + 1}')
        bound.append((detail['senses'][position], prior))
    return bound


def genkai_archived_inflections(row, old, pin):
    """Recover a printed paradigm only when the old form evidence still matches the scan."""
    forms = old['forms']
    if not forms:
        return []
    paradigm = pin.get('retained_paradigm')
    if (not paradigm or pin.get('definition_only') is not True
            or ('printed_quote' not in paradigm and not pin.get('old_box_slice'))):
        raise ValueError(f'Genkai legacy entry has unverified inflections: {row["key"]}')
    ocr = paradigm['quote']
    printed = paradigm.get('printed_quote', ocr.replace('·', '・'))
    stem, ending, *endings = printed.split('・')
    joined = paradigm.get('joined_unindexed_endings')
    unreadable = paradigm.get('unindexed_ocr_tail')
    misread = paradigm.get('unindexed_ocr_positions')
    if joined is not None:
        if ('printed_quote' not in paradigm or not isinstance(joined, list)
                or any(not isinstance(suffix, str) for suffix in joined)
                or len(set(joined)) < 2 or not set(joined) <= set(endings)
                or ''.join(joined) not in ocr.split('·')[1:]):
            raise ValueError(f'Genkai legacy inflections have no corresponding joined OCR endings: {row["key"]}')
        endings = [suffix for suffix in endings if suffix not in joined]
    if unreadable is not None:
        ocr_parts = ocr.split('·')
        start = len(ocr_parts) - len(unreadable) if isinstance(unreadable, list) else 0
        if ('printed_quote' not in paradigm or joined is not None or start <= 2
                or not unreadable or ocr_parts[start:] != unreadable
                or [stem, ending, *endings][:start] != ocr_parts[:start]
                or not endings[start - 2:] or endings[start - 2:] == unreadable
                or set(unreadable) & set(endings)):
            raise ValueError(f'Genkai legacy inflections have a different damaged OCR tail: {row["key"]}')
        endings = endings[:start - 2]
    if misread is not None:
        ocr_parts = ocr.split('·')
        ocr_endings = ocr_parts[2:]
        if ('printed_quote' not in paradigm or joined is not None or unreadable is not None
                or ocr_parts[:2] != [stem, ending] or len(ocr_endings) != len(endings)
                or not isinstance(misread, list) or not misread
                or any(type(position) is not int for position in misread)):
            raise ValueError(f'Genkai legacy inflections have no matching OCR columns: {row["key"]}')
        incorrect = [i for i, (before, after) in enumerate(zip(ocr_endings, endings), 1) if before != after]
        if incorrect != misread:
            raise ValueError(f'Genkai legacy inflections have different damaged OCR endings: {row["key"]}')
        endings = [suffix for i, suffix in enumerate(endings, 1) if i not in incorrect]
    source_segments = [s for f in row.get('printed_context', []) for s in f['source_segments']]
    if 'printed_quote' in paradigm:
        source_segments.extend(row.get('scan_transcription_heading', []))
    segments = [s for s in source_segments if s['raw_text'] == printed]
    if len(segments) != 1 or row['reading'] != stem + ending:
        raise ValueError(f'Genkai legacy paradigm no longer matches the original: {row["key"]}')
    segment, = segments
    matching_ocr = [r for r in segment['ocr_ranges'] if r['raw_text'] == ocr]
    if len(matching_ocr) != 1 or ('printed_quote' not in paradigm and len(segment['ocr_ranges']) != 1):
        raise ValueError(f'Genkai legacy inflections have no unique OCR citation: {row["key"]}')
    raw, = matching_ocr
    x, y, w, h = segment['image_region']
    cite = dict(start=raw['char_start'], end=raw['char_end'], bbox=[x, y, w, h], page=segment['page'],
                quote=raw['raw_text'], page_id=f'{segment["source_id"]}_{segment["page"]}')
    expected = {stem + ''.join(chr(ord(c) - 96) for c in suffix): suffix for suffix in set(endings)}
    if 'printed_quote' in paradigm:
        expected.pop(row['reading'], None)
    if (not expected
            or any(not suffix or any(not 'ァ' <= c <= 'ヶ' for c in suffix) for suffix in endings)
            or len(forms) != len(expected)
            or {f['text'] for f in forms} != expected.keys()
            or any(f['type'] != 'inflected' or f['conjugation'] != paradigm['conjugation']
                   or f['evidence'] != dict(surface=f['text'], stem=stem, printed_ending=expected[f['text']],
                                            citations=[cite]) for f in forms)):
        raise ValueError(f'Genkai legacy inflections disagree with the printed table: {row["key"]}')
    return forms


def merge_genkai_corrected_legacy(conn, item, row, pin, staged_peer=None):
    """Archive an OCR-only entry whose full printed extent was identified on the scan."""
    key, detail = row['key'], item['detail']
    old_id, new_id = int(pin['previous_id']), int(detail['id'])
    record = conn.execute('SELECT detail FROM published.entry_details WHERE lexeme_id=%s', (old_id,)).fetchone()
    old = record['detail'] if record else {}
    senses = old.get('senses', [])
    spans = legacy_source_segments(row)
    definition_only = pin.get('definition_only') is True
    has_transfers = 'sense_transfers' in pin
    if (not old or digest(canonical(old)) != pin['previous_sha256'] or old_id == new_id
            or old.get('headword_index') or old.get('machine_extraction') or old['examples']
            or not senses or len(detail['senses']) < len(senses)
            or any(s['ocr_status'] != 'uncorrected'
                   or (s['definition_modern'] and not definition_only) for s in senses)
            or pin['receipt_sha256'] != row['receipt_sha256']
            or detail['part_of_speech'] != pin['printed_part_of_speech']
            or (not has_transfers and digest(canonical(spans)) != pin['old_source_sha256'])):
        raise ValueError(f'Genkai OCR archive does not match the image-verified replacement: {key}')
    legacy = senses[0]['citations']
    legacy_text = ''.join(c['quote'] for c in legacy)
    original_text = comparable_genkai_legacy_text(old['original_text'], True)
    text_matches = original_text.count(legacy_text) == 1 if definition_only else original_text == legacy_text
    if not has_transfers and (any(s['citations'] != legacy for s in senses)
                              or not legacy_citations_match(spans, legacy) or not text_matches):
        raise ValueError(f'Genkai OCR archive has a different printed extent: {key}')
    forms = genkai_archived_inflections(row, old, pin)
    archive_audit = dict(pin, method='image_verified_same_printed_entry')
    previous_lookup = conn.execute('SELECT surface, form_type, conjugation, provenance FROM published.lookup_forms '
                                   'WHERE lexeme_id=%s', (old_id,)).fetchall()
    if forms:
        item['inflections'] = [dict(f, derivation=f['evidence']) for f in forms]
        detail['forms'].extend(forms)
        if not verified_legacy_forms(old, previous_lookup, detail, archive_audit):
            raise ValueError(f'Genkai legacy inflection lookup disagrees with its detail: {key}')
    old_surface = {f['surface'] for f in previous_lookup}
    indexed_surface = {f['surface'] for f in conn.execute(
        'SELECT surface FROM published.lookup_forms WHERE lexeme_id=%s', (new_id,))}
    indexed_surface.update(f['text'] for f in forms)
    if (old_surface - indexed_surface != set(pin['archive_ocr_surfaces'])
            or sorted(old_surface & indexed_surface) != pin['retained_surfaces']):
        raise ValueError(f'Genkai OCR archive would remove an unaccounted lookup form: {key}')
    evidence = detail['machine_extraction']
    copied_text = legacy_text if definition_only else old['original_text']
    if 'indexed_peer' in pin:
        peer, legacy = genkai_indexed_peer(conn, pin, legacy, staged_peer)
        if peer['id'] == detail['id']:
            raise ValueError(f'Genkai OCR archive has no independent indexed neighbour: {key}')
        copied_text = '\n'.join(c['quote'] for c in legacy)
        targets = [{k: entry[k] for k in ('id', 'headword', 'reading', 'part_of_speech')} for entry in (detail, peer)]
        evidence['image_correction'] = dict(previous_id=pin['previous_id'], audit_sha256=digest(canonical(pin)),
                                            targets=targets)
    if has_transfers:
        if not definition_only or 'indexed_peer' in pin:
            raise ValueError(f'Genkai sense transfers require one printed entry: {key}')
        transfers = genkai_sense_transfers(row, old, detail)
        for target, prior in transfers:
            if prior['definition_modern']:
                target.update(definition_modern=prior['definition_modern'],
                              modernization_status=prior['modernization_status'])
        archived = [dict(text=prior['definition_original'], citations=prior['citations']) for _, prior in transfers]
    elif definition_only:
        if 'indexed_peer' in pin or not genkai_definition_only_archive(row, old, detail, spans,
                                                                       clipped='old_box_slice' in pin,
                                                                       prefix='old_last_box_end' in pin,
                                                                       corrected_prefix=pin.get('corrected_definition_prefix')):
            raise ValueError(f'Genkai OCR archive does not match its printed definition: {key}')
        if senses[0]['definition_modern']:
            detail['senses'][0].update(
                definition_modern=senses[0]['definition_modern'],
                modernization_status=senses[0]['modernization_status'])
    elif not any(contains_legacy_source(dict(r, source_id=heading['source_id'], page=heading['page']), legacy)
                 for heading in row['scan_transcription_heading'] for r in heading['ocr_ranges']):
        raise ValueError(f'Genkai OCR archive does not contain its own printed heading: {key}')
    if not has_transfers:
        archived = [dict(text=copied_text, citations=legacy)]
    evidence['fields'].append(dict(name='citations', values=archived))
    evidence['editorial_receipt']['corrected_legacy_ocr'] = pin
    item['redirect'] = archive_audit


def source_interval(segment):
    return segment['page'], segment['char_start'], segment['char_end']


def indexed_tail_source(conn, old_id):
    return conn.execute('''SELECT d.detail,to_jsonb(e) AS document,
           (SELECT jsonb_agg(to_jsonb(f) ORDER BY f.surface, f.form_type, f.conjugation)
            FROM published.lookup_forms f WHERE f.lexeme_id=d.lexeme_id) AS forms
        FROM published.entry_details d JOIN published.entry_documents e USING (lexeme_id)
        WHERE d.lexeme_id=%s''', (int(old_id),)).fetchone()


def indexed_tail_transfer(pins, groups, previous_id, citations):
    """Require the other indexed correction to claim the exact remaining OCR."""
    target = pins[previous_id]['outgoing_to']
    incoming = pins.get(target, {}).get('incoming_ocr', {})
    candidates = groups.get(target, {})
    if (target == previous_id or incoming.get('previous_id') != previous_id
            or incoming.get('from_indexed_tail') is not True or not citations or not candidates):
        raise ValueError(f'Genkai indexed OCR transfer has no verified destination: {previous_id}')
    if any(not legacy_citations_match(row['indexed_tail_split']['incoming_ocr'], citations)
           for row in candidates.values()):
        raise ValueError(f'Genkai indexed OCR transfer differs from its original citations: {previous_id}')


def reassigned_indexed_senses(old, following, assignments, old_id):
    """Verify legacy senses that the extractor placed under the preceding heading."""
    old_by_id = {sense['id']: sense for sense in old}
    targets = set()
    for sense_id, assignment in assignments.items():
        key, position = assignment['index_id'], assignment['position']
        senses = following.get(key, {}).get('senses', [])
        target = (key, position)
        if sense_id not in old_by_id or target in targets or not 1 <= position <= len(senses):
            raise ValueError(f'Genkai reassigned sense has no unique destination: {old_id}')
        text = re.sub(r'^[（(][一二三四五六七八九十]+[）)]', '', senses[position - 1]['text'])
        if text != old_by_id[sense_id]['definition_original']:
            raise ValueError(f'Genkai reassigned sense differs from the reviewed destination: {old_id}')
        targets.add(target)
    return len(targets)


def separate_indexed_page_marks(citations, marks, old_id):
    """Keep marginal text in the original archive and out of the active citations."""
    match = {(span['page'], span['char_start'], span['char_end']) for span in marks}
    retained, archived = [], []
    for citation in citations:
        location = (citation['page'], citation['span_start'], citation['span_end'])
        (archived if location in match else retained).append(citation)
    if not legacy_citations_match(marks, archived):
        raise ValueError(f'Genkai indexed split lost its original page marks: {old_id}')
    return retained, archived


def prepare_indexed_tail_splits(conn, pending, held, index, plan, pins):
    groups = defaultdict(dict)
    for row, _ in pending:
        if proof := row.get('indexed_tail_split'):
            groups[proof['previous_id']][row['key']] = row
    corrections, recipients, archives = [], [], {}
    for old_id, selected in groups.items():
        pin = pins[old_id]
        order = pin['following_order']
        if len(order) != len(set(order)) or set(order) != selected.keys() or set(order) != pin['following'].keys():
            raise ValueError(f'Genkai indexed OCR split has incomplete following entries: {old_id}')
        if any(held.get(key) != [old_id] for key in order):
            for key in order:
                held[key] = sorted(set(held.get(key, [])) | {old_id})
            continue
        archive = indexed_tail_source(conn, old_id)
        old = archive['detail'] if archive else {}
        old_senses = old.get('senses', [])
        if (not old or not archive['forms'] or digest(canonical(old)) != pin['previous_sha256']
                or old.get('headword_index', {}).get('entry_id') != pin['previous_index_id']
                or old.get('machine_extraction') or old['examples']
                or not old_senses or any(s['definition_modern'] or s['ocr_status'] != 'uncorrected'
                                         for s in old_senses)):
            raise ValueError(f'Indexed Genkai predecessor has changed: {old_id}')

        sha = digest(canonical(pin))
        first = selected[order[0]]['indexed_tail_split']
        previous, initial = first['previous'], first['previous_ocr']
        old_citations = old_senses[0]['citations']
        marks = first.get('archived_page_marks', [])
        if marks and digest(canonical(marks)) != pin['archived_page_marks']['old_source_sha256']:
            raise ValueError(f'Genkai indexed page marks differ from the source review: {old_id}')
        retained_citations, archived_marks = separate_indexed_page_marks(old_citations, marks, old_id)
        reassign_all = pin.get('reassign_all_ocr') is True
        if reassign_all != (not initial):
            raise ValueError(f'Genkai indexed split must declare when all old OCR moves: {old_id}')
        if reassign_all:
            retained_ranges = [(pid, page, span['char_start'], span['char_end'])
                               for pid, page, span in ocr_intervals(previous, include_heading=True)]
            if any(pid == c['source_id'] and page == c['page'] and a < c['span_end'] and c['span_start'] < b
                   for pid, page, a, b in retained_ranges for c in old_citations):
                raise ValueError(f'Genkai reassigned OCR still overlaps the corrected index entry: {old_id}')
        # The legacy extractor repeated the entire OCR citation for each numbered sense.
        reassigned = reassigned_indexed_senses(old_senses, selected, pin.get('reassigned_senses', {}), old_id)
        if (len(previous['senses']) < len(old_senses) - reassigned
                or any(s['citations'] != old_citations for s in old_senses)):
            raise ValueError(f'Genkai indexed split needs separate proof for the earlier senses: {old_id}')
        retained_count = len(initial)
        if pin.get('retained_ocr_at_end') is True:
            if not initial or pin.get('incoming_ocr') or pin.get('outgoing_to'):
                raise ValueError(f'Genkai indexed split cannot isolate the final retained citation: {old_id}')
            previous_citations = retained_citations[-retained_count:]
            following_citations = retained_citations[:-retained_count]
        else:
            previous_citations = retained_citations[:retained_count]
            following_citations = retained_citations[retained_count:]
        if (previous['key'] != pin['previous_index_id'] or previous['part_of_speech'] != old['part_of_speech']
                or digest(canonical(initial)) != pin['retained_ocr']['old_source_sha256']
                or not legacy_citations_match(initial, previous_citations)):
            raise ValueError(f'Genkai indexed split lost its retained entry: {old_id}')
        before = make_item(previous, dict(old, senses=[]), plan)
        fragments = [before]
        consumed = 0
        for key in order:
            row = selected[key]
            proof = row['indexed_tail_split']
            parts = proof['source_segments']
            old_tail = following_citations[consumed:consumed + len(parts)]
            if (proof['audit_sha256'] != sha or proof['previous'] != previous or proof['previous_ocr'] != initial
                    or digest(canonical(parts)) != pin['following'][key]['old_source_sha256']
                    or not legacy_citations_match(parts, old_tail)):
                raise ValueError(f'Genkai indexed split mismatched an OCR citation: {key}')
            new = make_item(row, index[key], plan)
            new['detail']['machine_extraction']['fields'].append(
                dict(name='citations', values=[dict(text='\n'.join(c['quote'] for c in old_tail), citations=old_tail)]))
            fragments.append(new)
            consumed += len(parts)
        if pin.get('outgoing_to'):
            indexed_tail_transfer(pins, groups, old_id, following_citations[consumed:])
            consumed = len(following_citations)
        if (consumed != len(following_citations)
                or ''.join(c['quote'] for c in old_citations) != comparable_genkai_legacy_text(old['original_text'], True)):
            raise ValueError(f'Genkai indexed split would lose an OCR citation: {old_id}')
        if initial:
            before['detail']['original_text'] = '\n'.join(c['quote'] for c in previous_citations)
            before['detail']['machine_extraction']['fields'].append(
                dict(name='citations', values=[dict(text=before['detail']['original_text'], citations=previous_citations)]))
        else:
            before['detail']['original_text'] = before['detail']['machine_extraction']['raw_text']
        if incoming := pin.get('incoming_ocr'):
            record = conn.execute('SELECT detail FROM published.entry_details WHERE lexeme_id=%s',
                                  (int(incoming['previous_id']),)).fetchone()
            incoming_detail = record['detail'] if record else {}
            spans = first['incoming_ocr']
            senses = incoming_detail.get('senses', [])
            if senses and incoming.get('from_legacy_partition'):
                start = incoming['citation_start']
                citations = senses[0]['citations'][start:start + len(spans)] if start >= 0 else []
            else:
                citations = senses[0]['citations'][-len(spans):] if senses else []
            if (not reassign_all or digest(canonical(incoming_detail)) != incoming['previous_sha256']
                    or not legacy_citations_match(spans, citations)):
                raise ValueError(f'Genkai corrected index entry lost its incoming OCR: {old_id}')
            before['detail']['machine_extraction']['fields'].append(
                dict(name='citations', values=[dict(text='\n'.join(c['quote'] for c in citations), citations=citations)]))
        targets = [{k: item['detail'][k] for k in ('id', 'headword', 'reading', 'part_of_speech')}
                   for item in fragments]
        correction = dict(joined=True, previous_id=old_id, audit_sha256=sha, targets=targets, release_sha256=plan)
        for position, item in enumerate(fragments):
            item['detail']['machine_extraction']['image_correction'] = dict(
                correction, indexed_tail_role='preceding' if position == 0 else 'following')
        corrections.append(before)
        recipients.extend(fragments[1:])
        archives[old_id] = dict(previous=archive, audit_sha256=sha, preceding=release_row(before['detail']),
                                following=[release_row(item['detail']) for item in fragments[1:]])
        if archived_marks:
            archives[old_id]['archived_page_marks'] = archived_marks
        for key in order:
            del held[key]
    return recipients, corrections, archives


def prepare_partition_peers(conn, pending, held, index, plan, partitions, corrected_merges):
    pending_rows = {row['key']: row for row, _ in pending}
    peers = {}
    for old_id, partition in partitions.items():
        peer = partition.get('archived_peer', {}).get('indexed_peer', {})
        previous_id = peer.get('corrected_legacy_previous_id')
        if not previous_id or not pending_rows.keys() & partition['members'].keys():
            continue
        key = peer['index_id']
        row = pending_rows.get(key, {})
        pin = row.get('corrected_legacy_ocr', {}).get('audit')
        if (not pin or pin != corrected_merges.get(key) or pin['previous_id'] != previous_id
                or held.get(key) != sorted({old_id, previous_id})
                or index[key]['id'] != peer['id'] or any(i['detail']['id'] == peer['id'] for i in peers.values())):
            raise ValueError(f'Genkai partition has no matching adjacent correction: {old_id}')
        item = make_item(row, index[key], plan)
        merge_genkai_corrected_legacy(conn, item, row, pin)
        peers[old_id] = item
        del held[key]
    return peers


def genkai_partition_order(groups, partitions, held, index):
    """Stage a partition that owns a shared citation before its dependent archives."""
    dependencies = TopologicalSorter()
    overlaps = defaultdict(set)
    owners = {}
    for old_id in groups:
        dependencies.add(old_id)
        for proof in genkai_partition_peer_pins(partitions[old_id]):
            peer = proof['indexed_peer']
            owner = peer.get('partition_legacy_previous_id')
            if owner not in groups:
                continue
            key = peer['index_id']
            if key not in groups[owner] or index[key]['id'] != peer['id']:
                raise ValueError(f'Genkai neighbouring partition does not own the cited heading: {old_id}')
            dependencies.add(old_id, owner)
            overlaps[key].add(old_id)
            owners[key] = owner
    order = list(dependencies.static_order())
    for key, donors in overlaps.items():
        owner = owners[key]
        if held.get(key) != sorted(donors | {owner}):
            raise ValueError(f'Genkai neighbouring partition has unaccounted overlaps: {key}')
        held[key] = [owner]
    return order


def genkai_partition_peer_groups(pin, source):
    peers = genkai_partition_peer_pins(pin)
    single = source.get('archived_peer_citations', [])
    groups = source.get('archived_peer_citation_groups', [])
    if (single and groups) or len(peers) != (1 if single else len(groups)) or (groups and len(groups) < 2):
        raise ValueError('Genkai archive has different neighbour and citation groups')
    return zip(peers, [single] if single else groups, strict=True)


def prepare_legacy_partitions(conn, rows, held, index, plan, partitions, tail_pins, staged_peers=None):
    groups = defaultdict(dict)
    indexed = {}
    for row, _ in rows:
        if proof := row.get('legacy_ocr_partition'):
            groups[proof['previous_id']][row['key']] = row
        if proof := row.get('indexed_tail_split'):
            indexed[proof['previous_id']] = proof
    def incomplete(_record, _reason, previous):
        raise ValueError(f'Incomplete Genkai OCR partition: {previous}')

    items = []
    staged_partition_members = {}
    staged_groups = set()
    for old_id in genkai_partition_order(groups, partitions, held, index):
        rows_by_key = groups[old_id]
        pin = partitions[old_id]
        keys = pin['parts']
        if set(keys) != rows_by_key.keys() or len(keys) != len(pin['members']):
            raise ValueError(f'Incomplete Genkai OCR partition: {old_id}')
        if any(held.get(key) != [old_id] for key in keys):
            for key in keys:
                held[key] = sorted(set(held.get(key, [])) | {old_id})
            continue
        row = conn.execute('SELECT detail FROM published.entry_details WHERE lexeme_id=%s', (int(old_id),)).fetchone()
        old = row['detail'] if row else {}
        senses = old.get('senses', [])
        citations = senses[0]['citations'] if senses else []
        if (not old or digest(canonical(old)) != pin['previous_sha256'] or old.get('headword_index')
                or old.get('machine_extraction') or old['examples'] or old['forms']
                or not citations or len(senses) != pin.get('repeated_sense_citations', 1)
                or any(s['definition_modern'] or s['ocr_status'] != 'uncorrected'
                       or s['citations'] != citations for s in senses)):
            raise ValueError(f'Genkai OCR partition source changed: {old_id}')
        citation_keys = [(c['page'], c['span_start'], c['span_end']) for c in citations]
        assigned = {}
        for key in keys:
            member = pin['members'][key]
            spans = legacy_source_segments(rows_by_key[key])
            if digest(canonical(spans)) != member['old_source_sha256']:
                raise ValueError(f'Genkai OCR partition member changed: {key}')
            for span in spans:
                interval = source_interval(span)
                if interval in assigned:
                    raise ValueError(f'Genkai OCR partition repeats a source range: {key}')
                assigned[interval] = span, key
        if receiver := pin.get('indexed_recipient'):
            incoming = tail_pins.get(receiver, {}).get('incoming_ocr', {})
            spans = indexed.get(receiver, {}).get('incoming_ocr', [])
            if (incoming.get('previous_id') != old_id or incoming.get('from_legacy_partition') is not True
                    or incoming.get('previous_sha256') != pin['previous_sha256'] or not spans
                    or any(source_interval(span) in assigned for span in spans)):
                raise ValueError(f'Genkai OCR partition has no verified indexed recipient: {old_id}')
            assigned.update({source_interval(span): (span, receiver) for span in spans})
        if mark := pin.get('archived_page_marks'):
            spans = rows_by_key[keys[0]]['legacy_ocr_partition'].get('archived_page_marks', [])
            marks_by_interval = {source_interval(span): (span, None) for span in spans}
            if (not spans or len(marks_by_interval) != len(spans) or assigned.keys() & marks_by_interval.keys()
                    or digest(canonical(spans)) != mark['old_source_sha256']):
                raise ValueError(f'Genkai archived page mark conflicts with an entry: {old_id}')
            assigned.update(marks_by_interval)
        peer_proofs = []
        reviewed = rows_by_key[keys[0]]['legacy_ocr_partition']
        for peer, spans in genkai_partition_peer_groups(pin, reviewed):
            peer_pin = peer['indexed_peer']
            peer_citations, _ = genkai_peer_citations(citations, peer_pin)
            staged = (staged_peers or {}).get(old_id)
            if peer_pin.get('partition_legacy_previous_id') in groups:
                staged = staged_partition_members.get(peer_pin['index_id'])
                if staged is None:
                    raise ValueError(f'Genkai neighbouring partition was not staged: {old_id}')
            related, _ = genkai_indexed_peer(conn, peer, citations, staged)
            peer_spans = {source_interval(span): (span, None) for span in spans}
            if (assigned.keys() & peer_spans.keys() or any(related['id'] == index[key]['id'] for key in keys)
                    or not legacy_citations_match(spans, peer_citations)
                    or digest(canonical(spans)) != peer['old_source_sha256']):
                raise ValueError(f'Genkai OCR partition lost the indexed neighbour’s citations: {old_id}')
            assigned.update(peer_spans)
            peer_proofs.append(dict(id=related['id'], index_id=peer_pin['index_id'], citations=peer_citations))
        if (len(assigned) != len(citations) or set(citation_keys) != assigned.keys()
                or not legacy_citations_match([assigned[k][0] for k in citation_keys], citations)
                or ''.join(c['quote'] for c in citations) != comparable_genkai_legacy_text(old['original_text'], True)):
            raise ValueError(f'Genkai OCR partition would lose or duplicate a citation: {old_id}')
        old_surfaces = {f['surface'] for f in conn.execute(
            'SELECT surface FROM published.lookup_forms WHERE lexeme_id=%s', (int(old_id),))}
        target_ids = [int(index[key]['id']) for key in keys]
        retained = {f['surface'] for f in conn.execute(
            'SELECT surface FROM published.lookup_forms WHERE lexeme_id=ANY(%s)', (target_ids,))}
        audit = dict(previous_id=old_id, previous_sha256=pin['previous_sha256'], parts=keys,
                     audit_sha256=digest(canonical(pin)), note=pin['note'], method='image_verified_adjacent_entries',
                     archive_ocr_surfaces=pin['archive_ocr_surfaces'], retained_surfaces=pin['retained_surfaces'])
        if receiver:
            audit['indexed_recipient'] = receiver
        if mark:
            audit['archived_page_marks'] = [c for k, c in zip(citation_keys, citations) if k in marks_by_interval]
        if len(peer_proofs) == 1:
            audit['archived_peer_citations'], = peer_proofs
        elif peer_proofs:
            audit['archived_peer_citation_groups'] = peer_proofs
        members = []
        for key in keys:
            candidate = rows_by_key[key]
            member = pin['members'][key]
            old_citations = [c for k, c in zip(citation_keys, citations) if assigned[k][1] == key]
            item = make_item(candidate, index[key], plan)
            heading_anchored = any(
                contains_legacy_source(dict(r, source_id=h['source_id'], page=h['page']), old_citations)
                for h in candidate['scan_transcription_heading'] for r in h['ocr_ranges'])
            if member.get('legacy_cites_body_only') is True:
                fragments = [dict(r, source_id=s['source_id'], page=s['page'])
                             for values in item['record']['fields'].values() for value in values
                             for s in value['source_segments'] for r in s['ocr_ranges']]
                heading_anchored = not heading_anchored and all(
                    any(contains_legacy_source(fragment, [citation]) for fragment in fragments)
                    for citation in old_citations)
            if item['detail']['part_of_speech'] != member['printed_part_of_speech'] or not heading_anchored:
                raise ValueError(f'Genkai OCR partition does not anchor the heading: {key}')
            item['detail']['machine_extraction']['fields'].append(
                dict(name='citations', values=[dict(text='\n'.join(c['quote'] for c in old_citations), citations=old_citations)]))
            retained.update(form['text'] for form in record_forms(item['record'], 'editorial'))
            item['record']['source_entry_key'] = key
            item['partition'] = audit
            members.append(item)
            del held[key]
        if (old_surfaces - retained != set(pin['archive_ocr_surfaces'])
                or sorted(old_surfaces & retained) != pin['retained_surfaces']):
            raise ValueError(f'Genkai OCR partition would lose a lookup form: {old_id}')
        confirmed = finalize_partitions(members, incomplete)
        items.extend(confirmed)
        staged_partition_members.update((item['record']['source_entry_key'], item['detail']) for item in confirmed)
        staged_groups.add(old_id)
    for old_id in groups:
        for proof in genkai_partition_peer_pins(partitions[old_id]):
            owner = proof['indexed_peer'].get('partition_legacy_previous_id')
            if owner in groups and (owner in staged_groups) != (old_id in staged_groups):
                raise ValueError(f'Genkai neighbouring partitions must be staged together: {old_id}')
    return items


def check_public_search(conn, items):
    verify_search(conn, items)
    readings = []
    for item in items:
        detail = item['detail']
        if 'reading_supplement' in detail.get('machine_extraction', {}).get('editorial_receipt', {}):
            readings.append((int(detail['id']), detail['reading']))
    if readings:
        missing = conn.execute('''SELECT w.id FROM unnest(%s::bigint[],%s::text[]) w(id,reading)
            WHERE NOT EXISTS (
                SELECT 1 FROM published.entry_documents e JOIN published.lookup_forms f USING (lexeme_id)
                WHERE e.lexeme_id=w.id AND e.reading=w.reading AND e.sort_key=w.reading
                  AND w.reading=ANY(e.forms) AND f.form_type='reading' AND f.surface=w.reading
                  AND f.match_key=published.word_key(w.reading))
            LIMIT 1''', tuple(map(list, zip(*readings, strict=True)))).fetchone()
        if missing:
            raise ValueError(f"Missing verified Setsuyo search reading: {missing['id']}")
    conn.execute('SET LOCAL ROLE kokusho_anon')
    try:
        for offset in range(0, len(items), 256):
            batch = items[offset:offset + 256]
            ids = [item['detail']['id'] for item in batch]
            results = conn.execute('''SELECT api.get_entry(id) AS detail
                FROM unnest(%s::text[]) WITH ORDINALITY AS requested(id, n) ORDER BY n''', (ids,))
            for item, result in zip(batch, results, strict=True):
                if result['detail'] != item['detail']:
                    raise ValueError(f"Anonymous dictionary detail mismatch: {item['detail']['id']}")
        check_sample_search(conn, items)
    finally:
        conn.execute('RESET ROLE')


def check_sample_search(conn, items):
    for pid in SOURCE_IDS.values():
        sample = next((i['detail'] for i in items if i['detail']['machine_extraction']['citations'][0]['source_id'] == pid
                       and len(i['detail']['headword']) >= 2), None)
        if sample is None:
            continue
        hits = conn.execute("SELECT id FROM api.search_entries(%s,'literal',100,0,ARRAY[%s])",
                            (sample['headword'], pid)).fetchall()
        if sample['id'] not in {r['id'] for r in hits}:
            raise ValueError(f"Anonymous filtered search could not find {sample['id']}")


def verify_replayed_search(conn, entries, *, capture=None):
    """Check every public projection in one statement under the anonymous role."""
    expected = {int(r['id']): r['detail_sha256'] for r in entries}
    if len(expected) != len(entries):
        raise ValueError('Duplicate release identity')
    conn.execute('SET LOCAL ROLE kokusho_anon')
    try:
        rows = conn.execute("""SELECT d.lexeme_id, response.detail FROM published.entry_details d
            JOIN published.entry_documents e USING (lexeme_id)
            CROSS JOIN LATERAL (SELECT api.get_entry(d.lexeme_id::text) AS detail OFFSET 0) response
            WHERE d.lexeme_id=ANY(%s)
              AND e.headword=d.detail->>'headword'
              AND EXISTS (SELECT 1 FROM published.lookup_forms f WHERE f.lexeme_id=d.lexeme_id
                  AND f.form_type='headword' AND f.surface=e.headword
                  AND f.match_key=published.word_key(e.headword))
              AND (NOT coalesce((d.detail#>'{machine_extraction,editorial_receipt}') ? 'reading_supplement',false)
                  OR (e.reading=d.detail->>'reading' AND e.sort_key=e.reading AND e.reading=ANY(e.forms)
                      AND EXISTS (SELECT 1 FROM published.lookup_forms f WHERE f.lexeme_id=d.lexeme_id
                          AND f.form_type='reading' AND f.surface=e.reading
                          AND f.match_key=published.word_key(e.reading))))
              AND response.detail=d.detail""", (list(expected),))
        samples = {}
        active = {} if capture is not None else None
        for row in rows:
            detail = row['detail']
            if (detail['id'] != str(row['lexeme_id'])
                    or expected.pop(row['lexeme_id']) != digest(canonical(detail))):
                raise ValueError(f"Existing isolation release differs from its receipt: {row['lexeme_id']}")
            if active is not None:
                # The SELECT above checked api.get_entry(id) = detail under kokusho_anon.
                active[detail['id']] = detail
            if len(detail['headword']) >= 2:
                pid = detail['machine_extraction']['citations'][0]['source_id']
                samples.setdefault(pid, row)
        if expected:
            raise ValueError(f'Missing or changed anonymous search records: {len(expected)}, first {next(iter(expected))}')
        check_sample_search(conn, samples.values())
        if capture is not None:
            capture(conn, active)
    finally:
        conn.execute('RESET ROLE')


def setsuyo_withdrawals(conn, rows):
    holds = json.loads(SETSUYO_REGISTRATION_HOLDS.read_bytes())
    withdrawals = []
    for row in rows:
        if row['result'] != 'registration_hold':
            continue
        hold = holds.get(row['key'])
        if (row['dictionary'] != 'setsuyo' or hold is None or hold != row['withdrawal']
                or hold['receipt_sha256'] != row['receipt_sha256']):
            raise ValueError(f"Unverified request to withdraw {row['key']}")
        identifier = int(stable_id(row['key']))
        found = conn.execute('''SELECT d.detail,to_jsonb(e) AS document
            FROM published.entry_documents e JOIN published.entry_details d USING (lexeme_id)
            WHERE lexeme_id=%s''', (identifier,)).fetchone()
        if not found:
            continue
        detail = found['detail']
        extraction = detail.get('machine_extraction', {})
        if (detail['extraction_id'] != row['key'] or detail['publication_status'] != 'provisional'
                or detail['senses'] or detail['examples'] or extraction.get('engine') != 'editorial-registration'
                or extraction['citations'][0]['source_id'] != SOURCE_IDS['setsuyo']
                or digest(canonical(detail)) != hold['detail_sha256']):
            raise ValueError(f"Cannot withdraw a divergent Setsuyo registration: {row['key']}")
        forms = conn.execute('''SELECT to_jsonb(f) AS form FROM published.lookup_forms f
            WHERE lexeme_id=%s ORDER BY surface,form_type,conjugation''', (identifier,)).fetchall()
        withdrawals.append(dict(id=str(identifier), key=row['key'], reason=hold['reason'],
                                detail_sha256=hold['detail_sha256'], previous_detail=detail,
                                previous_document=found['document'], previous_forms=[f['form'] for f in forms]))
    return withdrawals


def apply(conn, items, plan, withdrawals):
    updated = {int(i['detail']['id']) for i in items if i['added_senses'] or i.get('added_reading') or i.get('added_note')}
    added = [int(i['detail']['id']) for i in items if int(i['detail']['id']) not in updated]
    withdrawn = [int(w['id']) for w in withdrawals]
    archived = [int(i['redirect']['previous_id']) for i in items if 'redirect' in i]
    if conn.execute("""SELECT 1 FROM published.entry_documents WHERE lexeme_id=ANY(%s)
        UNION ALL SELECT 1 FROM published.entry_redirects WHERE previous_id=ANY(%s) LIMIT 1""",
                    (added, added)).fetchone():
        raise ValueError('Setsuyo identifier is already in use')
    # PostgreSQL creates a new tuple even for an UPDATE to identical JSON.
    # Compare row versions only within this transaction, never across releases.
    conn.execute('''CREATE TEMP TABLE editorial_before ON COMMIT DROP AS
        SELECT lexeme_id, tableoid AS rel, ctid AS pos, xmin AS version FROM published.entry_details''')
    write_publication(conn, items, dict(id=plan, parameters=dict(profile=dict(dictionary='editorial'))))
    readings = [(int(i['detail']['id']),i['detail']['reading']) for i in items if i.get('added_reading')]
    if readings:
        result = conn.execute('''UPDATE published.entry_documents e SET reading=v.reading, sort_key=v.reading
            FROM unnest(%s::bigint[],%s::text[]) v(id,reading)
            WHERE e.lexeme_id=v.id AND e.reading IS NULL''', tuple(map(list,zip(*readings,strict=True))))
        if result.rowcount != len(readings):
            raise ValueError('Existing search reading changed')
    move_legacy(conn, items)
    if withdrawn:
        removed = conn.execute('DELETE FROM published.entry_documents WHERE lexeme_id=ANY(%s)', (withdrawn,))
        if removed.rowcount != len(withdrawn):
            raise ValueError('Incomplete Setsuyo withdrawal in the isolation database')
    from scripts.publication_version_check import check_versions
    check_versions(conn, 'editorial_before', withdrawn + archived, updated)
    conn.execute('''UPDATE published.sources SET detail=jsonb_set(detail,'{entry_count}',
        to_jsonb((detail->>'entry_count')::int+%s)) WHERE id=3439535''', (len(added) - len(withdrawn),))
    if archived:
        conn.execute('''UPDATE published.sources SET detail=jsonb_set(detail,'{entry_count}',
            to_jsonb((detail->>'entry_count')::int-%s)) WHERE id=992954''', (len(archived),))
    conn.execute('''UPDATE published.release_info SET detail=detail||jsonb_build_object(
        'entry_count',(SELECT count(*) FROM published.entry_details),
        'sense_count',CASE WHEN to_regclass('published.editorial_single_sense') IS NOT NULL
                            AND to_regclass('published.editorial_multiple_senses') IS NOT NULL THEN
            (SELECT count(*) FROM published.entry_details WHERE jsonb_array_length(detail->'senses')=1)
            + coalesce((SELECT sum(jsonb_array_length(detail->'senses')) FROM published.entry_details
                        WHERE jsonb_array_length(detail->'senses')>1),0)
        ELSE (SELECT sum(jsonb_array_length(detail->'senses')) FROM published.entry_details) END) WHERE singleton''')
    check_public_search(conn, items)


def release_row(detail):
    return dict(id=detail['id'], key=detail['extraction_id'], sense_count=len(detail['senses']),
                detail_sha256=digest(canonical(detail)))


def release_entries(report):
    return report['registered'] + report.get('enriched', []) + report.get('retained', [])


def prior_registrations(conn, candidates):
    ids = [identifier for _, identifier in candidates]
    return {r['lexeme_id']: r['detail'] for r in conn.execute("""SELECT * FROM published.entry_details
        WHERE lexeme_id=ANY(%s) AND detail#>>'{machine_extraction,engine}'='editorial-registration'""", (ids,))}


def check_unregistered_candidates(conn, rows, registered_rows):
    registered_keys = {row['key'] for row in registered_rows}
    held = {dictionary: [] for dictionary in SOURCE_IDS}
    for row in rows:
        if row['key'] not in registered_keys:
            held[row['dictionary']].append(row['key'])
    if conn.execute('SELECT 1 FROM published.entry_documents WHERE lexeme_id=ANY(%s) LIMIT 1',
                    ([int(stable_id(key)) for key in held['setsuyo']],)).fetchone():
        raise ValueError('A held Setsuyo candidate is visible in the dictionary')
    if conn.execute("""SELECT 1 FROM published.entry_details
        WHERE detail#>>'{headword_index,entry_id}'=ANY(%s)
        AND detail->'senses' IS DISTINCT FROM '[]'::jsonb LIMIT 1""", (held['genkai'],)).fetchone():
        raise ValueError('A held Genkai candidate has a visible sense')
    return {dictionary: len(keys) for dictionary, keys in held.items()}


def count_excluded_non_headwords(rows):
    return sum(row['dictionary'] == 'setsuyo' and row['result'] == 'excluded_non_headword' for row in rows)


def count_recovered_genkai_chains(rows):
    return sum(row['dictionary'] == 'genkai' and 'source_receipt_chain' in row for row in rows)


def check_legacy_merge_archives(conn, rows, registered_rows):
    rows_by_key = {row['key']: row for row in rows}
    known = {row['key']: (row['legacy_ocr_merge'], 'exact_indexed_entry_and_source')
             for row in rows if 'legacy_ocr_merge' in row}
    known.update({row['key']: (row['corrected_legacy_ocr']['audit'], 'image_verified_same_printed_entry')
                  for row in rows if 'corrected_legacy_ocr' in row})
    registered = {r['key']: r['id'] for r in registered_rows}
    partitions = json.loads(GENKAI_LEGACY_PARTITIONS.read_bytes())
    old_ids = {int(known[key][0]['previous_id']) for key in registered.keys() & known.keys()}
    surface_ids = {int(registered[key]) for key in registered.keys() & known.keys()
                   if 'corrected_legacy_ocr' in rows_by_key[key]}
    for old_id, pin in partitions.items():
        members = set(pin['parts']) & registered.keys()
        if members:
            old_ids.add(int(old_id))
            surface_ids.update(int(registered[k]) for k in members)
    archives = {str(r['previous_id']): r for r in conn.execute("""
        SELECT previous_id,current_id,previous_detail,previous_forms,audit FROM published.entry_redirects r
        WHERE r.previous_id=ANY(%s::bigint[]) AND NOT EXISTS (
            SELECT 1 FROM published.entry_documents e WHERE e.lexeme_id=r.previous_id)""", (sorted(old_ids),))}
    surfaces = defaultdict(set)
    for form in conn.execute("""SELECT lexeme_id,surface FROM published.lookup_forms
            WHERE lexeme_id=ANY(%s::bigint[])""", (sorted(surface_ids),)):
        surfaces[str(form['lexeme_id'])].add(form['surface'])
    confirmed = 0
    for row in registered_rows:
        if row['key'] not in known:
            continue
        pin, method = known[row['key']]
        archived = archives.get(pin['previous_id'])
        if (not archived or str(archived['current_id']) != row['id'] or not archived['previous_forms']
                or archived['audit'] != dict(pin, method=method)
                or digest(canonical(archived['previous_detail'])) != pin['previous_sha256']):
            raise ValueError(f"Genkai legacy archive changed for {row['key']}")
        if method == 'image_verified_same_printed_entry':
            former = {form['surface'] for form in archived['previous_forms']}
            current = surfaces[row['id']]
            if former - current != set(pin['archive_ocr_surfaces']) or former & current != set(pin['retained_surfaces']):
                raise ValueError(f"Genkai OCR lookup archive changed for {row['key']}")
            if 'indexed_peer' in pin:
                genkai_indexed_peer(conn, pin, archived['previous_detail']['senses'][0]['citations'])
            if 'sense_transfers' in pin or 'retained_paradigm' in pin:
                active = indexed_tail_source(conn, row['id'])
            if 'sense_transfers' in pin:
                transfers = genkai_sense_transfers(rows_by_key[row['key']], archived['previous_detail'], active['detail'])
                copied = [value for field in active['detail']['machine_extraction']['fields']
                          if field['name'] == 'citations' for value in field['values']]
                if (copied != [dict(text=prior['definition_original'], citations=prior['citations'])
                               for _, prior in transfers]
                        or any(target['definition_modern'] != prior['definition_modern']
                               or target['modernization_status'] != prior['modernization_status']
                               for target, prior in transfers if prior['definition_modern'])):
                    raise ValueError(f"Genkai archived sense is missing from its destination for {row['key']}")
            if 'retained_paradigm' in pin:
                forms = genkai_archived_inflections(rows_by_key[row['key']], archived['previous_detail'], pin)
                lookup = {f['surface']: f for f in active['forms'] if f['form_type'] == 'inflected'}
                if any(f not in active['detail']['forms'] or f['text'] not in lookup
                       or lookup[f['text']]['conjugation'] != f['conjugation']
                       or lookup[f['text']]['provenance'].get('derivation') != f['evidence'] for f in forms):
                    raise ValueError(f"Genkai archived inflection is missing from search for {row['key']}")
        confirmed += 1
    for old_id, pin in partitions.items():
        keys = pin['parts']
        if not set(keys) & registered.keys():
            continue
        if set(keys) - registered.keys():
            raise ValueError(f'Incomplete registered Genkai partition: {old_id}')
        archive = archives.get(old_id)
        if (not archive or str(archive['current_id']) != registered[keys[0]] or not archive['previous_forms']
                or digest(canonical(archive['previous_detail'])) != pin['previous_sha256']
                or archive['audit']['audit_sha256'] != digest(canonical(pin))
                or archive['audit'].get('indexed_recipient') != pin.get('indexed_recipient')
                or [t['id'] for t in archive['audit']['targets']] != [registered[k] for k in keys]):
            raise ValueError(f'Genkai OCR partition archive changed: {old_id}')
        current = set().union(*(surfaces[registered[key]] for key in keys))
        former = {form['surface'] for form in archive['previous_forms']}
        if former - current != set(pin['archive_ocr_surfaces']) or former & current != set(pin['retained_surfaces']):
            raise ValueError(f'Genkai OCR partition lookup archive changed: {old_id}')
        if mark := pin.get('archived_page_marks'):
            original = rows_by_key[keys[0]]['legacy_ocr_partition']['archived_page_marks']
            if (digest(canonical(original)) != mark['old_source_sha256']
                    or not legacy_citations_match(original, archive['audit'].get('archived_page_marks', []))):
                raise ValueError(f'Genkai OCR partition archive lost a page mark: {old_id}')
        reviewed = rows_by_key[keys[0]]['legacy_ocr_partition']
        expected_peers = []
        for proof, spans in genkai_partition_peer_groups(pin, reviewed):
            citations = archive['previous_detail']['senses'][0]['citations']
            peer, _ = genkai_indexed_peer(conn, proof, citations)
            related, _ = genkai_peer_citations(citations, proof['indexed_peer'])
            if not legacy_citations_match(spans, related) or digest(canonical(spans)) != proof['old_source_sha256']:
                raise ValueError(f'Genkai OCR partition archive lost the indexed neighbour’s citations: {old_id}')
            expected_peers.append(dict(id=peer['id'], index_id=proof['indexed_peer']['index_id'], citations=related))
        saved_peers = archive['audit'].get('archived_peer_citation_groups', [])
        if single := archive['audit'].get('archived_peer_citations'):
            saved_peers = [single, *saved_peers]
        if saved_peers != expected_peers:
            raise ValueError(f'Genkai OCR partition archive changed linked neighbours: {old_id}')
        confirmed += 1
    return confirmed


def indexed_tail_lookup_forms_match(active, previous, pin, release):
    """Keep existing lookup rows and verify any newly transcribed variant."""
    retained = [form for form in active if form in previous]
    if retained != previous:
        return False
    variants = {''.join(fragment['quote'] for fragment in group)
                for group in pin['retained'].get('variants', [])}
    expected = {surface for surface in variants if 1 <= len(surface) <= 32}
    expected -= {form['surface'] for form in previous
                 if form['form_type'] == 'variant' and form['conjugation'] is None}
    additions = [form for form in active if form not in previous]
    provenance = dict(import_id=release, source_key=pin['previous_index_id'], derivation=None)
    return (
        len(additions) == len(expected)
        and {form['surface'] for form in additions} == expected
        and all(form['form_type'] == 'variant' and form['conjugation'] is None
                and form['provenance'] == provenance for form in additions)
    )


def check_indexed_tail_splits(conn, pins, registered_rows, current_archives):
    registered = {r['key']: r for r in registered_rows}
    confirmed = 0
    prior_releases = {}
    for old_id, pin in pins.items():
        keys = pin['following_order']
        if not set(keys) & registered.keys():
            continue
        if set(keys) - registered.keys():
            raise ValueError(f'Incomplete applied Genkai indexed split: {old_id}')
        active = indexed_tail_source(conn, old_id)
        if not active:
            raise ValueError(f'Genkai preceding index entry disappeared: {old_id}')
        correction = active['detail']['machine_extraction']['image_correction']
        release = correction['release_sha256']
        archive = current_archives.get(old_id)
        if archive is None:
            if release not in prior_releases:
                old_release = conn.execute('SELECT detail FROM published.provisional_releases WHERE source_id=%s',
                                           ('editorial-qa:' + release,)).fetchone()
                prior_releases[release] = old_release['detail']['indexed_tail_archives'] if old_release else {}
            archive = prior_releases[release].get(old_id)
        if archive is None:
            raise ValueError(f'Genkai indexed split is missing its original document: {old_id}')
        previous = archive['previous']
        new_rows = [registered[key] for key in keys]
        if (digest(canonical(previous['detail'])) != pin['previous_sha256'] or archive['audit_sha256'] != digest(canonical(pin))
                or correction['audit_sha256'] != archive['audit_sha256'] or correction['indexed_tail_role'] != 'preceding'
                or [t['id'] for t in correction['targets']] != [old_id, *(r['id'] for r in new_rows)]
                or release_row(active['detail']) != archive['preceding'] or new_rows != archive['following']
                or not indexed_tail_lookup_forms_match(active['forms'], previous['forms'], pin, release)
                or active['detail']['headword_index'] != previous['detail']['headword_index']):
            raise ValueError(f'Genkai archived index entry differs from its correction: {old_id}')
        if marks := pin.get('archived_page_marks'):
            saved = archive.get('archived_page_marks', [])
            if (len(saved) != len(marks['old_boxes'])
                    or digest(canonical(saved)) != marks['legacy_citations_sha256']):
                raise ValueError(f'Genkai indexed split did not keep its original page marks: {old_id}')
        for row in new_rows:
            item = indexed_tail_source(conn, row['id'])
            detail = item['detail'] if item else {}
            proof = detail.get('machine_extraction', {}).get('image_correction')
            if (not detail or release_row(detail) != row or proof != dict(correction, indexed_tail_role='following')
                    or any(s['definition_original'] in active['document']['search_text'] for s in detail['senses'])):
                raise ValueError(f'Genkai transferred sense has not been separated in search: {row["key"]}')
        confirmed += 1
    return confirmed


def run(raw, expected, write, *, replay_only=False, transaction=None, capture=None):
    if capture is not None and not replay_only:
        raise ValueError('Detail capture requires a read-only replay')
    plan = digest(raw)
    if expected != plan:
        raise ValueError('Registration input digest mismatch')
    rows = read_rows(raw)
    if (Counter(r['dictionary'] for r in rows) != {'genkai': 9012, 'setsuyo': 7752}
            or len({r['key'] for r in rows}) != len(rows)):
        raise ValueError('Registration input inventory is incomplete or duplicated')
    ready = [r for r in rows if r['result'] == 'ready']
    previous_rows = {row['indexed_tail_split']['previous_id']: row['indexed_tail_split']['previous']
                     for row in ready if 'indexed_tail_split' in row}
    if transaction is not None and transaction.info.transaction_status.name != 'INTRANS':
        raise ValueError('Expected an open caller-owned transaction')
    with (connect() if transaction is None else nullcontext(transaction)) as conn:
        if conn.info.dbname != DATABASE or conn.info.host != '127.0.0.1':
            raise ValueError('This command requires the dedicated isolation database')
        if replay_only:
            if write:
                raise ValueError('Cannot write during a read-only replay')
            conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
        if write:
            conn.execute('SELECT pg_advisory_xact_lock(724019)')
        check_source_pages(conn, [*ready, *previous_rows.values()])
        tail_pins = json.loads(GENKAI_INDEXED_TAIL_SPLITS.read_bytes())
        release_key = 'editorial-qa:' + plan
        previous = conn.execute('SELECT detail FROM published.provisional_releases WHERE source_id=%s',
                                (release_key,)).fetchone()
        if replay_only and not previous:
            raise ValueError('Missing isolation release for replay')
        index = index_details(conn, {r['key'] for r in rows if r['dictionary'] == 'genkai'},
                              keys_only=bool(previous))
        if previous:
            report = previous['detail']
            expected_entries = release_entries(report)
            verify_replayed_search(conn, expected_entries, capture=capture)
            quote_pins = {row['key']: row['quote_amendment'] for row in ready if 'quote_amendment' in row}
            for entry in expected_entries:
                if entry['key'] in quote_pins:
                    genkai_quote_search(conn, entry['id'], quote_pins[entry['key']], write)
            hidden = check_unregistered_candidates(conn, rows, expected_entries)
            archived = check_legacy_merge_archives(conn, rows, expected_entries)
            checked_splits = check_indexed_tail_splits(conn, tail_pins, expected_entries,
                                                      report.get('indexed_tail_archives', {}))
            return dict(report, status='verified', unregistered_checks=hidden, checked_legacy_archives=archived,
                        checked_indexed_tail_splits=checked_splits,
                        excluded_non_headwords=count_excluded_non_headwords(rows),
                        recovered_genkai_receipt_chains=count_recovered_genkai_chains(rows))
        candidates = [(row, int(index[row['key']]['id'] if row['dictionary'] == 'genkai' else stable_id(row['key'])))
                      for row in ready]
        prior = prior_registrations(conn, candidates)
        retained = []
        pending = []
        enriched = []
        quote_archives = {}
        detail_updates = {'genkai_image_note_archives': {}, 'genkai_citation_frame_archives': {}}
        reading_pins = json.loads(SETSUYO_READING_SUPPLEMENTS.read_bytes())
        note_pins = json.loads(SETSUYO_NOTE_SUPPLEMENTS.read_bytes())
        for row, identifier in candidates:
            detail = prior.get(identifier)
            if 'image_note_amendment' in row:
                if detail is None:
                    raise ValueError(f'Genkai editorial note correction has no prior entry: {row["key"]}')
                if revised := genkai_image_note_update(row, detail):
                    detail_updates['genkai_image_note_archives'][identifier] = (detail, revised)
                else:
                    retained.append(release_row(detail))
            elif 'citation_frame_amendment' in row:
                if detail is None:
                    raise ValueError(f'Genkai citation frame amendment has no prior entry: {row["key"]}')
                if revised := genkai_citation_frame_update(row, detail):
                    detail_updates['genkai_citation_frame_archives'][identifier] = (detail, revised)
                else:
                    retained.append(release_row(detail))
            elif 'quote_amendment' in row:
                if detail is None:
                    raise ValueError(f'Genkai transcription correction has no prior entry: {row["key"]}')
                item = genkai_quote_update(row, detail, plan)
                if item:
                    quote_archives[str(identifier)] = item.pop('previous_detail')
                    enriched.append(item)
                else:
                    retained.append(release_row(detail))
            elif 'note_supplement' in row:
                key = row['key']
                if detail is None or key not in note_pins:
                    raise ValueError(f"Setsuyo note supplement is missing its earlier registration: {key}")
                previous_detail, item = setsuyo_note_update(row, detail, note_pins[key])
                if 'reading_supplement' in row:
                    earlier = {k: v for k, v in row.items() if k != 'note_supplement'}
                    if setsuyo_reading_update(earlier, previous_detail, reading_pins[key]):
                        raise ValueError(f"Setsuyo note requires the earlier reading supplement: {key}")
                if item:
                    enriched.append(item)
                else:
                    retained.append(release_row(detail))
            elif 'reading_supplement' in row:
                if detail is None or row['key'] not in reading_pins:
                    raise ValueError(f"Setsuyo reading supplement is missing its earlier registration: {row['key']}")
                item = setsuyo_reading_update(row, detail, reading_pins[row['key']])
                if item:
                    enriched.append(item)
                else:
                    retained.append(release_row(detail))
            elif detail is None:
                pending.append((row, identifier))
            elif (detail['extraction_id'] != row['key']
                  or detail['machine_extraction']['record_sha256'] != digest(canonical(row))
                  or {'reading_supplement', 'note_supplement'} & detail['machine_extraction']['editorial_receipt'].keys()):
                raise ValueError(f"Earlier registration needs reconciliation: {row['key']}")
            else:
                retained.append(release_row(detail))
        corrected_sources = {
            split['previous_id']: split['previous']
            for row, _ in pending
            if (split := row.get('indexed_tail_split'))
            and tail_pins[split['previous_id']].get('reassign_all_ocr') is True
        }
        audit_candidates = pending + [(row, int(identifier)) for identifier, row in corrected_sources.items()]
        held = conflicts(conn, audit_candidates)
        for old_id, row in corrected_sources.items():
            incoming = tail_pins[old_id].get('incoming_ocr')
            expected_sources = [incoming['previous_id']] if incoming else []
            if held.pop(row['key'], []) != expected_sources:
                raise ValueError(f"Genkai corrected index entry overlaps existing citations: {row['key']}")
        merges = json.loads(GENKAI_REGISTRATION_MERGES.read_bytes())
        corrected_merges = json.loads(GENKAI_CORRECTED_MERGES.read_bytes())
        partitions = json.loads(GENKAI_LEGACY_PARTITIONS.read_bytes())
        partition_peers = prepare_partition_peers(conn, pending, held, index, plan, partitions, corrected_merges)
        items = prepare_legacy_partitions(conn, pending, held, index, plan, partitions, tail_pins,
                                         {old: item['detail'] for old, item in partition_peers.items()})
        if not partition_peers.keys() <= {i['redirect']['previous_id'] for i in items if 'redirect' in i}:
            raise ValueError('A Genkai adjacent correction would leave its overlapping OCR group active')
        items.extend(partition_peers.values())
        paired_keys = {item['detail']['extraction_id'] for item in partition_peers.values()}
        recipients, corrections, tail_archives = prepare_indexed_tail_splits(conn, pending, held, index, plan, tail_pins)
        corrected_peers = {i['detail']['id']: i['detail'] for i in corrections}
        items.extend(recipients)
        for row, _ in pending:
            if 'legacy_ocr_partition' in row or 'indexed_tail_split' in row or row['key'] in paired_keys:
                continue
            if row['key'] not in held:
                if 'corrected_legacy_ocr' in row:
                    raise ValueError(f"Image-verified OCR source has no matching legacy record: {row['key']}")
                items.append(make_item(row, index.get(row['key']), plan))
            elif (pin := row.get('legacy_ocr_merge')) and held[row['key']] == [pin['previous_id']]:
                if merges.get(row['key']) != pin:
                    raise ValueError(f"Unverified Genkai legacy merge: {row['key']}")
                item = make_item(row, index[row['key']], plan)
                merge_genkai_legacy(conn, item, row, pin)
                items.append(item)
                del held[row['key']]
            elif proof := row.get('corrected_legacy_ocr'):
                pin = proof['audit']
                if corrected_merges.get(row['key']) != pin:
                    raise ValueError(f"Unverified Genkai corrected merge: {row['key']}")
                if held[row['key']] == [pin['previous_id']]:
                    item = make_item(row, index[row['key']], plan)
                    merge_genkai_corrected_legacy(conn, item, row, pin,
                                                 corrected_peers.get(pin.get('indexed_peer', {}).get('id')))
                    items.append(item)
                    del held[row['key']]
        withdrawals = setsuyo_withdrawals(conn, rows)
        report = dict(plan_sha256=plan, status='applied' if write else 'preview',
                      reviewed=dict(Counter(r['dictionary'] for r in rows)), conflicts=held,
                      registered=[release_row(i['detail']) for i in items],
                      enriched=[release_row(i['detail']) for i in enriched]
                               + [release_row(new) for updates in detail_updates.values() for _, new in updates.values()],
                      retained=retained, withdrawn=withdrawals,
                      indexed_tail_archives=tail_archives,
                      excluded_non_headwords=count_excluded_non_headwords(rows),
                      recovered_genkai_receipt_chains=count_recovered_genkai_chains(rows))
        if quote_archives:
            report['genkai_transcription_archives'] = quote_archives
        for name, updates in detail_updates.items():
            if updates:
                report[name] = {str(i): before for i, (before, _) in updates.items()}
        report['redirects'] = {i['redirect']['previous_id']: i['detail']['id'] for i in items if 'redirect' in i}
        for old_id in report['redirects']:
            receiver = partitions.get(old_id, {}).get('indexed_recipient')
            if receiver and receiver not in corrected_peers:
                raise ValueError(f'Genkai OCR partition would leave its indexed recipient unchanged: {old_id}')
        for old_id in corrected_peers:
            pin = tail_pins[old_id]
            incoming = pin.get('incoming_ocr')
            if incoming:
                source = incoming['previous_id']
                if incoming.get('from_indexed_tail'):
                    if source not in corrected_peers or tail_pins[source].get('outgoing_to') != old_id:
                        raise ValueError(f'Genkai indexed OCR transfer would leave its source unchanged: {old_id}')
                elif source not in report['redirects'] or (
                    incoming.get('from_legacy_partition') and partitions.get(source, {}).get('indexed_recipient') != old_id
                ):
                    raise ValueError(f'Genkai corrected index entry would leave a duplicate OCR source: {old_id}')
            if pin.get('outgoing_to') and pin['outgoing_to'] not in corrected_peers:
                raise ValueError(f'Genkai indexed OCR transfer would leave its destination unchanged: {old_id}')
        if write:
            items.extend(enriched)
            items.extend(corrections)
            if items or withdrawals:
                apply(conn, items, plan, withdrawals)
            for updates in detail_updates.values():
                for identifier, (before, after) in updates.items():
                    updated = conn.execute('UPDATE published.entry_details SET detail=%s WHERE lexeme_id=%s AND detail=%s',
                                           (Jsonb(after), identifier, Jsonb(before)))
                    if updated.rowcount != 1:
                        raise ValueError(f'Genkai evidence changed during registration: {identifier}')
                if updates:
                    check_public_search(conn, [dict(detail=after) for _, after in updates.values()])
            quote_pins = {row['key']: row['quote_amendment'] for row in ready if 'quote_amendment' in row}
            for entry in enriched:
                detail = entry['detail']
                if detail['id'] in quote_archives:
                    genkai_quote_search(conn, detail['id'], quote_pins[detail['extraction_id']], True)
            report['unregistered_checks'] = check_unregistered_candidates(conn, rows, release_entries(report))
            report['checked_legacy_archives'] = check_legacy_merge_archives(conn, rows, release_entries(report))
            report['checked_indexed_tail_splits'] = check_indexed_tail_splits(
                conn, tail_pins, release_entries(report), tail_archives)
            conn.execute('INSERT INTO published.provisional_releases VALUES(%s,%s,%s)',
                         (release_key, plan, Jsonb(report)))
        return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('plan', type=Path)
    parser.add_argument('--sha256', required=True)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    print(json.dumps(run(args.plan.read_bytes(), args.sha256, args.apply), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
