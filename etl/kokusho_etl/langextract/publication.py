"""Publish exact LX evidence without replacing existing editorial explanations."""
import copy
import json
import re
from collections import defaultdict
from pathlib import Path
from psycopg.types.json import Jsonb
from ..database import connect
from ..storage import canonical, digest


def public_citations(segments, source):
    return [{'id': str(i), 'source_id': s['source_id'], 'title': source['title'],
             'edition_label': source['edition_label'], 'volume': s['volume'], 'page': s['page'],
             'quote': s['raw_text'], 'span_start': s['char_start'], 'span_end': s['char_end'],
             'offset_unit': 'unicode_codepoint', 'evidence_kind': s.get('evidence_kind','ndl_ocr'),
             **({'ocr_ranges':s['ocr_ranges']} if 'ocr_ranges' in s else {}),
             'source_url': s['source_url'], 'canvas_id': s['iiif_canvas_id'],
             'iiif_manifest_url': source['iiif_manifest_url'], 'bbox': s['image_region'],
             'rights': {'label': source['rights'], 'url': source['rights_url']}}
            for i, s in enumerate(segments, 1)]


def extraction_metadata(record, snapshot):
    source = snapshot['pages'][0]['source']; p = snapshot['parameters']
    return {**({'image_reference':record['image_reference']} if 'image_reference' in record else {}),
            **({'print_reference':record['print_reference']} if 'print_reference' in record else {}),
            'source_entry_key': record['source_entry_key'], 'record_sha256': record['record_sha256'],
            'run_id': p['run_id'], 'import_id': snapshot['id'], 'engine': 'LangExtract',
            'engine_version': p['langextract_version'], 'provider': p['settings']['provider'],
            'model': p['settings']['model'], 'model_versions': p['statistics']['model_versions'],
            'prompt_version': p['profile']['version'], 'review_status': 'provisional',
            'definition_status': 'extracted' if record['fields'].get('definition') else 'not_extracted',
            'raw_text': record['raw_text'], 'citations': public_citations(record['source_segments'], source),
            'fields': [{'name': name, 'values': [{'text': value['text'], 'citations': public_citations(value['source_segments'], source)}
                                               for value in values]} for name, values in record['fields'].items()],
            'input_hashes': [{'page': page['page'], 'sha256': page['input_sha256']}
                            for page in snapshot['pages'] if page['page'] in {s['page'] for s in record['source_segments']}]}


def reading_key(value, dictionary):
    """Printed kana separators are search-only; retain long vowels and OCR letters."""
    if dictionary in {'jirin', 'genkai'} and value and re.fullmatch(r'[ぁ-ゖゝゞーァ-ヺヽヾ]+(?:[-－・·][ぁ-ゖゝゞーァ-ヺヽヾ]+)+', value):
        return re.sub('[-－・·]', '', value)
    return value


def record_forms(record, dictionary):
    forms = [{'text': field['text'], 'type': kind}
            for name, kind in [('headword', 'headword'), ('reading', 'reading'), ('historical_reading', 'historical_kana'),
                               ('variants', 'variant'), ('onyomi', 'onyomi'), ('kunyomi', 'kunyomi')]
            for field in record['fields'].get(name, [])]
    for name in ('reading', 'historical_reading'):
        for field in record['fields'].get(name, []):
            normalized = reading_key(field['text'], dictionary)
            if normalized != field['text']:
                forms.append({'text': normalized, 'type': 'reading', 'derivation': {
                    'kind': 'printed_kana_separators_removed', 'original': field['text'],
                    'source_segments': field['source_segments']}})
    return forms


def extracted_senses(record, source):
    return [{'id': str(i), 'source_label': None, 'definition_original': value['text'],
             'definition_modern': '', 'ocr_status': 'uncorrected', 'review_status': 'provisional',
             'extraction_status': 'machine_extracted', 'modernization_status': 'not_created',
             'citations': public_citations(value['source_segments'], source)}
            for i, value in enumerate(record['fields'].get('definition', []), 1)]


