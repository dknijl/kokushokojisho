"""Check every staged dictionary entry through the isolated anonymous PostgREST API."""

import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache, partial
import json
from pathlib import Path
from time import sleep
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from kokusho_etl.langextract.publication import public_citations
from kokusho_etl.storage import canonical, digest
from scripts.prepare_editorial_registration import (
    GENKAI_INDEXED_TAIL_SPLITS, GENKAI_LEGACY_PARTITIONS, read_rows, setsuyo_note_segments,
)
from scripts.stage_editorial_registration import (
    GENKAI_REVIEWED_PEER_KEYS, SOURCE_IDS, genkai_peer_has_corrected_source, genkai_peer_ruby_matches, intervals,
    release_entries, source, stable_id,
)


def rpc(port, method, **body):
    request = Request(f'http://127.0.0.1:{port}/rpc/{method}', json.dumps(body).encode(),
                      {'Content-Type': 'application/json'})
    for attempt in range(3):
        try:
            with urlopen(request, timeout=45) as response:
                return json.load(response)
        except HTTPError as error:
            payload = error.read().decode(errors='replace')
            if (attempt < 2 and method in ('search_entries', 'search_senses')
                    and 'canceling statement due to statement timeout' in payload):
                sleep(0.25 * (attempt + 1))
                continue
            query = body.get('q', body.get('entry_id'))
            raise RuntimeError(f"Anonymous {method} failed for {query!r}: {payload}") from error


def find_entries(call, group):
    (pid, word), expected = group
    missing = set(expected)
    offset = 0
    while missing:
        hits = call('search_entries', q=word, query_mode='literal', page_size=100,
                    page_offset=offset, source_ids=[pid])
        missing.difference_update(hit['id'] for hit in hits)
        if len(hits) < 100:
            break
        offset += 100
    return pid, word, sorted(missing)


def inventory(plan, release, *, line_cache=None):
    if line_cache is None:
        candidates = read_rows(plan)
    else:
        # Audit-only: unmodified objects can be shared across consecutive versions.
        current = {}
        candidates = []
        for line in plan.splitlines():
            if line.strip():
                row = line_cache[line] if line in line_cache else json.loads(line)
                candidates.append(row)
                current[line] = row
        line_cache.clear()
        line_cache.update(current)
    by_key = {row['key']: row for row in candidates}
    rows = release_entries(release)
    if (release['plan_sha256'] != digest(plan) or len(by_key) != len(candidates)
            or len({row['id'] for row in rows}) != len(rows)
            or len({row['key'] for row in rows}) != len(rows)
            or any(by_key[row['key']]['result'] != 'ready' for row in rows)):
        raise ValueError('Registration receipt differs from the search plan')
    return by_key, rows


def changed_keys(by_key, rows, release, since):
    old_plan, old_release = since
    if any(r.get('status') not in ('verified', 'applied') for r in (release, old_release)):
        raise ValueError('Incremental checks require applied or verified releases')
    return compare_inventories(by_key, rows, *inventory(old_plan, old_release))


def compare_inventories(by_key, rows, old_candidates, old_rows):
    if old_candidates.keys() != by_key.keys():
        raise ValueError('Candidate inventory changed, run a full check')
    previous = {row['key']: row for row in old_rows}
    current = {row['key']: row for row in rows}
    for key, old in previous.items():
        if key in current:
            if current[key]['id'] != old['id']:
                raise ValueError(f'Registered identity changed for {key}')
        elif (by_key[key]['result'] not in ('registration_hold', 'excluded_non_headword')
              or old['id'] != stable_id(key)):
            raise ValueError(f'Unexplained removal of {key}')
    changed = {key for key, candidate in by_key.items()
               if candidate != old_candidates[key] or current.get(key) != previous.get(key)}
    # A split shares its redirect and target list across all participating entries.
    for field in ('legacy_ocr_partition', 'indexed_tail_split'):
        affected = {by_key[key][field]['previous_id'] for key in changed if field in by_key[key]}
        if affected:
            changed.update(key for key, candidate in by_key.items()
                           if field in candidate and candidate[field]['previous_id'] in affected)
    return changed


def check(call, plan, release, workers=6, *, since=None):
    return check_inventory(call, *inventory(plan, release), release, workers, since=since)


