"""Add reviewed fields to existing facsimile entries without changing their IDs."""

from argparse import ArgumentParser
from copy import deepcopy
import json
from pathlib import Path

from psycopg.types.json import Jsonb

from kokusho_etl.database import connect
from kokusho_etl.langextract.publication import write_publication
from kokusho_etl.storage import canonical, digest, save_immutable
from scripts.link_reviewed_candidates import link_candidates
from scripts.register_facsimile_review import (
    DATABASE, IROHA_PRIOR_FIELDS, KAGAKUSHU_SOURCE, checked_review, conflicting_keys, find_conflicts, load_review,
    prepare, verify,
    stage_review_spans, staged_conflicts,
)
from scripts.verify_published_search import IROHA_SOURCES, verify as verify_public


DAINIHON_SOURCES = {'1870620', '1870644', '1870670', '1870700', '1870727'}


def save_approved_fields(path, rows, images, expected_count):
    """Validate the exact serialized approval before creating its immutable file."""
    raw = canonical(dict(entries=rows, images=list(images)))
    identity, checked = checked_review(path, raw, json.loads(raw), supplement=True)
    items = prepare(checked, identity, path.name)
    if len(items) != len(rows) or len(rows) != expected_count:
        raise ValueError('Incomplete field approval')
    save_immutable(path, raw)
    return identity, items


def supplement(old, item):
    updated = deepcopy(old)
    new = item['detail']
    stamp = new['extraction_id']
    if any(old.get(key) != new[key] for key in ('id', 'extraction_id', 'headword')):
        raise ValueError(f'Existing heading or ID differs from the supplement: {stamp}')

    draft = new['machine_extraction']
    extraction = updated['machine_extraction']
    receipt = extraction['editorial_receipt']
    pending = dict(receipt.get('pending_fields', {}))
    before = {f['name']: f for f in extraction['fields']}
    after = {f['name']: f for f in draft['fields']}
    added = [f for name, f in after.items() if name not in before]
    names = {f['name'] for f in added}
    sources = {c.get('source_id') for value in before.get('headword', {}).get('values', [])
               for c in value['citations']}
    prior = draft['editorial_receipt'].get('prior_definition_receipt')
    if prior is not None and (prior != receipt.get('receipt_sha256') or sources != {KAGAKUSHU_SOURCE}):
        raise ValueError(f'Prior definition receipt changed: {stamp}')
    if ('definition' in names and 'definition' not in pending and not old['senses']
            and extraction.get('definition_status') == 'not_extracted'
            and receipt.get('receipt_sha256')
            and (sources & DAINIHON_SOURCES or prior is not None)):
        pending['definition'] = 'original_review_required'
    for proof, field in IROHA_PRIOR_FIELDS.items():
        prior = draft['editorial_receipt'].get(proof)
        if prior is None:
            continue
        if prior != receipt.get('receipt_sha256') or len(sources) != 1 or not sources <= IROHA_SOURCES:
            raise ValueError(f'Prior {field} receipt changed: {stamp}')
        if field in names and (field != 'reading' or old.get('reading') is None):
            pending.setdefault(field, 'original_review_required')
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
    if pending:
        receipt['pending_fields'] = pending
    else:
        receipt.pop('pending_fields', None)
    extraction.setdefault('field_supplements', []).append(dict(
        draft['editorial_receipt'], fields=sorted(names),
        prior_detail_sha256=digest(canonical(old))))
    added_fields = {name: item['record']['fields'][name] for name in names}
    return dict(detail=updated, record=dict(fields=added_fields), added_senses='definition' in names)


