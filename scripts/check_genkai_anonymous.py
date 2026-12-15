"""Replay anonymous dictionary lookups for a Genkai section and its incoming continuation."""
import argparse
import base64
import json
import subprocess
from collections import defaultdict
from pathlib import Path

from kokusho_etl.genkai_drafts import append_continuation, apply_margin_receipts, image_drafts, inflections
from kokusho_etl.genkai_scans import next_spread, previous_spread

EVIDENCE = Path('docs/evidence')
ROLE = 'kokusho_anon'


def read(path):
    return json.loads(path.read_bytes())


def query(ids, words):
    # Only the encoded JSON is interpolated into psql input, never dictionary text.
    payload = json.dumps(dict(ids=sorted(ids), words=sorted(words))).encode()
    encoded = base64.b64encode(payload).decode('ascii')
    sql = f"""
    BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;
    SET LOCAL ROLE {ROLE};
    WITH input AS (SELECT convert_from(decode('{encoded}', 'base64'), 'UTF8')::jsonb AS args),
    details AS MATERIALIZED (
        SELECT id, api.get_entry(id) AS item
        FROM input, jsonb_array_elements_text(args->'ids') AS ids(id)
    ), lookups AS MATERIALIZED (
        SELECT word, api.lookup_word(word,20)->'candidates' AS hits
        FROM input, jsonb_array_elements_text(args->'words') AS words(word)
    )
    SELECT jsonb_build_object('role',current_user,
        'entries',(SELECT jsonb_object_agg(id,jsonb_build_object(
            'id',item->>'id','senses',item->'senses')) FROM details),
        'hits',(SELECT jsonb_object_agg(word,(
            SELECT jsonb_object_agg(c->>'entry_id', c#>>'{{senses,0,definition}}')
            FROM jsonb_array_elements(hits) c)) FROM lookups));
    ROLLBACK;
    """
    return execute_anon(sql)