def public_detail(record, snapshot, base=None):
    """Add individual fields; existing senses, modern glosses and IDs survive."""
    source = snapshot['pages'][0]['source']; fields = record['fields']
    identifier = str(int(digest(record['source_entry_key'].encode())[:15], 16))
    detail = copy.deepcopy(base) if base else {
        'id': identifier, 'headword': fields['headword'][0]['text'],
        'reading': next(iter(fields.get('reading', []) or fields.get('historical_reading', [])), {}).get('text'),
        'part_of_speech': next(iter(fields.get('part_of_speech', [])), {}).get('text'),
        'original_text': record['raw_text'], 'extraction_id': record['source_entry_key'],
        'artifact_id': snapshot['id'], 'publication_status': 'provisional', 'forms': [], 'examples': [],
        'senses': extracted_senses(record, source)}
    # Keep the earlier provenance on an identical replay from another model.
    detail.setdefault('machine_extraction', extraction_metadata(record, snapshot))
    for form in record_forms(record, snapshot['parameters']['profile']['dictionary']):
        if not any(f['text'] == form['text'] and f['type'] == form['type'] for f in detail['forms']):
            detail['forms'].append(form)
    for i, value in enumerate(fields.get('examples', []), 1):
        citations = public_citations(value['source_segments'], source)
        if any(x['quote'] == value['text'] and x['source_url'] == citations[0]['source_url'] for x in detail['examples']): continue
        example_id = str(int(digest((record['source_entry_key'] + ':example:' + str(i)).encode())[:15], 16))
        detail['examples'].append({'id': example_id, 'lexeme_id': detail['id'], 'sense_id': None,
                                  'quote': value['text'], 'source_url': citations[0]['source_url'],
                                  'citations': citations, 'review_status': 'provisional'})
    return detail


def entry_citations(detail):
    return ([c for sense in detail.get('senses', []) for c in sense['citations']] +
            detail.get('machine_extraction', {}).get('citations', []) +
            detail.get('headword_index', {}).get('citations', []) +
            detail.get('source_transcription', {}).get('citations', []))


def identical_ocr_entry(detail, record, page_texts):
    if detail.get('original_text') == record['raw_text']:
        return True
    if 'print_reference' not in record or len(record['source_segments']) != 1:
        return False
    span, = record['source_segments']
    page = page_texts[span['page']]
    ranges = [(r['char_start'],r['char_end']) for r in span['ocr_ranges']]
    citations = entry_citations(detail)
    if not ranges or len(ranges) != len(citations):
        return False
    # Some legacy quotations inserted LF between OCR boxes. Only those
    # exact boundaries may differ. The legacy text is never rewritten.
    offsets = {0}
    old = detail.get('original_text','')
    for (a,b),c in zip(ranges,citations,strict=True):
        line = page[a:b]
        if (c['source_id'] != span['source_id'] or c['page'] != span['page']
                or (c.get('span_start'),c.get('span_end'),c.get('quote')) != (a,b,line)):
            return False
        offsets = {i+len(part) for i in offsets for part in ([line,'\n'+line] if i else [line])
                   if old.startswith(part,i)}
    return len(old) in offsets and ''.join(page[a:b] for a,b in ranges)==record['raw_text']


