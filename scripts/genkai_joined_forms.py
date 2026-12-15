"""Check or publish supplemental reading keys for source-verified Genkai joins."""
import argparse
import json

from psycopg.types.json import Jsonb

from kokusho_etl.database import connect
from kokusho_etl.genkai_joined_forms import EDITORIAL, EVIDENCE, prepare, verify_detail, verify_forms
from kokusho_etl.storage import canonical, digest


def run(path, publish):
    policy = json.loads((EDITORIAL / 'publication-policy.json').read_bytes())
    if (policy['mode'], policy['authorized_by']) != ('provisional', 'user'):
        raise ValueError('Provisional publication not enabled')
    report = prepare(path)
    receipt = EVIDENCE / path.name
    if receipt.exists() and report != json.loads(receipt.read_bytes()):
        raise ValueError('Changed release receipt')
    release = report['release']
    identity = digest(canonical(report))
    with connect(publisher=True) as conn:
        conn.execute('SELECT pg_advisory_xact_lock(724019)')
        prior = conn.execute("""SELECT artifact_id,detail FROM published.provisional_releases
            WHERE source_id=%s""", (release,)).fetchone()
        if prior and (prior['artifact_id'] != identity or prior['detail'] != report):
            raise ValueError('Conflict with prior release')
        entries = report['entries']
        rows = conn.execute("""SELECT detail FROM published.entry_details
            WHERE lexeme_id=ANY(%s) FOR UPDATE""", ([int(k) for k in entries],)).fetchall()
        if len(rows) != len(entries):
            raise ValueError('Missing joined entry')
        for row in rows:
            detail = row['detail']
            verify_detail(detail, entries[detail['id']])
        if publish and not prior:
            conn.execute("""INSERT INTO published.lookup_forms
                (lexeme_id,surface,match_key,form_type,conjugation,provenance)
                SELECT k::bigint,f->>'text',published.word_key(f->>'text'),'inflected',
                       f->>'conjugation',jsonb_build_object('release',%s::text,
                       'import_id',v->'import_id','derivation',f->'derivation')
                FROM jsonb_each(%s::jsonb) AS e(k,v)
                CROSS JOIN LATERAL jsonb_array_elements(v->'forms') AS forms(f)""",
                (release, Jsonb(entries)))
            conn.execute('INSERT INTO published.provisional_releases VALUES (%s,%s,%s)',
                         (release, identity, Jsonb(report)))
            versions = conn.execute('SELECT source_id,artifact_id FROM published.provisional_releases ORDER BY source_id').fetchall()
            conn.execute("""UPDATE published.release_info SET detail=detail||jsonb_build_object(
                'version',%s::text,'published_at',now()) WHERE singleton""", (digest(canonical(versions)),))
        if prior or publish:
            verify_forms(conn, report)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('release', choices=[p.stem for p in EDITORIAL.glob('genkai-endings-*.json')])
    parser.add_argument('--publish', action='store_true')
    args = parser.parse_args()
    run(EDITORIAL / (args.release + '.json'), args.publish)