def verify_committed(output, result, receipt_hash, companion=None):
    receipt = (output / 'public-input.json').resolve()
    if not receipt_hash or digest(receipt.read_bytes()) != receipt_hash:
        raise ValueError('Public verification input differs from the committed supplement')
    if companion is None:
        check = verify_public([receipt])
    else:
        # A correction can include neighbouring entries. Pin both receipts
        # and verify their union under one anonymous snapshot.
        path, neighbours = companion
        path = path.resolve()
        data = json.loads(receipt.read_bytes())
        data['details'].extend(neighbours)
        data['entries'] = len(data['details'])
        if len({r['entry']['id'] for r in data['details']}) != data['entries']:
            raise ValueError('Duplicate companion entry')
        encoded = canonical(data)
        save_immutable(path, encoded)
        checks = verify_public([receipt, path], per_receipt=True)
        check = checks[str(receipt)]
        combined = checks[str(path)]
        if combined['receipt_sha256'] != {str(path):digest(encoded)}:
            raise ValueError('Combined verification input changed during verification')
    if check['receipt_sha256'] != {str(receipt): receipt_hash}:
        raise ValueError('Public verification input changed during verification')
    # Verification timing varies on rerun. Keep the evidence file byte-stable.
    evidence = {key: value for key, value in check.items() if key != 'seconds'}
    save_immutable(output/'published.json', canonical(dict(status='published_exact',
                                                          **result, anonymous=evidence)))
    if companion is not None:
        return dict(result, anonymous=check, combined_verification=combined)
    return dict(result, anonymous=check)


def completed_definition(old, draft):
    new = draft['detail']
    if (not old['senses'] or not new['senses']
            or any(old.get(key) != new[key] for key in ('id', 'extraction_id', 'headword'))):
        return False
    existing_fields = (old.get('machine_extraction') or {}).get('fields', [])
    return {f['name'] for f in new['machine_extraction']['fields']} <= {f['name'] for f in existing_fields}


def publication_snapshot(conn):
    return conn.execute("SELECT pg_current_snapshot()::text AS stamp").fetchone()['stamp']


def recheck_selected(conn, rows, items, ids, original_ids, initial_snapshot):
    """Recheck every identity and any newly visible owner of a source span."""
    conn.execute('DROP TABLE facsimile_spans')
    if publication_snapshot(conn) == initial_snapshot:
        restored = sorted(set(original_ids) - set(map(int, ids)))
        stage_review_spans(conn, rows)
        result = staged_conflicts(conn, rows, items, replaced_ids=ids, recheck_ids=restored)
        if publication_snapshot(conn) == initial_snapshot:
            return result
        conn.execute('DROP TABLE facsimile_spans')
    # Another transaction could have introduced a new conflict. Repeat the
    # full check before using its answer, even if the scoped check passed.
    return find_conflicts(conn, rows, items, replaced_ids=ids)