def publication_plan(records, existing, snapshot, index_catalog=None):
    """Bind only exact prior records; quarantine overlap and ambiguous identity."""
    if snapshot['parameters']['profile'].get('continuation'):
        from .genkai_continuation import plan_joined
        return plan_joined(records,existing,snapshot,index_catalog)
    if snapshot['parameters']['profile']['dictionary'] == 'genkai' or snapshot['parameters']['profile'].get('structured_index'):
        if index_catalog is not None:
            from .genkai_binding import publication_plan as plan_index
            from ..genkai_drafts import add_drafts
            items, errors = plan_index(records, existing, snapshot, index_catalog)
            if len(snapshot['pages']) == 1 and 'lineage' in snapshot['pages'][0]:
                add_drafts(items, snapshot['pages'][0])
            return items, errors
        return [], [{'source_entry_key': r['source_entry_key'],
                     'reason': 'structured_index_alignment_required'} for r in records]
    from .image_binding import audit_for, apply_audit
    audit = audit_for(snapshot)
    changed = set()
    if audit:
        existing, changed = apply_audit(records,existing,snapshot,audit)
    page_texts = {p['page']: p.get('printed_layout',p.get('lineage',{})).get('ocr',p['raw_text']) for p in snapshot['pages']}
    pid = snapshot['pages'][0]['source_id']; by_page = defaultdict(dict)
    dictionary = snapshot['parameters']['profile']['dictionary']
    for detail in existing:
        for c in entry_citations(detail):
            if c['source_id'] == pid and c['page'] in page_texts: by_page[c['page']][detail['id']] = detail
    accepted = []; errors = []; targets = defaultdict(list)
    for record in records:
        nearby = {k: d for s in record['source_segments'] for k, d in by_page[s['page']].items()}
        headword = record['fields']['headword'][0]['text']
        reading = next(iter(record['fields'].get('reading', []) or record['fields'].get('historical_reading', [])), {}).get('text')
        exact = []; overlaps = set()
        for detail in nearby.values():
            prior = detail.get('machine_extraction')
            if prior and prior['source_entry_key'] == record['source_entry_key']:
                if prior['record_sha256'] == record['record_sha256']: exact.append(detail)
                else: overlaps.add(detail['id'])
                continue
            intersects = ocr_intersects(detail, record, page_texts, pid)
            same_word = detail['headword'] == headword and reading_key(detail.get('reading'), dictionary) == reading_key(reading, dictionary)
            if (intersects and same_word and identical_ocr_entry(detail,record,page_texts) and
                    not prior and not any(k in detail for k in ('transcription', 'source_transcription', 'headword_index'))):
                exact.append(detail)
            elif intersects or same_word:
                overlaps.add(detail['id'])
        if len(exact) > 1 or overlaps:
            errors.append({'source_entry_key': record['source_entry_key'], 'reason': 'existing_publication_conflict',
                           'existing_ids': sorted(overlaps | {d['id'] for d in exact})})
            continue
        detail = public_detail(record, snapshot, exact[0] if exact else None)
        accepted.append({'record': record, 'detail': detail, 'bound': bool(exact)})
        if detail['id'] in changed:
            accepted[-1].update(added_senses=True, image_correction=True)
        targets[detail['id']].append(record['source_entry_key'])
    duplicate_targets = {key for key, values in targets.items() if len(values) > 1}
    for item in accepted:
        if item['detail']['id'] in duplicate_targets:
            errors.append({'source_entry_key': item['record']['source_entry_key'], 'reason': 'ambiguous_publication_binding',
                           'existing_ids': [item['detail']['id']]})
    if audit and errors:
        raise ValueError('Conflicting entry in image correction group')
    return [item for item in accepted if item['detail']['id'] not in duplicate_targets], errors


def ocr_intersects(detail, record, page_texts, pid):
    for cite in entry_citations(detail):
        raw = page_texts.get(cite['page']); a, b = cite.get('span_start'), cite.get('span_end')
        if cite.get('evidence_kind') in {'published_headword_index', 'published_transcription'}: continue
        if cite['source_id'] != pid or raw is None: continue
        if cite.get('evidence_kind') == 'image_transcription_unreviewed':
            ranges = cite.get('ocr_ranges', [])
        elif cite.get('evidence_kind') == 'ndl_ocr_reordered':
            ranges = cite['ocr_ranges']
        elif type(a) is int and type(b) is int and raw[a:b] == cite.get('quote'):
            ranges = [{'char_start':a,'char_end':b}]
        else:
            continue
        for s in record['source_segments']:
            if s['page'] != cite['page']: continue
            if s.get('evidence_kind')=='image_transcription_unreviewed' and not s.get('ocr_ranges'):
                continue
            if any(x['char_start'] < y['char_end'] and y['char_start'] < x['char_end']
                   for x in s.get('ocr_ranges',[s]) for y in ranges):
                return True
    return False


