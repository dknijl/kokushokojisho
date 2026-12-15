"""Compare all KWRS records with pinned TXT files and check each volume over PostgREST."""
import json
import urllib.request
from pathlib import Path

from kokusho_etl.database import connect
from kokusho_etl.kwrs import PID, prepare, public_entry


def rpc(name, **args):
    req = urllib.request.Request('http://api:3000/rpc/'+name, data=json.dumps(args).encode(),
                                 headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.load(response)


def main():
    lock, texts, entries, report = prepare()
    identity = report['artifact_id']
    expected = {e['key']: public_entry(e, lock, identity) for e in entries}
    with connect() as conn:
        stored = conn.execute("""SELECT p.raw_text FROM ingest.pages p
            JOIN ingest.extraction_runs x USING(asset_id) WHERE x.id=%s ORDER BY p.seq""", (identity,))
        assert [r['raw_text'] for r in stored] == texts
        rows = conn.execute("""SELECT c.source_entry_key AS key,e.original_text,e.headword_original,
            s.definition_original,c.payload FROM ingest.candidates c
            JOIN dict.source_entries e ON c.id=e.candidate_id
            LEFT JOIN dict.source_senses s ON s.source_entry_id=e.id WHERE c.run_id=%s
            ORDER BY c.source_entry_key""", (identity,))
        for r, e in zip(rows, entries, strict=True):
            assert r['key'] == e['key'] and r['payload'] == e
            assert r['original_text'] == e['raw'] and r['headword_original'] == e['heading']
            assert r['definition_original'] == (e['note'] or None)
    with connect(publisher=True) as conn:
        rows = conn.execute("""SELECT d.detail, a.search_text, a.forms FROM published.entry_details d
            JOIN published.entry_documents a USING(lexeme_id)
            WHERE d.detail#>>'{source_transcription,dataset}'='kwrs'""")
        seen = set()
        for r in rows:
            doc = r['detail']
            key = doc['extraction_id']
            assert doc == expected[key] and key not in seen
            assert doc['original_text'] in r['search_text'] and key in r['forms']
            cite = doc['source_transcription']['citations'][0]
            assert texts[cite['page']-1][cite['span_start']:cite['span_end']] == cite['quote']
            seen.add(key)
        assert seen == expected.keys()
        forms = conn.execute("""SELECT count(*) AS n FROM published.lookup_forms
            WHERE provenance->>'artifact_id'=%s""", (identity,)).fetchone()['n']
        assert forms == sum(len(f['text']) <= 32 for d in expected.values() for f in d['forms'])
    probes = []
    for volume in range(1, 21):
        key = f'KWRS:{volume:02}:0001'
        doc = expected[key]
        hits = rpc('search_entries', q=key, query_mode='literal', source_ids=[PID])
        assert doc['id'] in {r['id'] for r in hits}, key
        match = rpc('lookup_word', q=key)['candidates'][0]
        assert match['entry_id'] == doc['id'] and match['source_transcription']['dataset'] == 'kwrs'
        detail = rpc('get_entry', entry_id=doc['id'])
        assert detail['original_text'] == doc['original_text']
        probes.append(key)
    assert any(r['headword'] == '望月' for r in rpc('search_entries', q='毛知都岐', query_mode='literal', source_ids=[PID]))
    assert any(r['id'] == PID and r['entry_count'] == len(expected) for r in rpc('get_sources'))
    result = dict(report, lookup_forms=forms, rpc_checks=probes, status='verified')
    Path('docs/evidence/kwrs-acceptance.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
