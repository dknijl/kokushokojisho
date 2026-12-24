"""Compare the published thesaurus with the pinned CSV, including grouped rows."""
import json
from pathlib import Path

from check_kwrs import rpc
from kokusho_etl.database import connect
from kokusho_etl.wlsp import LICENSE, SOURCE_ID, entries, prepare, public_entry


def main():
    lock, text, report = prepare()
    identity = report['artifact_id']
    with connect() as conn:
        stored = conn.execute("""SELECT p.raw_text FROM ingest.pages p
            JOIN ingest.extraction_runs x USING(asset_id) WHERE x.id=%s""", (identity,)).fetchone()
        assert stored['raw_text'] == text
        with conn.cursor('staged_wlsp') as cursor:
            cursor.execute("""SELECT c.payload,e.original_text,e.headword_original,e.reading_original
                FROM ingest.candidates c JOIN dict.source_entries e ON e.candidate_id=c.id
                WHERE c.run_id=%s ORDER BY c.source_entry_key""", (identity,))
            for row, e in zip(cursor, entries(text), strict=True):
                assert row['payload'] == e and row['original_text'] == e['raw']
                assert row['headword_original'] == e['heading'] and row['reading_original'] == e['reading']
    expected_forms = 0
    with connect(publisher=True) as conn:
        with conn.cursor('published_wlsp') as cursor:
            cursor.execute("""SELECT d.detail,a.forms,a.search_text FROM published.entry_details d
                JOIN published.entry_documents a USING(lexeme_id)
                JOIN published.entry_rank r USING(lexeme_id)
                WHERE r.sources ? %s ORDER BY d.detail->>'extraction_id'""", (SOURCE_ID,))
            for row, e in zip(cursor, entries(text), strict=True):
                assert row['detail'] == public_entry(e, lock, identity), e['key']
                assert row['forms'] == list(e['forms']) and e['location'] in row['search_text']
                expected_forms += sum(len(f) <= 32 for f in row['forms'])
        count = conn.execute("""SELECT count(*) AS n FROM published.lookup_forms
            WHERE provenance->>'artifact_id'=%s""", (identity,)).fetchone()['n']
        assert count == expected_forms
    sources = rpc('get_sources')
    source = next(s for s in sources if s['id'] == SOURCE_ID)
    assert source['rights'] == LICENSE and source['entry_count'] == report['entries']

    def search(q):
        return rpc('search_entries', q=q, query_mode='literal', source_ids=[SOURCE_ID])

    hit, = search('WLSP:030548')
    assert hit['headword'] == '国語' and hit['reading'] == 'こくご'
    assert any(r['id'] == hit['id'] for r in rpc('search_entries', q='国語', query_mode='literal'))
    assert any(r['headword'] == '市立' for r in search('いちりつ'))
    assert len({r['id'] for r in search('春') if r['headword'] == '春'}) == 3
    related = search('1.3101')
    assert len(related) > 1 and all('1.3101' in r['summary'] for r in related)
    assert not search('WLSP:000192')
    doc = rpc('get_entry', entry_id=hit['id'])
    assert doc['senses'] == [] and doc['source_transcription']['classification_code'] == '1.3101'
    candidates = rpc('lookup_word', q='国語', max_candidates=20)['candidates']
    match = next(c for c in candidates if c['entry_id'] == hit['id'])
    assert match['source_transcription']['license'] == LICENSE
    assert match['source_transcription']['dataset'] == 'wlsp'
    result = dict(report, lookup_forms=count, example_id=hit['id'], status='verified')
    Path('docs/evidence/wlsp-acceptance.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