def write_publication(conn, items, snapshot, *, supplement_fields=False):
    """Atomically publish details/search/forms/examples, retaining prior context."""
    conn.execute('CREATE TEMP TABLE lx_public(id bigint,detail jsonb,forms text[],search_text text,summary text,lookup_forms jsonb,replace_summary boolean) ON COMMIT DROP')
    with conn.cursor().copy('COPY lx_public FROM STDIN') as copy:
        for item in items:
            detail = item['detail']; forms = list(dict.fromkeys(f['text'] for f in detail['forms']))
            texts = [detail['headword'], detail.get('reading') or '', detail.get('original_text', '')] + forms
            texts += [s[k] for s in detail['senses'] for k in ('definition_original', 'definition_modern')]
            texts += [v['text'] for values in item['record']['fields'].values() for v in values]
            summary = next((s['definition_modern'] or s['definition_original'] for s in detail['senses']), '語義は未抽出。原文・読み・出典を確認できます。')[:240]
            copy.write_row((int(detail['id']), Jsonb(detail), forms, '\n'.join(texts), summary,
                            Jsonb(record_forms(item['record'], snapshot['parameters']['profile']['dictionary']) + item.get('inflections', [])), item.get('added_senses', False)))
    if conn.execute('''SELECT 1 FROM lx_public s JOIN published.entry_details d ON d.lexeme_id=s.id
      WHERE d.detail->>'extraction_id' IS DISTINCT FROM s.detail->>'extraction_id' LIMIT 1''').fetchone():
        raise ValueError('Public entry identity collision')
    for item in items:
        if 'index_heading_correction' in item:
            # An unframed kana heading was indexed as the entire gloss.
            # Keep its immutable source record and correct the display and
            # exact-match surface together inside the publication transaction.
            detail = item['detail']
            prior = item['index_heading_correction']
            updated = conn.execute('''UPDATE published.lookup_forms SET surface=%s,match_key=published.word_key(%s)
                WHERE lexeme_id=%s AND surface=%s AND form_type='headword' AND conjugation IS NULL
                AND provenance=%s''', (detail['headword'],detail['headword'],int(detail['id']),prior,
                                        Jsonb({'artifact_id':detail['artifact_id']})))
            if updated.rowcount != 1:
                raise ValueError('Index lookup identity changed')
            updated = conn.execute('''UPDATE published.entry_documents d
                SET headword=s.detail->>'headword',search_text=s.search_text
                FROM lx_public s WHERE d.lexeme_id=s.id AND s.id=%s AND d.headword=%s''',
                (int(detail['id']),prior))
            if updated.rowcount != 1:
                raise ValueError('Index display heading changed')
            continue
        if not item.get('image_correction'):
            continue
        detail = item['detail']
        prior = detail['machine_extraction']['previous_ocr_headword']
        if prior != detail['headword']:
            supplement = 'supplement' in detail['machine_extraction']['image_correction']
            updated = conn.execute('''UPDATE published.lookup_forms SET surface=%s,match_key=published.word_key(%s)
              WHERE lexeme_id=%s AND surface=%s AND form_type='headword' AND conjugation IS NULL
              AND provenance->>'artifact_id'=%s AND CASE WHEN %s THEN provenance=%s
                ELSE provenance->>'entry_key'=%s END''',
              (detail['headword'],detail['headword'],int(detail['id']),prior,detail['artifact_id'],
               supplement,Jsonb({'artifact_id':detail['artifact_id']}),detail['extraction_id']))
            if updated.rowcount != 1:
                raise ValueError('Legacy lookup identity changed')
        conn.execute('''UPDATE published.entry_documents d SET headword=s.detail->>'headword',
          part_of_speech=s.detail->>'part_of_speech',search_text=s.search_text
          FROM lx_public s WHERE d.lexeme_id=s.id AND s.id=%s''',(int(detail['id']),))
    # For checked field supplements, keep the search metadata and text in
    # the same tuple update. Other importers retain existing editorial fields.
    metadata = ('''reading=EXCLUDED.reading, part_of_speech=EXCLUDED.part_of_speech,
                   sort_key=EXCLUDED.sort_key,''' if supplement_fields else '')
    documents = conn.execute(f'''INSERT INTO published.entry_documents(lexeme_id,headword,reading,part_of_speech,forms,summary,search_text,sort_key,source_count)
      SELECT id,detail->>'headword',detail->>'reading',detail->>'part_of_speech',forms,summary,search_text,
      coalesce(detail->>'reading',detail->>'headword'),1 FROM lx_public
      ON CONFLICT(lexeme_id) DO UPDATE SET forms=EXCLUDED.forms, {metadata}
      summary=CASE WHEN (SELECT s.replace_summary FROM lx_public s WHERE s.id=EXCLUDED.lexeme_id)
        THEN EXCLUDED.summary ELSE published.entry_documents.summary END,
      search_text=CASE WHEN (SELECT s.detail->'machine_extraction'->'image_correction' ?| array['misbinding','joined']
        FROM lx_public s WHERE s.id=EXCLUDED.lexeme_id) THEN EXCLUDED.search_text
        WHEN position(EXCLUDED.search_text in published.entry_documents.search_text)>0
        THEN published.entry_documents.search_text ELSE published.entry_documents.search_text||E'\n'||EXCLUDED.search_text END''')
    if supplement_fields and documents.rowcount != len(items):
        raise ValueError('Field supplements were not all indexed')
    conn.execute('INSERT INTO published.entry_details SELECT id,detail FROM lx_public ON CONFLICT(lexeme_id) DO UPDATE SET detail=EXCLUDED.detail')
    conn.execute('''INSERT INTO published.lookup_forms(lexeme_id,surface,match_key,form_type,conjugation,provenance)
      SELECT id,f->>'text',published.word_key(f->>'text'),f->>'type',f->>'conjugation',
      jsonb_build_object('import_id',%s::text,'source_key',detail->'machine_extraction'->>'source_entry_key','derivation',f->'derivation')
      FROM lx_public CROSS JOIN LATERAL jsonb_array_elements(lookup_forms) f
      WHERE char_length(f->>'text') BETWEEN 1 AND 32 ON CONFLICT DO NOTHING''', (snapshot['id'],))
    if conn.execute('''SELECT 1 FROM lx_public s CROSS JOIN LATERAL jsonb_array_elements(s.detail->'examples') e
      JOIN published.example_documents p ON p.example_id=(e->>'id')::bigint WHERE p.lexeme_id<>s.id OR p.quote<>e->>'quote' LIMIT 1''').fetchone():
        raise ValueError('Public example identity collision')
    conn.execute('''INSERT INTO published.example_documents(example_id,lexeme_id,quote,search_text,detail)
      SELECT (e->>'id')::bigint,id,e->>'quote',e->>'quote',e FROM lx_public
      CROSS JOIN LATERAL jsonb_array_elements(detail->'examples') e ON CONFLICT(example_id) DO NOTHING''')