def check_inventory(call, by_key, rows, release, workers, *, since=None):
    registered_ids = {r['key']: r['id'] for r in rows}
    selected = by_key.keys() if since is None else changed_keys(by_key, rows, release, since)
    rows = [row for row in rows if row['key'] in selected]
    withdrawn = [row for key, row in by_key.items() if key in selected and row['result'] == 'registration_hold']
    excluded = [row for key, row in by_key.items() if key in selected and row['result'] == 'excluded_non_headword']

    @lru_cache(maxsize=64)
    def get_entry(identifier):
        return call('get_entry', entry_id=identifier)

    for row in withdrawn + excluded:
        if row['dictionary'] != 'setsuyo' or get_entry(stable_id(row['key'])) is not None:
            raise ValueError(f"Excluded candidate remains visible for {row['key']}")
    groups = defaultdict(set)
    cross_page = []
    checked_image_corrections = 0
    checked_red_mark_headings = 0
    checked_named_references = 0
    checked_printed_references = 0
    checked_search_variants = 0
    checked_printed_context = 0
    checked_legacy_redirects = 0
    checked_corrected_legacy_redirects = 0
    checked_corrected_legacy_peers = 0
    checked_transferred_legacy_senses = 0
    checked_partition_redirects = 0
    checked_partition_entries = 0
    checked_indexed_predecessors = set()
    checked_indexed_following = 0
    checked_duplicate_ocr = 0
    checked_genkai_glyphs = 0
    checked_detached_definitions = 0
    checked_independent_frames = 0
    checked_setsuyo_adjudications = 0
    checked_setsuyo_readings = 0
    checked_setsuyo_reading_supplements = 0
    checked_setsuyo_definition_supplements = 0
    checked_setsuyo_annotation_supplements = 0
    checked_relocated_definitions = 0
    checked_scan_transcriptions = 0
    partitions = json.loads(GENKAI_LEGACY_PARTITIONS.read_bytes())
    indexed_tails = json.loads(GENKAI_INDEXED_TAIL_SPLITS.read_bytes())
    for row in rows:
        candidate = by_key[row['key']]
        pid = SOURCE_IDS[candidate['dictionary']]
        headings = candidate['headword'].split(';') if candidate['headword'] else [candidate['reading']]
        for heading in headings:
            groups[pid, heading].add(row['id'])
        basis = candidate.get('registration_basis')
        note_proof = candidate.get('note_supplement')
        has_setsuyo_definition = note_proof is not None and note_proof['audit']['kind'] == 'definition'
        if basis in ('reviewed_image_correction', 'reviewed_red_mark_image'):
            detail = get_entry(row['id'])
            proof = detail['machine_extraction']['citations'][0]
            expected = candidate['headword_citation']
            if (detail['headword'] != candidate['headword'] or proof['quote'] != expected['raw_text']
                    or proof['evidence_kind'] != 'image_transcription_unreviewed'
                    or proof['source_url'] != expected['source_url'] or proof['bbox'] != expected['image_region']
                    or proof['ocr_ranges'] != expected['ocr_ranges']
                    or any(type(r['box']) is not int or r['box'] < 0 for r in proof['ocr_ranges'])):
                raise ValueError(f"Search detail lost the image correction or retained OCR for {row['id']}")
            if basis == 'reviewed_image_correction':
                checked_image_corrections += 1
            else:
                if proof['ocr_ranges'] or bool(detail['senses']) != has_setsuyo_definition:
                    raise ValueError(f"Image-only heading was assigned unsupported OCR or a sense for {row['id']}")
                checked_red_mark_headings += 1
            if 'draft_headword' in candidate:
                draft = candidate['draft_headword']
                if detail['machine_extraction']['editorial_receipt']['draft_headword'] != draft:
                    raise ValueError(f"Search detail lost the editorial variant for {row['id']}")
                groups[pid, draft].add(row['id'])
                checked_search_variants += 1
            if expanded := candidate.get('expanded_iteration'):
                headings = {field['name']: field['values'] for field in detail['machine_extraction']['fields']}
                if (detail['original_text'] != expected['raw_text']
                        or headings['headword'][0]['text'] != expected['raw_text']
                        or headings['variants'][0]['text'] != expanded
                        or headings['variants'][0]['citations'][0]['quote'] != expected['raw_text']
                        or dict(text=expanded, type='variant') not in detail['forms']):
                    raise ValueError(f"Search detail lost the Setsuyo iteration mark for {row['id']}")
                groups[pid, expanded].add(row['id'])
        if 'indexed_reference' in candidate:
            detail = get_entry(row['id'])
            editorial = detail['machine_extraction']['editorial_receipt']
            if (editorial['indexed_reference'] != candidate['indexed_reference']
                    or detail['senses'][0]['definition_original'] != candidate['senses'][0]['text']):
                raise ValueError(f"Search detail lost the printed cross-reference for {row['id']}")
            if 'reference_target_heading' in candidate and editorial.get('reference_target_heading') != public_citations(
                    candidate['reference_target_heading'], source('genkai')):
                raise ValueError(f"Search detail lost the preceding heading's source for {row['id']}")
            if 'reference_target_tail' in candidate and editorial.get('reference_target_tail') != public_citations(
                    candidate['reference_target_tail'], source('genkai')):
                raise ValueError(f"Search detail lost the preceding entry's final column for {row['id']}")
            checked_named_references += 1
        if candidate.get('printed_reference_unresolved'):
            detail = get_entry(row['id'])
            editorial = detail['machine_extraction']['editorial_receipt']
            if (editorial.get('printed_reference_unresolved') is not True or 'indexed_reference' in editorial
                    or [s['definition_original'] for s in detail['senses']]
                    != [s['text'] for s in candidate['senses']]):
                raise ValueError(f"Search detail lost the printed reference for {row['id']}")
            checked_printed_references += 1
        if 'printed_context' in candidate:
            detail = get_entry(row['id'])
            fields = {f['name']: f['values'] for f in detail['machine_extraction']['fields']}
            retained = [dict(text=v['text'], spans=[(c['page'], c['quote']) for c in v['citations']])
                        for v in fields['printed_context']]
            expected = [dict(text=v['text'], spans=[(s['page'], s['raw_text']) for s in v['source_segments']])
                        for v in candidate['printed_context']]
            if (retained != expected or [s['definition_original'] for s in detail['senses']]
                    != [s['text'] for s in candidate['senses']]):
                raise ValueError(f"Search detail mixed printed quotations with a definition for {row['id']}")
            checked_printed_context += 1
        if 'legacy_ocr_merge' in candidate:
            previous = candidate['legacy_ocr_merge']['previous_id']
            redirect = get_entry(previous)
            if (redirect['id'] != row['id'] or redirect['previous_entry_id'] != previous
                    or not any(f['name'] == 'citations' and f['values'] for f in redirect['machine_extraction']['fields'])):
                raise ValueError(f"Legacy URL lost the merged Genkai entry or its former source for {previous}")
            checked_legacy_redirects += 1
        if corrected := candidate.get('corrected_legacy_ocr'):
            pin = corrected['audit']
            previous = pin['previous_id']
            redirect = get_entry(previous)
            extraction = redirect['machine_extraction']
            old = [v for f in extraction['fields'] if f['name'] == 'citations' for v in f['values']]
            spans = corrected['source_segments']
            if peer := pin.get('indexed_peer'):
                neighbour = get_entry(peer['id'])
                if audit := peer.get('correction_audit_sha256'):
                    neighbour_proof = neighbour['machine_extraction']['image_correction']['audit_sha256']
                else:
                    audit, neighbour_proof = peer['detail_sha256'], digest(canonical(neighbour))
                if (neighbour_proof != audit
                        or [t['id'] for t in extraction['image_correction']['targets']] != [row['id'], peer['id']]):
                    raise ValueError(f"Corrected Genkai redirect lost its indexed neighbour for {previous}")
                spans = spans[:-peer['citation_count']]
                groups[pid, neighbour['headword']].add(peer['id'])
                checked_corrected_legacy_peers += 1
            expected = [[(s['page'], s['char_start'], s['char_end'], s['raw_text']) for s in group]
                        for group in corrected.get('sense_sources', [spans])]
            actual = [[(c['page'], c['span_start'], c['span_end'], c['quote']) for c in v['citations']] for v in old]
            if (redirect['id'] != row['id'] or redirect['previous_entry_id'] != previous
                    or extraction['editorial_receipt']['corrected_legacy_ocr'] != pin or actual != expected):
                raise ValueError(f"Corrected Genkai entry lost its former OCR URL or source for {previous}")
            checked_transferred_legacy_senses += len(corrected.get('sense_sources', []))
            for surface in pin['retained_surfaces']:
                groups[pid, surface].add(row['id'])
            checked_corrected_legacy_redirects += 1
        if proof := candidate.get('legacy_ocr_partition'):
            previous = proof['previous_id']
            pin = partitions[previous]
            detail = get_entry(row['id'])
            extraction = detail['machine_extraction']
            audit = extraction['image_correction']
            old = [c for f in extraction['fields'] if f['name'] == 'citations' for v in f['values']
                   for c in v['citations']]
            expected = [(s['page'], s['char_start'], s['char_end'], s['raw_text']) for s in proof['source_segments']]
            if (audit['previous_id'] != previous or audit['audit_sha256'] != digest(canonical(pin))
                    or [t['id'] for t in audit['targets']] != [registered_ids[k] for k in pin['parts']]
                    or [(c['page'], c['span_start'], c['span_end'], c['quote']) for c in old] != expected):
                raise ValueError(f"Search detail lost a neighbouring Genkai item or its OCR source for {row['id']}")
            for surface in pin['retained_surfaces']:
                if surface in {detail['headword'], detail['reading']}:
                    groups[pid, surface].add(row['id'])
            checked_partition_entries += 1
            if row['key'] == pin['parts'][0]:
                redirect = get_entry(previous)
                if (redirect['id'] != row['id'] or redirect['previous_entry_id'] != previous
                        or redirect['machine_extraction']['image_correction'] != audit):
                    raise ValueError(f"Partitioned Genkai entry lost its original URL for {previous}")
                if related := pin.get('archived_peer'):
                    peer = related['indexed_peer']
                    neighbour = get_entry(peer['id'])
                    archived = audit['archived_peer_citations']
                    quoted = [(c['page'], c['span_start'], c['span_end'], c['quote']) for c in archived['citations']]
                    expected = [(s['page'], s['char_start'], s['char_end'], s['raw_text'])
                                for s in proof['archived_peer_citations']]
                    if GENKAI_REVIEWED_PEER_KEYS & peer.keys():
                        evidence_matches = genkai_peer_has_corrected_source(neighbour, peer, archived['citations'])
                        groups[pid, neighbour['headword']].add(peer['id'])
                    else:
                        evidence_matches = (digest(canonical(neighbour)) == peer['detail_sha256']
                                            and len(archived['citations']) == len(peer['ruby'])
                                            and all(genkai_peer_ruby_matches(neighbour, c, r)
                                                    for c, r in zip(archived['citations'], peer['ruby'])))
                    if (archived['id'] != peer['id'] or archived['index_id'] != peer['index_id']
                            or quoted != expected or digest(canonical(archived['citations'])) != peer['citations_sha256']
                            or not evidence_matches):
                        raise ValueError(f"Partitioned Genkai entry lost the indexed neighbour's source for {previous}")
                checked_partition_redirects += 1
        if split := candidate.get('indexed_tail_split'):
            old_id = split['previous_id']
            pin = indexed_tails[old_id]
            detail = get_entry(row['id'])
            extraction = detail['machine_extraction']
            correction = extraction['image_correction']
            expected_ids = [old_id, *(registered_ids[k] for k in pin['following_order'])]
            moved = [c for f in extraction['fields'] if f['name'] == 'citations'
                     for v in f['values'] for c in v['citations']]
            if (correction['indexed_tail_role'] != 'following' or correction['audit_sha256'] != split['audit_sha256']
                    or [t['id'] for t in correction['targets']] != expected_ids
                    or [(c['page'], c['span_start'], c['span_end'], c['quote']) for c in moved]
                    != [(s['page'], s['char_start'], s['char_end'], s['raw_text']) for s in split['source_segments']]):
                raise ValueError(f"Genkai search lost an original OCR citation after the indexed split: {row['id']}")
            if old_id not in checked_indexed_predecessors:
                previous = get_entry(old_id)
                earlier = previous['machine_extraction']
                retained = [c for f in earlier['fields'] if f['name'] == 'citations' for v in f['values']
                            for c in v['citations']]
                if (previous['id'] != old_id or 'previous_entry_id' in previous
                        or previous['headword_index']['entry_id'] != pin['previous_index_id']
                        or earlier['image_correction'] != dict(correction, indexed_tail_role='preceding')
                        or [(c['page'], c['span_start'], c['span_end'], c['quote']) for c in retained]
                        != [(s['page'], s['char_start'], s['char_end'], s['raw_text'])
                            for s in split['previous_ocr'] + split.get('incoming_ocr', [])]
                        or [s['definition_original'] for s in previous['senses']]
                        != [s['text'] for s in split['previous']['senses']]):
                    raise ValueError(f"Genkai lost its preceding indexed entry: {old_id}")
                groups[pid, previous['headword']].add(old_id)
                checked_indexed_predecessors.add(old_id)
            for sense in candidate['senses']:
                hits = call('search_senses', q=sense['text'], page_size=100, page_offset=0, source_ids=[pid])
                identifiers = {hit['id'] for hit in hits}
                if row['id'] not in identifiers or old_id in identifiers:
                    raise ValueError(f"Transferred Genkai definition was not separated in search: {row['id']}")
            checked_indexed_following += 1
        duplicated = [s for s in intervals(candidate) if len(s.get('ocr_ranges', [])) > 1]
        if duplicated:
            detail = get_entry(row['id'])
            citations = detail['machine_extraction']['citations']
            for span in duplicated:
                if not any(c['quote'] == span['raw_text'] and c['page'] == span['page']
                           and c.get('ocr_ranges') == span['ocr_ranges'] for c in citations):
                    raise ValueError(f"Search lost one of the original OCR positions for {row['id']}")
            checked_duplicate_ocr += 1
        if 'verified_glyph' in candidate:
            detail = get_entry(row['id'])
            extraction = detail['machine_extraction']
            if (extraction['editorial_receipt']['verified_glyph'] != candidate['verified_glyph']
                    or [s['definition_original'] for s in detail['senses']]
                    != [s['text'] for s in candidate['senses']]):
                raise ValueError(f"Search detail lost the image-checked Genkai character for {row['id']}")
            checked_genkai_glyphs += 1
        if 'detached_definition' in candidate:
            detail = get_entry(row['id'])
            if (detail['machine_extraction']['editorial_receipt']['detached_definition'] != candidate['detached_definition']
                    or [s['definition_original'] for s in detail['senses']]
                    != [s['text'] for s in candidate['senses']]):
                raise ValueError(f"Search detail lost the independently boxed definition for {row['id']}")
            checked_detached_definitions += 1
        if 'frame_review' in candidate:
            detail = get_entry(row['id'])
            evidence = detail['machine_extraction']
            if (detail['headword'] != candidate['headword']
                    or evidence['editorial_receipt']['frame_review'] != candidate['frame_review']
                    or evidence['red_mark'] != candidate['marker_bbox']):
                raise ValueError(f"Search detail lost the independently reviewed Setsuyo frame for {row['id']}")
            checked_independent_frames += 1
        if 'adjudication' in candidate:
            detail = get_entry(row['id'])
            extraction = detail['machine_extraction']
            if (extraction['editorial_receipt']['adjudication'] != candidate['adjudication']
                    or bool(detail['senses']) != has_setsuyo_definition):
                raise ValueError(f"Search detail lost the Setsuyo adjudication for {row['id']}")
            checked_setsuyo_adjudications += 1
            if exemplar := candidate.get('abbreviation_exemplar'):
                fields = {f['name']: f['values'] for f in extraction['fields']}
                origin = source('setsuyo')
                literal = candidate['headword_citation']
                if (detail['original_text'] != literal['raw_text']
                        or fields.get('headword') != [dict(text=literal['raw_text'], citations=public_citations(
                            [literal], origin))]
                        or fields.get('printed_context') != [dict(text=exemplar['raw_text'], citations=public_citations(
                            [exemplar], origin))]):
                    raise ValueError(f"Search detail lost the original abbreviated Setsuyo heading for {row['id']}")
            if 'reading_citation' in candidate:
                reading = [v for f in extraction['fields'] if f['name'] == 'reading' for v in f['values']]
                citations = public_citations([candidate['reading_citation']], source('setsuyo'))
                if (detail['reading'] != candidate['reading']
                        or reading != [dict(text=candidate['reading'], citations=citations)]):
                    raise ValueError(f"Search detail lost the Setsuyo original reading for {row['id']}")
                groups[pid, candidate['reading']].add(row['id'])
                checked_setsuyo_readings += 1
        if supplement := candidate.get('reading_supplement'):
            detail = get_entry(row['id'])
            extraction = detail['machine_extraction']
            value = supplement['audit']['reading']['quote']
            citations = public_citations([supplement['citation']], source('setsuyo'))
            fields = [v for f in extraction['fields'] if f['name'] == 'reading' for v in f['values']]
            if (detail['reading'] != value or extraction['editorial_receipt']['reading_supplement'] != supplement['audit']
                    or fields != [dict(text=value, citations=citations)]):
                raise ValueError(f"Search detail lost the enriched Setsuyo reading for {row['id']}")
            groups[pid, value].add(row['id'])
            checked_setsuyo_readings += 1
            checked_setsuyo_reading_supplements += 1
        if note_proof:
            detail = get_entry(row['id'])
            extraction = detail['machine_extraction']
            pin = note_proof['audit']
            text, kind = pin['text'], pin['kind']
            source_citations = public_citations(setsuyo_note_segments(note_proof), source('setsuyo'))
            values = [v for f in extraction['fields'] if f['name'] == kind for v in f['values']]
            if (extraction['editorial_receipt']['note_supplement'] != pin
                    or values != [dict(text=text, citations=source_citations)]):
                raise ValueError(f"Search detail lost a Setsuyo note or its source for {row['id']}")
            if has_setsuyo_definition:
                sense, = detail['senses']
                if (sense['definition_original'] != text or sense['definition_modern']
                        or sense['citations'] != source_citations or extraction['definition_status'] != 'extracted'):
                    raise ValueError(f"Search detail lost the original Setsuyo definition for {row['id']}")
                results = call('search_senses', q=text, page_size=100, page_offset=0, source_ids=[pid])
                if not any(r['id'] == row['id'] and r['sense_id'] == sense['id'] for r in results):
                    raise ValueError(f"Original Setsuyo definition is missing from sense search for {row['id']}")
                checked_setsuyo_definition_supplements += 1
            else:
                if detail['senses'] or extraction['definition_status'] != 'not_extracted':
                    raise ValueError(f"Setsuyo annotation was assigned an unattested definition for {row['id']}")
                checked_setsuyo_annotation_supplements += 1
            groups[pid, text].add(row['id'])
        if 'relocated_definition' in candidate:
            detail = get_entry(row['id'])
            relocation = candidate['relocated_definition']
            if (detail['machine_extraction']['editorial_receipt']['relocated_definition'] != relocation
                    or {c['page'] for sense in detail['senses'] for c in sense['citations']} != {relocation['page']}):
                raise ValueError(f"Search detail uses the wrong Genkai scan for {row['id']}")
            checked_relocated_definitions += 1
        if 'scan_transcription_heading' in candidate:
            detail = get_entry(row['id'])
            extraction = detail['machine_extraction']
            origin = source('genkai')
            verified = {f['name']: f['values'] for f in extraction['fields']}
            if (extraction['editorial_receipt']['scan_transcription_heading']
                    != public_citations(candidate['scan_transcription_heading'], origin)
                    or detail['reading'] != candidate['reading']
                    or (candidate['headword'] and detail['headword'] != headings[0])):
                raise ValueError(f"Search detail lost the Genkai image-verified heading for {row['id']}")
            for name, candidate_name in (('definition', 'senses'), ('variants', 'variants'),
                                         ('printed_context', 'printed_context')):
                expected = [dict(text=value['text'], citations=public_citations(value['source_segments'], origin))
                            for value in candidate.get(candidate_name, [])]
                if verified.get(name, []) != expected:
                    raise ValueError(f"Search detail lost a Genkai image transcription field for {row['id']}")
            for variant in candidate.get('variants', []):
                groups[pid, variant['text']].add(row['id'])
            if amendment := candidate.get('citation_frame_amendment'):
                if (extraction['editorial_receipt'].get('citation_frame_amendment') != amendment
                        or extraction['citations'] != public_citations(intervals(candidate), origin)
                        or [sense['citations'] for sense in detail['senses']]
                        != [value['citations'] for value in verified['definition']]):
                    raise ValueError(f"Search detail lost the amended Genkai citation frames for {row['id']}")
            checked_scan_transcriptions += 1
        cited_pages = sorted({s['page'] for s in intervals(candidate)})
        if len(cited_pages) > 1:
            detail = get_entry(row['id'])
            senses = [dict(text=s['definition_original'], parts=[(c['page'], c['quote']) for c in s['citations']])
                      for s in detail['senses']]
            expected = [dict(text=s['text'], parts=[(p['page'], p['raw_text']) for p in s['source_segments']])
                        for s in candidate['senses']]
            if senses != expected:
                raise ValueError(f"Search detail lost a cited scan for {row['id']}")
            variants = [v['text'] for v in candidate.get('variants', [])]
            for word in variants:
                groups[pid, word].add(row['id'])
            cross_page.append(dict(entry_id=row['id'], pages=cited_pages, variants=variants))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(partial(find_entries, call), groups.items()))
    failures = [dict(source=pid, query=word, ids=ids) for pid, word, ids in results if ids]
    missing = {identifier for row in failures for identifier in row['ids']}
    registered_missing = missing & {row['id'] for row in rows}
    return dict(status='missing_search_results' if failures else 'passed', anonymous=True,
                scope='changes' if since else 'full', plan_sha256=release['plan_sha256'],
                previous_plan_sha256=since[1]['plan_sha256'] if since else None,
                total_entries=len(registered_ids), queries=len(groups), expected_entries=len(rows), found_entries=len(rows) - len(registered_missing),
                failures=failures, cross_page=cross_page, checked_image_corrections=checked_image_corrections,
                checked_red_mark_headings=checked_red_mark_headings, checked_named_references=checked_named_references,
                checked_printed_references=checked_printed_references,
                checked_search_variants=checked_search_variants, checked_printed_context=checked_printed_context,
                checked_legacy_redirects=checked_legacy_redirects,
                checked_corrected_legacy_redirects=checked_corrected_legacy_redirects,
                checked_corrected_legacy_peers=checked_corrected_legacy_peers,
                checked_transferred_legacy_senses=checked_transferred_legacy_senses,
                checked_partition_redirects=checked_partition_redirects, checked_partition_entries=checked_partition_entries,
                checked_indexed_predecessors=len(checked_indexed_predecessors),
                checked_indexed_following=checked_indexed_following,
                checked_duplicate_ocr=checked_duplicate_ocr,
                checked_genkai_glyphs=checked_genkai_glyphs,
                checked_detached_definitions=checked_detached_definitions,
                checked_scan_transcriptions=checked_scan_transcriptions,
                checked_independent_frames=checked_independent_frames,
                checked_setsuyo_adjudications=checked_setsuyo_adjudications,
                checked_setsuyo_readings=checked_setsuyo_readings,
                checked_setsuyo_reading_supplements=checked_setsuyo_reading_supplements,
                checked_setsuyo_definition_supplements=checked_setsuyo_definition_supplements,
                checked_setsuyo_annotation_supplements=checked_setsuyo_annotation_supplements,
                checked_relocated_definitions=checked_relocated_definitions,
                checked_withdrawals=len(withdrawn), checked_excluded_non_headwords=len(excluded))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('plan', type=Path)
    parser.add_argument('release', type=Path)
    parser.add_argument('--port', type=int, default=3000)
    parser.add_argument('--workers', type=int, default=6, choices=range(1, 7))
    parser.add_argument('--since', nargs=2, type=Path, metavar=('PLAN', 'RELEASE'),
                        help='Check only changes since a previously checked plan and its DB receipt')
    args = parser.parse_args()
    since = (args.since[0].read_bytes(), json.loads(args.since[1].read_bytes())) if args.since else None
    report = check(partial(rpc, args.port), args.plan.read_bytes(), json.loads(args.release.read_bytes()), args.workers, since=since)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if report['failures']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