def publish(conn, rows, drafts, identity, output, proof=None, *, companion=None):
    if conn.info.host != '127.0.0.1' or conn.info.dbname not in (DATABASE, 'kokusho'):
        raise ValueError('Expected a local editorial or publication database')
    conn.execute("SET LOCAL lock_timeout='10s'; SET LOCAL statement_timeout='90s'")
    if rows:
        stage_review_spans(conn, rows)
    conn.execute('SELECT pg_advisory_xact_lock(724019)')
    release = 'facsimile-fields:' + identity
    preview = output/'preview.json'
    if proof:
        committed = conn.execute('''SELECT artifact_id, detail FROM published.provisional_releases
            WHERE source_id=%s''', (release,)).fetchone()
        if committed:
            result = dict(committed['detail'])
            receipt_hash = result.pop('public_input_sha256', None)
            if proof != committed['artifact_id'] or proof != result['proof'] or canonical(result) != preview.read_bytes():
                raise ValueError('Committed supplement differs from the rolled-back preview')
            conn.rollback()
            return verify_committed(output, result, receipt_hash, companion)
    identifiers = [int(item['detail']['id']) for item in drafts]
    by_id = {r['id']: r['detail'] for r in conn.execute('''
        SELECT lexeme_id::text id,detail FROM published.entry_details
        WHERE lexeme_id=ANY(%s) FOR UPDATE
    ''',(identifiers,))}
    if len(by_id) != len(rows):
        raise ValueError('Missing existing facsimile entries')

    already_published = set()
    ready = []
    for row, draft in zip(rows, drafts, strict=True):
        identifier = draft['detail']['id']
        old = by_id[identifier]
        if completed_definition(old, draft):
            already_published.add(identifier)
        else:
            ready.append((row, supplement(old, draft)))
    if not ready:
        raise ValueError('Every requested definition is already published')
    rows, items = zip(*ready, strict=True)
    identifiers = [int(item['detail']['id']) for item in items]
    if already_published:
        conn.execute('DELETE FROM facsimile_spans WHERE NOT (key = ANY(%s::text[]))',
                     ([r['key'] for r in rows],))
    initial_snapshot = publication_snapshot(conn)
    conflicts = staged_conflicts(conn, rows, items, replaced_ids=identifiers)
    held = conflicting_keys(conflicts)
    selected = [(r, item) for r, item in zip(rows, items, strict=True) if r['key'] not in held]
    if not selected:
        raise ValueError('No conflict-free field supplements')
    rows, items = zip(*selected, strict=True)
    details = [i['detail'] for i in items]
    ids = [d['id'] for d in details]
    if held and recheck_selected(conn, rows, items, ids, identifiers, initial_snapshot):
        raise ValueError('A withheld supplement still claims a selected source range')
    added_senses = sum(len(d['senses']) - len(by_id[d['id']]['senses']) for d in details)
    result = dict(entries=len(details), ids=ids, added_senses=added_senses, held=sorted(held),
                  conflicts=conflicts, approval_sha256=identity)
    if already_published:
        result['already_published'] = sorted(already_published)
    result['proof'] = digest(canonical(dict(before=[by_id[i] for i in ids], after=details, **result)))
    if proof and (proof != result['proof'] or canonical(result) != preview.read_bytes()):
        raise ValueError('Supplement differs from the rolled-back preview')
    write_publication(conn, items, dict(id=identity, parameters=dict(profile=dict(dictionary='coordinate'))),
                      supplement_fields=True)
    if added_senses:
        updated = conn.execute("""UPDATE published.release_info SET detail=jsonb_set(
            detail,'{sense_count}',to_jsonb((detail->>'sense_count')::int+%s)) WHERE singleton
        """,(added_senses,)).rowcount
        if updated != 1:
            raise ValueError('Publication sense counter did not update')
    verify(conn, rows, items)
    link_candidates(conn, ((row['source_id'], detail) for row, detail in zip(rows, details, strict=True)))
    if proof:
        receipt = output/'public-input.json'
        public_input = canonical(dict(status='passed',anonymous=True,entries=len(ids),
            details=[dict(source_id=r['source_id'],entry=d) for r,d in zip(rows,details,strict=True)]))
        save_immutable(receipt, public_input)
        receipt_hash = digest(public_input)
        conn.execute('INSERT INTO published.provisional_releases VALUES(%s,%s,%s)', (
            release, result['proof'], Jsonb(dict(result, public_input_sha256=receipt_hash))))
        conn.commit()
        return verify_committed(output, result, receipt_hash, companion)
    else:
        conn.execute('INSERT INTO published.provisional_releases VALUES(%s,%s,%s)', (
            release, result['proof'], Jsonb(result)))
        conn.rollback()
        save_immutable(preview,canonical(result))
    return result


def publish_approved(conn, rows, drafts, identity, output):
    """Run the two publication transactions using the same checked approval."""
    preview = output / 'preview.json'
    if preview.is_file():
        result = json.loads(preview.read_bytes())
        if result['approval_sha256'] != identity:
            raise ValueError('Preview belongs to a different field supplement')
    else:
        result = publish(conn, rows, drafts, identity, output)
    return publish(conn, rows, drafts, identity, output, result['proof'])


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('approval', type=Path)
    parser.add_argument('output', type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--apply', help='Apply a previously rolled-back preview by its proof')
    mode.add_argument('--preview-and-apply', action='store_true',
                      help='Validate the approval once, run the preview, and apply its exact proof')
    args = parser.parse_args()
    identity, rows = load_review(args.approval, supplement=True)
    drafts = prepare(rows,identity,args.approval.name)
    with connect() as conn:
        if args.preview_and_apply:
            result = publish_approved(conn, rows, drafts, identity, args.output)
        else:
            result = publish(conn, rows, drafts, identity, args.output, args.apply)
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__ == '__main__':
    main()