def retain_redirect_holds(release, records):
    """An archived homonym can no longer veto its neighbour during replay.

    Keep this release's original hold. Only a separately previewed release
    may promote it. All former publications still undergo the normal checks.
    """
    redirects = release.get('redirects', {})
    former = set(release['entry_ids'])
    archived = {k for k, v in redirects.items() if v in former}
    decisions = {e['source_entry_key']: e for e in release.get('errors', [])
                 if e['reason'] == 'existing_publication_conflict'
                 and archived.intersection(e.get('existing_ids', []))}
    eligible, held = [], []
    for record in records:
        decision = decisions.get(record['source_entry_key'])
        if decision:
            held.append(decision)
        else:
            eligible.append(record)
    return eligible, held


def check_replay(previous,items,existing):
    """A later audited run may already have resolved an old publication hold."""
    former=set(previous['entry_ids'])
    if not former<={item['detail']['id'] for item in items}:
        raise ValueError('Publication replay conflicts with current records')
    holds={r['source_entry_key'] for r in previous.get('errors',[])
           if r['reason']=='existing_publication_conflict'}
    for item in items:
        key=item['detail']['id']
        if key in former:
            continue
        record=item['record']
        current=existing.get(key,{}).get('machine_extraction',{})
        if (record['source_entry_key'] not in holds or not current.get('index_binding')
                or current.get('record_sha256')!=record['record_sha256']
                or current.get('source_entry_key')!=record['source_entry_key']
                or existing[key]!=item['detail']):
            raise ValueError('Publication replay conflicts with current records')


def publication_fingerprint(report, items):
    """Pin public fields, holds and redirects, including split targets, under the DB lock."""
    decisions = {k:v for k,v in report.items() if k not in ('status','database_written')}
    return digest(canonical(dict(decisions=decisions, changes=[
        dict(detail=i['detail'], redirect=i.get('redirect')) for i in items])))


