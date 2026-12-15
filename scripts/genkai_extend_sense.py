"""Publish a reviewed cross-scan extension with no second lexeme or extra sense."""
import argparse
import json
from pathlib import Path

from psycopg.types.json import Jsonb

from kokusho_etl.database import connect
from kokusho_etl.langextract.genkai_extension import binding, extend, verify_extension
from kokusho_etl.langextract.importer import separate_conflicts
from kokusho_etl.storage import canonical, digest


def check_candidate(conn, detail, snapshot):
    staged = conn.execute('SELECT parameters FROM ingest.extraction_runs WHERE id=%s',
                          (snapshot['id'],)).fetchone()
    if not staged or staged['parameters']['provenance'] != snapshot['parameters']:
        raise ValueError('Import the exact joined candidate first')
    record, = snapshot['records']
    original = detail['machine_extraction']
    for item, run in ((original, original['import_id']), (record, snapshot['id'])):
        rows = conn.execute("""SELECT payload,review_status,run_id FROM ingest.candidates
            WHERE source_entry_key=%s AND payload->>'record_sha256'=%s""",
            (item['source_entry_key'], item['record_sha256'])).fetchall()
        candidate, = [r['payload'] for r in rows if r['run_id'] == run]
        if any(r['review_status']=='rejected' for r in rows) or (item is record and candidate!=record):
            raise ValueError('Changed or rejected candidate')
    rows = conn.execute("""SELECT c.payload,l.status FROM dict.source_entries e
        JOIN ingest.candidates c ON c.id=e.candidate_id JOIN dict.lexemes l ON l.id=e.lexeme_id
        JOIN dict.editions d ON d.id=e.edition_id WHERE d.provider='ndl' AND d.external_id='992954'
        AND e.source_entry_key LIKE 'lx:%%' AND EXISTS (
          SELECT FROM jsonb_array_elements(c.payload->'source_segments') s
          WHERE (s->>'page')::int=ANY(%s))""",
        ([p['page'] for p in snapshot['pages']],)).fetchall()
    opening, = [r for r in rows if r['payload']['source_entry_key']==original['source_entry_key']]
    _, _, conflicts = separate_conflicts([record], [r['payload'] for r in rows])
    if (opening['status']=='withdrawn' or opening['payload']['record_sha256']!=original['record_sha256']
            or len(conflicts)!=1 or conflicts[0]['existing_keys']!=[original['source_entry_key']]):
        raise ValueError('Expected overlap only with the published opening')
    ocr = conn.execute("SELECT artifact_sha256 FROM published.ocr_sources WHERE id='992954'").fetchone()
    if not ocr or ocr['artifact_sha256'] != snapshot['batch']['files']['fulltext.json']['sha256']:
        raise ValueError('Published OCR differs from retained input')


def run(page, publish):
    policy = json.loads(Path('data/editorial/publication-policy.json').read_bytes())
    if policy['mode']!='provisional' or policy['authorized_by']!='user':
        raise ValueError('Provisional publication not enabled')
    draft, pin, snapshot = binding(page)
    entry = int(pin['entry_id'])
    release = 'genkai-extension:' + draft['index_id']
    with connect(publisher=True) as conn:
        conn.execute('SELECT pg_advisory_xact_lock(724019)')
        row = conn.execute("""SELECT e.detail,d.search_text,d.summary FROM published.entry_details e
            JOIN published.entry_documents d USING(lexeme_id) WHERE e.lexeme_id=%s FOR UPDATE""",
            (entry,)).fetchone()
        detail = row['detail']
        check_candidate(conn, detail, snapshot)
        base = verify_extension(detail)
        updated = extend(base, draft, pin, snapshot)
        sense = updated['senses'][-1]
        old = base['senses'][-1]
        summary = updated['senses'][0]['definition_modern'][:240]
        report = dict(entry_id=pin['entry_id'], index_id=draft['index_id'], run_id=draft['run_id'],
                      import_id=snapshot['id'], record_sha256=draft['record_sha256'],
                      previous_detail_sha256=draft['previous_detail_sha256'],
                      detail_sha256=digest(canonical(updated)), draft_sha256=digest(canonical(draft)),
                      review_status='provisional', citations=sense['citations'])
        prior = conn.execute('SELECT * FROM published.provisional_releases WHERE source_id=%s',
                             (release,)).fetchone()
        if prior:
            if prior['detail']!=report or prior['artifact_id']!=snapshot['id'] or detail!=updated:
                raise ValueError('Published extension drift')
        elif detail!=base or row['summary']!=base['senses'][0]['definition_modern'][:240]:
            raise ValueError('Missing prior release or unexpected summary')
        elif not publish:
            return dict(report, status='preview')
        else:
            lines = row['search_text'].split('\n')
            for field in ('definition_original','definition_modern'):
                if (old[field] not in lines or sense[field] in lines
                        or any(s[field]==old[field] for s in base['senses'][:-1])):
                    raise ValueError('Unexpected opening search document')
                lines = [sense[field] if line==old[field] else line for line in lines]
            text = '\n'.join(lines)
            conn.execute('UPDATE published.entry_details SET detail=%s WHERE lexeme_id=%s',
                         (Jsonb(updated),entry))
            conn.execute('UPDATE published.entry_documents SET summary=%s,search_text=%s WHERE lexeme_id=%s',
                         (summary,text,entry))
            conn.execute('INSERT INTO published.provisional_releases VALUES(%s,%s,%s)',
                         (release,snapshot['id'],Jsonb(report)))
            versions = conn.execute('SELECT source_id,artifact_id FROM published.provisional_releases ORDER BY source_id').fetchall()
            conn.execute("""UPDATE published.release_info SET detail=detail||jsonb_build_object(
                            'version',%s::text,'published_at',now()) WHERE singleton""",
                         (digest(canonical(versions)),))
        # PGroonga may not match an opening bracket in context (「ーノ才」
        # or the parenthetical note on scan 553). Search the enclosed text
        # and still require both complete, unmodified lines below.
        query = draft['original']
        if query[1:-1].strip() and (query[0], query[-1]) in (('「', '」'), ('（', '）')):
            query = query[1:-1]
        found = conn.execute("""SELECT e.detail, d.summary, d.search_text FROM published.entry_documents d
            JOIN published.entry_details e USING(lexeme_id) WHERE d.lexeme_id=%s
            AND d.search_text OPERATOR(public.&@~) public.pgroonga_condition(
              public.pgroonga_query_escape(%s),schema_name=>'published',index_name=>'published.entry_documents_pgroonga_idx')""",
            (entry,query)).fetchone()
        if (not found or found['detail']!=updated or found['summary']!=summary
                or any(sense[k] not in found['search_text'].split('\n')
                       for k in ('definition_original','definition_modern'))):
            raise ValueError('Extended entry not retrievable with its full definition')
        return dict(report, status='verified', replayed=bool(prior))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('page',type=int)
    parser.add_argument('--publish',action='store_true')
    args = parser.parse_args()
    print(json.dumps(run(args.page,args.publish),ensure_ascii=False,indent=2))
