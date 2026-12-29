"""Add reviewed fields to existing facsimile entries without changing their IDs."""

from argparse import ArgumentParser
from copy import deepcopy
import json
from pathlib import Path

from psycopg.types.json import Jsonb

from kokusho_etl.database import connect
from kokusho_etl.langextract.publication import write_publication
from kokusho_etl.storage import canonical, digest, save_immutable
from scripts.register_facsimile_review import (
    DATABASE, conflicting_keys, find_conflicts, load_review, prepare, verify,
)
from scripts.verify_published_search import verify as verify_public


def supplement(old, item):
    updated = deepcopy(old)
    new = item['detail']
    stamp = new['extraction_id']
    if any(old.get(key) != new[key] for key in ('id', 'extraction_id', 'headword')):
        raise ValueError(f'Existing heading or ID differs from the supplement: {stamp}')

    draft = new['machine_extraction']
    extraction = updated['machine_extraction']
    receipt = extraction['editorial_receipt']
    pending = receipt.get('pending_fields', {})
    before = {f['name']: f for f in extraction['fields']}
    after = {f['name']: f for f in draft['fields']}
    added = [f for name, f in after.items() if name not in before]
    names = {f['name'] for f in added}
    if (extraction['engine'] != 'editorial-registration'
            or any(after.get(name) != field for name, field in before.items())
            or not names or not names <= pending.keys()
            or draft['editorial_receipt'].get('pending_fields', {}) != {
                name: why for name, why in pending.items() if name not in names
            }):
        raise ValueError(f'Supplement changed a confirmed field or lacks a pending field: {stamp}')

    for name in ('reading', 'part_of_speech'):
        if name in names:
            if old.get(name) is not None or new.get(name) is None:
                raise ValueError(f'Existing {name} differs from the supplement: {stamp}')
            updated[name] = new[name]
    if 'definition' in names:
        if old['senses'] or not new['senses']:
            raise ValueError(f'Supplement would replace existing senses: {stamp}')
        updated['senses'] = new['senses']
        extraction['definition_status'] = 'extracted'

    extraction['fields'].extend(added)
    for field in added:
        for value in field['values']:
            for citation in value['citations']:
                extraction['citations'].append(dict(citation, id=str(len(extraction['citations']) + 1)))
    for form in new['forms']:
        if form not in updated['forms']:
            updated['forms'].append(form)
    appended = '\n'.join(value['text'] for field in added for value in field['values'])
    extraction['raw_text'] += '\n' + appended
    updated['original_text'] += '\n' + appended
    for name in names:
        del pending[name]
    if not pending:
        receipt.pop('pending_fields', None)
    extraction.setdefault('field_supplements', []).append(dict(
        draft['editorial_receipt'], fields=sorted(names),
        prior_detail_sha256=digest(canonical(old))))
    added_fields = {name: item['record']['fields'][name] for name in names}
    return dict(detail=updated, record=dict(fields=added_fields), added_senses='definition' in names)


def publish(conn, rows, drafts, identity, output, proof=None):
    if conn.info.host != '127.0.0.1' or conn.info.dbname not in (DATABASE, 'kokusho'):
        raise ValueError('Expected a local editorial or publication database')
    conn.execute("SET LOCAL lock_timeout='10s'; SET LOCAL statement_timeout='90s'")
    conn.execute('SELECT pg_advisory_xact_lock(724019)')
    identifiers = [int(item['detail']['id']) for item in drafts]
    by_id = {r['id']: r['detail'] for r in conn.execute('''
        SELECT lexeme_id::text id,detail FROM published.entry_details
        WHERE lexeme_id=ANY(%s) FOR UPDATE
    ''',(identifiers,))}
    if len(by_id) != len(rows):
        raise ValueError('Missing existing facsimile entries')

    items = [supplement(by_id[item['detail']['id']], item) for item in drafts]
    conflicts = find_conflicts(conn, rows, items, replaced_ids=identifiers)
    held = conflicting_keys(conflicts)
    selected = [(r, item) for r, item in zip(rows, items, strict=True) if r['key'] not in held]
    if not selected:
        raise ValueError('No conflict-free field supplements')
    rows, items = zip(*selected, strict=True)
    details = [i['detail'] for i in items]
    ids = [d['id'] for d in details]
    # Withheld supplements are no longer replacements. Recheck against those
    # rows as well as the rest of the publication before committing any update.
    if held:
        conn.execute('DROP TABLE facsimile_spans')
        if find_conflicts(conn, rows, items, replaced_ids=ids):
            raise ValueError('A withheld supplement still claims a selected source range')
    added_senses = sum(len(d['senses']) - len(by_id[d['id']]['senses']) for d in details)
    result = dict(entries=len(details), ids=ids, added_senses=added_senses, held=sorted(held),
                  conflicts=conflicts, approval_sha256=identity)
    result['proof'] = digest(canonical(dict(before=[by_id[i] for i in ids], after=details, **result)))
    preview = output/'preview.json'
    if proof and (proof != result['proof'] or canonical(result) != preview.read_bytes()):
        raise ValueError('Supplement differs from the rolled-back preview')
    write_publication(conn, items, dict(id=identity, parameters=dict(profile=dict(dictionary='coordinate'))))
    changed = conn.execute('''UPDATE published.entry_documents d
        SET reading=s.detail->>'reading', part_of_speech=s.detail->>'part_of_speech',
            sort_key=coalesce(s.detail->>'reading',s.detail->>'headword')
        FROM lx_public s WHERE d.lexeme_id=s.id''').rowcount
    if changed != len(ids):
        raise ValueError('Field supplements were not all indexed')
    if added_senses:
        updated = conn.execute("""UPDATE published.release_info SET detail=jsonb_set(
            detail,'{sense_count}',to_jsonb((detail->>'sense_count')::int+%s)) WHERE singleton
        """,(added_senses,)).rowcount
        if updated != 1:
            raise ValueError('Publication sense counter did not update')
    verify(conn, rows, items)
    conn.execute('INSERT INTO published.provisional_releases VALUES(%s,%s,%s)',(
        'facsimile-fields:'+identity,result['proof'],Jsonb(result)))
    if proof:
        conn.commit()
        receipt = output/'public-input.json'
        save_immutable(receipt,canonical(dict(status='passed',anonymous=True,entries=len(ids),
            details=[dict(source_id=r['source_id'],entry=d) for r,d in zip(rows,details,strict=True)])))
        result['anonymous'] = verify_public([receipt])
        save_immutable(output/'published.json',canonical(dict(status='published_exact',**result)))
    else:
        conn.rollback()
        save_immutable(preview,canonical(result))
    return result


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('approval', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--apply')
    args = parser.parse_args()
    identity, rows = load_review(args.approval)
    drafts = prepare(rows,identity,args.approval.name)
    with connect() as conn:
        result = publish(conn, rows, drafts, identity, args.output, args.apply)
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__ == '__main__':
    main()