def cited_entries(conn, pid, pages):
    # Match migration 044's expression. Check both values on the same citation
    # after the index narrows the search to entries mentioning any target page.
    scope = Jsonb({'pid': pid, 'pages': pages})
    return conn.execute('''SELECT detail FROM published.entry_details
      WHERE (jsonb_path_query_array(detail,'$.senses[*].citations[*].page')
          || jsonb_path_query_array(detail,'$.machine_extraction.citations[*].page')
          || jsonb_path_query_array(detail,'$.headword_index.citations[*].page')
          || jsonb_path_query_array(detail,'$.source_transcription.citations[*].page')) @> ANY(%s::jsonb[])
        AND (jsonb_path_exists(detail,'$.senses[*].citations[*] ? (@.source_id == $pid && @.page == $pages[*])',%s)
          OR jsonb_path_exists(detail,'$.machine_extraction.citations[*] ? (@.source_id == $pid && @.page == $pages[*])',%s)
          OR jsonb_path_exists(detail,'$.headword_index.citations[*] ? (@.source_id == $pid && @.page == $pages[*])',%s)
          OR jsonb_path_exists(detail,'$.source_transcription.citations[*] ? (@.source_id == $pid && @.page == $pages[*])',%s))''',
        ([Jsonb([n]) for n in pages], scope, scope, scope, scope)).fetchall()