def execute_anon(sql):
    result = subprocess.run(
        ['./scripts/compose', 'exec', '-T', 'db', 'psql', '-X', '-qAt',
         '-v', 'ON_ERROR_STOP=1', '-U', 'postgres', '-d', 'kokusho'],
        input=sql, capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(result.stderr)
    data = json.loads(result.stdout)
    if data['role'] != ROLE:
        raise ValueError('Wrong lookup role')
    return data


def check_joined_forms():
    """Keep top-20 word and top-5 in-text ranks distinct for homophones."""
    from kokusho_etl.genkai_joined_forms import published_forms
    forms = published_forms()
    pairs = [(entry, f['text']) for entry, item in forms.items() for f in item['forms']]
    if not pairs:
        raise ValueError('No joined forms')
    return form_ranks(pairs)


def form_ranks(pairs):
    """Compare exact IDs and meanings, including homophones of the same form."""
    encoded = base64.b64encode(json.dumps(pairs).encode()).decode('ascii')
    result = execute_anon(f"""
        BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;
        SET LOCAL ROLE {ROLE};
        WITH keys AS (SELECT p->>0 id, p->>1 word FROM jsonb_array_elements(
            convert_from(decode('{encoded}', 'base64'), 'UTF8')::jsonb) p),
        hits AS MATERIALIZED (SELECT id, word,
            api.lookup_word(word,20)->'candidates' AS candidates,
            api.lookup_text('「'||word||'」',5)->'matches' AS matches,
            api.get_entry(id)#>>'{{senses,0,definition_modern}}' AS meaning FROM keys)
        SELECT jsonb_build_object('role',current_user,'checks',jsonb_agg(jsonb_build_object(
            'id',id, 'word',word,
            'word_rank',(SELECT n FROM jsonb_array_elements(candidates) WITH ORDINALITY AS c(x,n)
                         WHERE x->>'entry_id'=id AND x#>>'{{senses,0,definition}}'=meaning),
            'text_rank',(SELECT n FROM jsonb_array_elements(matches) m,
                         jsonb_array_elements(m->'candidates') WITH ORDINALITY AS c(x,n)
                         WHERE m->>'surface'=word AND (m->>'start')::int=1
                         AND (m->>'end')::int=1+char_length(word)
                         AND x->>'entry_id'=id AND x#>>'{{senses,0,definition}}'=meaning))
            ORDER BY id,word COLLATE "C")) FROM hits;
        ROLLBACK;
    """)
    if result['role'] != ROLE or sorted((c['id'], c['word']) for c in result['checks']) != sorted(pairs):
        raise ValueError('Missing anonymous search checks')
    return result


def published_section(n):
    """Also verify corrections published separately at the end of a scan."""
    path = EVIDENCE / f'genkai-{n}-section.json'
    ledger = read(path)
    pub = ledger['publication']
    initial = [r['entry_id'] for r in ledger['rows'] if r['status'] == 'provisional']
    if (not pub['database_written'] or pub['status'] != 'published'
            or pub['run_id'] != ledger['run_id'] or len(initial) != ledger['summary']['published']
            or sorted(pub['entry_ids']) != sorted(initial)):
        raise ValueError(f'Incomplete section {n}')
    redirects = dict(pub['redirects'])
    if apply_margin_receipts(path, ledger):
        for row in ledger['rows']:
            if 'prior_hold' not in row:
                continue
            previous, = row['prior_hold']['existing_ids']
            if previous in redirects:
                raise ValueError(f'Conflicting margin correction on {n}')
            if previous != row['entry_id']:
                redirects[previous] = row['entry_id']
    return ledger, redirects


def section_form_ranks(n, expected):
    ledger, _ = published_section(n)
    source = image_drafts(n)['entries']
    pairs = [(row['entry_id'], form['text'])
             for row in ledger['rows'] if row['status'] == 'provisional'
             for form in inflections(source[row['index_id']], row['index_reading'], {})]
    if not pairs or len(pairs) != expected or len(set(pairs)) != expected:
        raise ValueError('Missing or repeated section forms')
    result = form_ranks(pairs)
    checks = result['checks']
    if any(not c['word_rank'] for c in checks):
        raise ValueError('Missing inflection in lookup_word')
    return dict(**result, page=n, run_id=ledger['run_id'], word_limit=20, text_limit=5,
                word_hits=len(checks), text_hits=sum(bool(c['text_rank']) for c in checks),
                scope='Each inflection in Japanese quotation marks. Exact full span, entry ID and first meaning.')


def check_entry(data, entry, words, notes, sources):
    detail = data['entries'][entry]
    if detail['id'] != entry or not notes or not words:
        raise ValueError(f'Missing or redirected entry {entry}')
    for word in words:
        if (data['hits'][word] or {}).get(entry) != notes[0]['modern']:
            raise ValueError(f'Wrong or missing lookup {word} {entry}')
    for sense, note, segments in zip(detail['senses'], notes, sources, strict=True):
        if (not note['modern'] or sense['definition_modern'] != note['modern']
                or sense['modernization_status'] != 'ai_draft' or sense['review_status'] != 'provisional'
                or sense['definition_original'] != note['original'] or not segments
                or ''.join(s['raw_text'] for s in segments) != note['original']):
            raise ValueError(f'Changed sense or status {entry}')
        for citation, span in zip(sense['citations'], segments, strict=True):
            n = span['page']
            if (citation['page'] != n or citation['source_id'] != '992954'
                    or citation['quote'] != span['raw_text']
                    or citation['source_url'] != f'https://dl.ndl.go.jp/pid/992954/1/{n}'
                    or citation['canvas_id'] != f'https://dl.ndl.go.jp/api/iiif/992954/canvas/{n}'
                    or citation['span_start'] != span['char_start']
                    or citation['span_end'] != span['char_end']):
                raise ValueError(f'Changed citation {entry} on {n}')


def extended_sense(n, row, notes, segments, receipt):
    """Keep opening offsets from the spread and append only the verified final fragment."""
    from kokusho_etl.langextract.genkai_extension import binding
    draft, pin, snapshot = binding(next_spread(n))
    if (row['entry_id'] != pin['entry_id'] or row['record_sha256'] != pin['record_sha256']
            or draft['index_id'] != row['index_id'] or receipt['import_id'] != snapshot['id']):
        raise ValueError('Changed opening for extended entry')
    record, = snapshot['records']
    tail = record['fields']['definition'][-1]['source_segments'][-1]
    first, last = receipt['citations']
    if (tail['page'] != next_spread(n) or tail['raw_text'] != draft['original']
            or any((cite['span_start'], cite['span_end']) != (part['char_start'], part['char_end'])
                   for cite, part in ((first, segments[-1][0]), (last, tail)))):
        raise ValueError('Changed continuation offsets')
    original = dict(notes[-1], page=n, source_id='992954', url=f'https://dl.ndl.go.jp/pid/992954/1/{n}')
    updated = append_continuation([*notes[:-1], original], receipt, row['index_id'])
    if [s['original'] for s in updated] != [f['text'] for f in record['fields']['definition']]:
        raise ValueError('Changed joined definition')
    return updated, [*segments[:-1], [*segments[-1], tail]]


def check(n):
    ledger, redirects = published_section(n)
    section_redirects = len(redirects)
    source = image_drafts(n)
    rows = [row for row in ledger['rows'] if row['status'] == 'provisional']
    if not rows or len(rows) != ledger['summary']['published']:
        raise ValueError(f'Incomplete section {n}')
    raw = Path('data/processed/langextract') / ledger['run_id'] / 'entries.jsonl'
    with raw.open(encoding='utf-8') as f:
        records = {r['record_sha256']: r for r in map(json.loads, f)}
    words = defaultdict(dict)
    checks = {}
    extension = EVIDENCE / f'genkai-{next_spread(n)}-extension.json'
    receipt = read(extension) if extension.exists() else None
    for row in rows:
        key, entry = row['index_id'], row['entry_id']
        draft = source['entries'][key]
        if entry in checks or draft['quote'] != row['transcription']:
            raise ValueError(f'Duplicate ID or changed transcription {key}')
        reading = row['index_reading']
        queries = [reading] + [f['text'] for f in inflections(draft, reading, {})]
        for word in queries:
            words[word][key] = entry
        record = records[row['record_sha256']]
        segments = [f['source_segments'] for f in record['fields']['definition']]
        if record['raw_text'] != draft['quote'] or any(
                len(group) != 1 or group[0]['page'] != n for group in segments):
            raise ValueError(f'Changed extraction {key}')
        notes = draft['senses']
        if receipt and row is rows[-1]:
            notes, segments = extended_sense(n, row, notes, segments, receipt)
        checks[entry] = (queries, notes, segments)
    reports = {}
    pair = f'{previous_spread(n)}-{n}'
    joined = EVIDENCE / f'genkai-{pair}-joined.json'
    if joined.exists():
        joint = read(joined)
        key = joint['joined']['index_id']
        draft = read(Path(f'data/editorial/genkai-joined-{pair}.json'))['entries'][key]
        entry = draft['entry_id']
        parts = joint['joined']['parts']
        if (not joint['publication']['database_written'] or joint['publication']['entry_ids'] != [entry]
                or draft['run_id'] != joint['run_id'] or draft['quote'] != ''.join(p['text'] for p in parts)
                or draft['record_sha256'] != joint['extraction']['record_sha256']):
            raise ValueError('Joined entry changed')
        words[draft['reading']][key] = entry
        segments = [f['source_segments'] for f in joint['extraction']['fields']['definition']]
        redirects.update(joint['publication'].get('redirects', {}))
    data = query(set(redirects) | {i for group in words.values() for i in group.values()}, words)
    if joined.exists():
        check_entry(data, entry, [draft['reading']], draft['senses'], segments)
        reports[f'genkai-{pair}-lookup'] = dict(role=ROLE, pages=[p['page'] for p in parts], checks=[
            dict(urls=[p['source_url'] for p in parts], run_id=joint['run_id'], reading=draft['reading'],
                 entry_id=entry, verified=True, lookup_ok=True,
                 sense_pages=[[s['page'] for s in group] for group in segments])])
    for old, target in redirects.items():
        if data['entries'][old]['id'] != target:
            raise ValueError(f'Wrong redirect {old}')
    for entry, args in checks.items():
        check_entry(data, entry, *args)
    total = sum(len(q) for q, _, _ in checks.values())
    senses = sum(len(notes) for _, notes, _ in checks.values())
    if senses != ledger['summary']['published_senses']:
        raise ValueError('Published sense count mismatch')
    reports[f'genkai-{n}-lookup'] = dict(
        role=ROLE, pages=[n], entries=len(checks), forms=total-len(checks), senses=senses,
        queries=total, verified=total, lookup_ok=total, outside=None, failures=[],
        verified_redirects=section_redirects, runs=[ledger['run_id']],
        scope='Single-scan readings and inflections in lookup_word top 20. Checked get_entry drafts, original senses, NDL links, canvases and offsets.')
    reports[f'genkai-{n}-readings'] = dict(role=ROLE, function='lookup_word', limit=20,
        checks=[dict(query=w, matched=matches) for w, matches in words.items()])
    return reports


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('page', type=int)
    parser.add_argument('--text-forms', action='store_true', help='Also check inflections in lookup_text')
    parser.add_argument('--save', action='store_true', help='Write new verification receipts')
    args = parser.parse_args()
    reports = check(args.page)
    if args.text_forms:
        result = section_form_ranks(args.page, reports[f'genkai-{args.page}-lookup']['forms'])
        reports[f'genkai-{args.page}-form-ranks'] = result
        print(json.dumps({k: v for k, v in result.items() if k != 'checks'}))
    if args.save:
        for name, obj in reports.items():
            path = EVIDENCE / f'{name}.json'
            if path.exists() and read(path) != obj:
                raise ValueError(f'Receipt already exists with different content: {path}')
        for name, obj in reports.items():
            path = EVIDENCE / f'{name}.json'
            if not path.exists():
                with path.open('x', encoding='utf-8') as f:
                    json.dump(obj, f, ensure_ascii=False, indent=2)
                    f.write('\n')
    print(json.dumps(reports[f'genkai-{args.page}-lookup']))
