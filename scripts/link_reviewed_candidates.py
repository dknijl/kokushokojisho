"""Link fully covered OCR candidates to their image-reviewed publication."""

from collections import defaultdict


def published_characters(detail, source):
    positions = defaultdict(set)
    extraction = detail['machine_extraction']
    citations = [
        citation
        for field in extraction['fields']
        for value in field['values']
        for citation in value['citations']
    ]
    citations.extend(citation for sense in detail['senses'] for citation in sense['citations'])
    for citation in citations:
        if citation['source_id'] != source:
            continue
        ranges = citation.get('ocr_ranges')
        if not ranges and citation.get('evidence_kind') == 'ndl_ocr':
            ranges = [dict(char_start=citation['span_start'], char_end=citation['span_end'],
                           raw_text=citation['quote'])]
        for span in ranges or ():
            start, end, text = span['char_start'], span['char_end'], span['raw_text']
            if 0 <= start < end and end - start == len(text):
                for offset, char in enumerate(text, start):
                    positions[citation['page'], offset].add(char)
    return positions


def covers_candidate(candidate, detail):
    if (candidate['extraction_id'] != detail['extraction_id']
            or candidate['machine_headword'] != detail['headword']
            or (candidate['machine_reading'] and candidate['machine_reading'] != detail['reading'])
            or not candidate['citations']):
        return False
    positions = published_characters(detail, candidate['source_id'])
    for citation in candidate['citations']:
        start, end, text = citation['start'], citation['end'], citation['quote']
        if not 0 <= start < end or end - start != len(text):
            return False
        if any(positions.get((citation['page'], offset)) != {char}
               for offset, char in enumerate(text, start)):
            return False
    return True


def link_candidates(conn, source_entries):
    """Resolve candidate links in the publication transaction after writing details."""
    entries = {
        (source, detail['extraction_id']): detail
        for source, detail in source_entries
        if detail.get('extraction_id')
        and (detail.get('machine_extraction') or {}).get('engine') == 'editorial-registration'
    }
    if not entries:
        return []
    sources, keys = map(list, zip(*sorted(entries), strict=True))
    candidates = conn.execute('''
        SELECT c.source_id, c.extraction_id, c.machine_headword, c.machine_reading, c.citations
        FROM unnest(%s::text[], %s::text[]) wanted(source_id, extraction_id)
        JOIN ocr_candidate.entry c USING (source_id, extraction_id)
        WHERE c.promoted_entry_id IS NULL
        ORDER BY c.source_id, c.extraction_id
        FOR UPDATE OF c
    ''', (sources, keys)).fetchall()
    links = []
    for candidate in candidates:
        key = candidate['source_id'], candidate['extraction_id']
        detail = entries[key]
        if covers_candidate(candidate, detail):
            links.append((*key, detail['id']))
    if links:
        result = conn.execute('''
            UPDATE ocr_candidate.entry c SET promoted_entry_id = wanted.id
            FROM unnest(%s::text[], %s::text[], %s::text[]) wanted(source_id, extraction_id, id)
            WHERE c.source_id = wanted.source_id AND c.extraction_id = wanted.extraction_id
              AND c.promoted_entry_id IS NULL
        ''', tuple(map(list, zip(*links, strict=True))))
        if result.rowcount != len(links):
            raise ValueError('OCR candidate links changed concurrently')
    return links