def publish_snapshot(snapshot, dry_run=False, expect_preview=None, *, split_review=None, margin_key=None):
    policy = json.loads(Path('data/editorial/publication-policy.json').read_bytes())
    if policy.get('mode') != 'provisional' or policy.get('authorized_by') != 'user':
        raise ValueError('Recorded provisional publication policy is required')
    source = snapshot['pages'][0]['source']; pid = source['external_id']; release_key = 'lx:' + snapshot['id']
    index_catalog = None
    if snapshot['parameters']['profile']['dictionary'] == 'genkai' or snapshot['parameters']['profile'].get('structured_index'):
        from .genkai_binding import load_catalog
        index_catalog = load_catalog(snapshot['parameters']['profile'])
    with connect(publisher=True) as conn:
        conn.execute('SELECT pg_advisory_xact_lock(724019)')
        if margin_key is not None:
            from .genkai_reconciliation import select_margin_record
            original=conn.execute('SELECT detail FROM published.provisional_releases WHERE source_id=%s',
                                  (release_key,)).fetchone()
            if split_review is not None or not original or not (dry_run or expect_preview):
                raise ValueError('Margin correction requires an original release and a checked preview')
            snapshot=select_margin_record(snapshot,original['detail'],margin_key)
            release_key='genkai-margin:'+margin_key
        if split_review is not None:
            from .genkai_split import select_held
            original = conn.execute('SELECT detail FROM published.provisional_releases WHERE source_id=%s',
                                    (release_key,)).fetchone()
            if not original or not (dry_run or expect_preview):
                raise ValueError('Indexed split requires a prior publication and checked preview')
            snapshot = select_held(snapshot, original['detail'], split_review)
            group, = split_review['misbindings']
            release_key = 'genkai-split:' + group['previous_id']
        staged = conn.execute('SELECT parameters FROM ingest.extraction_runs WHERE id=%s', (snapshot['id'],)).fetchone()
        if (staged and staged['parameters']['provenance'] != snapshot['parameters']) or (not staged and not dry_run):
            raise ValueError('Import this exact extraction snapshot before publication')
        ocr = conn.execute('SELECT artifact_sha256,detail FROM published.ocr_sources WHERE id=%s', (pid,)).fetchone()
        if not ocr or ocr['artifact_sha256'] != snapshot['batch']['files']['fulltext.json']['sha256']:
            raise ValueError('Public OCR source differs from the grounded extraction')
        # Before staging, separate_conflicts needs other keys on the same page.
        # Once staged, only the exact submitted keys can affect eligibility.
        submitted = [r['source_entry_key'] for r in snapshot['records']]
        canonical_records = conn.execute('''SELECT c.payload,c.review_status,l.status AS lexeme_status FROM dict.source_entries e
          JOIN ingest.candidates c ON c.id=e.candidate_id JOIN dict.editions d ON d.id=e.edition_id
          JOIN dict.lexemes l ON l.id=e.lexeme_id
          WHERE d.provider='ndl' AND d.external_id=%s AND e.source_entry_key LIKE 'lx:%%'
            AND (%s OR e.source_entry_key=ANY(%s))''', (pid, not staged, submitted)).fetchall()
        current = {r['payload']['source_entry_key']: r['payload']['record_sha256'] for r in canonical_records}
        eligible = [r for r in snapshot['records'] if current.get(r['source_entry_key']) == r['record_sha256']]
        if not staged:
            from .importer import snapshot_conflicts
            additions, unchanged, _ = snapshot_conflicts(snapshot, canonical_records)
            allowed = {r['source_entry_key'] for r in additions} | set(unchanged)
            eligible = [r for r in snapshot['records'] if r['source_entry_key'] in allowed]
        # The review importer shares this transaction lock. Rejected identical
        # facts cannot be laundered through a new model/run's pending copy.
        rejected = {(r['source_entry_key'], r['record_sha256']) for r in conn.execute('''
          SELECT source_entry_key,payload->>'record_sha256' AS record_sha256 FROM ingest.candidates
          WHERE review_status='rejected' AND source_entry_key=ANY(%s)''',
          (submitted,))}
        withdrawn = {r['payload']['source_entry_key'] for r in canonical_records if r['lexeme_status']=='withdrawn'}
        review_blocks = {}
        for record in snapshot['records']:
            key = record['source_entry_key']
            if key in withdrawn: review_blocks[key] = 'canonical_withdrawn'
            elif (key,record['record_sha256']) in rejected: review_blocks[key] = 'review_rejected'
        eligible = [r for r in eligible if r['source_entry_key'] not in review_blocks]
        eligible_keys = {r['source_entry_key'] for r in eligible}
        errors = [{'source_entry_key': r['source_entry_key'],
                   'reason': review_blocks.get(r['source_entry_key'],'canonical_conflict')}
                  for r in snapshot['records'] if r['source_entry_key'] not in eligible_keys]
        existing = cited_entries(conn, pid, [p['page'] for p in snapshot['pages']])
        previous = conn.execute('SELECT detail FROM published.provisional_releases WHERE source_id=%s', (release_key,)).fetchone()
        if previous:
            eligible, frozen = retain_redirect_holds(previous['detail'], eligible)
            errors.extend(frozen)
        items, conflicts = publication_plan(eligible, [r['detail'] for r in existing], snapshot, index_catalog)
        errors += conflicts
        if margin_key is not None:
            spec=snapshot['margin_review']
            pin=spec['checks'][margin_key]
            redirect = 'index_only_id' in pin
            if errors or len(items)!=1 or not items[0]['bound'] or ('redirect' in items[0]) != redirect:
                raise ValueError('Unresolved end-of-scan conflict')
            target=items[0]['detail']
            machine=target['machine_extraction']
            if (target['id']!=pin.get('index_only_id',pin['previous_id']) or target['headword_index']['entry_id']!=margin_key
                    or machine['record_sha256']!=pin['record_sha256'] or bool(machine.get('previous_ocr_senses'))==redirect
                    or (redirect and items[0]['redirect']['previous_id']!=pin['previous_id'])
                    or machine['image_correction']['audit_sha256']!=digest(canonical(spec))):
                raise ValueError('End-of-scan correction changed its destination')
        if split_review is not None:
            from .genkai_split import check_targets
            check_targets(items, errors, split_review)
        report = {'import_id': snapshot['id'], 'run_id': snapshot['parameters']['run_id'], 'entries': len(items),
                  'new_entries': sum(not item['bound'] for item in items), 'bound_entries': sum(item['bound'] for item in items),
                  'errors': errors, 'entry_ids': [item['detail']['id'] for item in items],
                  'status': 'publication_planned_only' if dry_run else 'published', 'review_status': 'provisional',
                  'database_written': not dry_run, 'model_called': False}
        if split_review is not None:
            report['split_sha256'] = digest(canonical(split_review))
        drafts = {i['detail']['id']: i['detail']['editorial_draft'] for i in items if 'editorial_draft' in i['detail']}
        if drafts:
            report['image_drafts'] = drafts
        redirects = {i['redirect']['previous_id']:i['detail']['id'] for i in items if 'redirect' in i}
        if redirects:
            report['redirects'] = redirects
        if dry_run or expect_preview is not None:
            report['preview_sha256'] = publication_fingerprint(report, items)
        if dry_run: return report
        if not items and errors:
            return {**report, 'status': 'publication_held', 'database_written': False}
        public={r['detail']['id']:r['detail'] for r in existing}
        if previous:
            check_replay(previous['detail'],items,public)
            if expect_preview is not None and previous['detail'].get('preview_sha256') != expect_preview:
                raise ValueError('Previous publication differs from the requested preview')
            return {**previous['detail'], 'replayed': True}
        if expect_preview is not None and report['preview_sha256'] != expect_preview:
            raise ValueError('Publication changed since preview. Recheck the plan before publishing.')
        changed=[i for i in items if public.get(i['detail']['id'])!=i['detail']]
        if changed:
            write_publication(conn,changed,snapshot)
        if redirects:
            from .genkai_reconciliation import move_legacy
            move_legacy(conn,items)
        previous_source = conn.execute('SELECT detail FROM published.sources WHERE id=%s', (int(pid),)).fetchone()
        card = previous_source['detail'] if previous_source else {**ocr['detail'], 'quality': None, 'entry_count': 0, 'modern_entry_count': 0}
        card = {**card, 'entry_count': card.get('entry_count', 0) + report['new_entries'] - len(redirects),
                'langextract_notice': '原文と文字位置を照合した未校正・未審査の機械抽出を含みます。原文にない情報は補っていません。'}
        if card['langextract_notice'] not in card['processing_notice']:
            card['processing_notice'] += ' ' + card['langextract_notice']
        if index_catalog:
            card['modern_entry_count'] = card.get('modern_entry_count', 0) + sum(
                'editorial_draft' in i['detail'] and 'editorial_draft' not in public.get(i['detail']['id'], {})
                and 'draft_transfer' not in i.get('redirect', {})
                for i in changed)
            counts = conn.execute("""SELECT count(*) AS indexed,
              count(*) FILTER(WHERE jsonb_array_length(detail->'senses')>0) AS linked,
              count(*) FILTER(WHERE detail->'machine_extraction'?'index_binding') AS machine
              FROM published.entry_details WHERE detail->'headword_index'->>'version'='202510'""").fetchone()
            card['unlinked_ocr_count'] = card['entry_count'] - counts['indexed']
            card.update(index_entry_count=counts['indexed'], index_linked_count=counts['linked'],
                        index_only_count=counts['indexed']-counts['linked'], langextract_bound_index_count=counts['machine'])
            card['processing_notice'] = (f"国語研の見出し索引 {counts['indexed']:,}件（CC BY 4.0）。"
                f"語義照合済み {counts['linked']:,}件、うちLangExtractの対応付け {counts['machine']:,}件。"
                "未照合のOCR項目も保持。OCR語義は未校正、現代語説明はAI説明案です。索引に語義は含まれません。 "
                + card['langextract_notice'])
        conn.execute('INSERT INTO published.sources VALUES(%s,%s) ON CONFLICT(id) DO UPDATE SET detail=EXCLUDED.detail', (int(pid), Jsonb(card)))
        conn.execute('INSERT INTO published.provisional_releases VALUES(%s,%s,%s)', (release_key, snapshot['id'], Jsonb(report)))
        versions = conn.execute('SELECT source_id,artifact_id FROM published.provisional_releases ORDER BY source_id').fetchall()
        conn.execute('''UPDATE published.release_info SET detail=detail||jsonb_build_object('version',%s::text,'published_at',now(),
          'entry_count',(SELECT count(*) FROM published.entry_details),
          'sense_count',(SELECT coalesce(sum(jsonb_array_length(detail->'senses')),0) FROM published.entry_details),
          'example_count',(SELECT count(*) FROM published.example_documents),
          'sources',(SELECT jsonb_agg(id::text) FROM published.sources)) WHERE singleton''', (digest(canonical(versions)),))
    return report
