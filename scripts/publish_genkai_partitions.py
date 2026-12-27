"""Promote complete, image-verified Genkai splits from an exported QA release."""
import argparse
import csv
from datetime import datetime
import io
import json
from pathlib import Path
import subprocess
from time import perf_counter

from kokusho_etl.storage import digest, canonical, load_json, save_immutable
from scripts.scan_review import ROOT, read_plan, require


def validate_target(before, after, pin, primary):
    old, new = before['detail'], after['detail']
    key = after['id']
    require(before['id'] == new['id'] == pin['id'] == key and digest(canonical(new)) == pin['detail_sha256']
            and new['headword_index']['entry_id'] == pin['key'] and pin['key'].startswith('GENKAI:')
            and not before['examples'] and not after['examples'] and new['senses'], key)
    for sense in new['senses']:
        require(sense['definition_original'] and sense['citations']
                and all(c['source_id'] == '992954' for c in sense['citations']), key)
    if not primary:
        require(before == after, f'Unpublished sibling {key}')
        return
    require(old['senses'] == [] and all(old.get(k) == new.get(k) for k in old.keys() | new.keys()
            if k not in {'machine_extraction', 'senses', 'forms'}), f'Changed index {key}')
    require(all(f in after['forms'] for f in before['forms']) and all(f in new['forms'] for f in old['forms'])
            and all(str(f['lexeme_id']) == key for f in after['forms']), f'Forms changed {key}')
    a, b = before['document'], after['document']
    require(str(b['lexeme_id']) == key and set(a['search_text'].splitlines()) <= set(b['search_text'].splitlines())
            and set(a['forms']) <= set(b['forms'])
            and all(a.get(k) == b.get(k) for k in a.keys() | b.keys() if k not in {'forms', 'search_text', 'summary'}), key)


def include_neighbors(folder, version, pins, old, qa, targets, selected, blocked):
    """Publish the whole adjacent passage, including the corrected preceding entry."""
    predecessors = load_json(folder / f'preceding-v{version}.json')
    corrected = load_json(folder / f'corrected-v{version}.json')
    for i, archive in predecessors.items():
        before, after = old[i], corrected[i]
        detail = after['detail']
        proof = detail['machine_extraction']['image_correction']
        require(i not in targets and before['id'] == after['id'] == detail['id'] == i
                and all(before[k] == archive['previous'][k] for k in ('detail', 'document', 'forms'))
                and not before['examples'] and not after['examples'] and before['detail']['senses'] and detail['senses']
                and not any(s.get('definition_modern') for s in before['detail']['senses'])
                and digest(canonical(detail)) == archive['preceding']['detail_sha256']
                and proof['audit_sha256'] == archive['audit_sha256'] and proof['previous_id'] == i
                and proof['indexed_tail_role'] == 'preceding', i)
        require(all(detail.get(k) == before['detail'].get(k) for k in detail.keys() | before['detail'].keys()
                    if k not in {'forms','machine_extraction','original_text','senses'})
                and all(f in after['forms'] for f in before['forms'])
                and all(f in detail['forms'] for f in before['detail']['forms'])
                and all(str(f['lexeme_id']) == i for f in after['forms'])
                and all(s['definition_original'] and s['citations'] and all(c['source_id']=='992954'
                        for c in s['citations']) for s in detail['senses']), i)
        targets[i] = dict(before=before, after=after)
        require([t['id'] for t in proof['targets']] == [i] + [t['id'] for t in archive['following']], i)
        for pin in archive['following']:
            j = pin['id']
            require(j not in targets and pins[j] == pin and
                    qa[j]['detail']['machine_extraction']['image_correction'] == dict(proof, indexed_tail_role='following'), j)
            validate_target(old[j], qa[j], pin, True)
            targets[j] = dict(before=old[j], after=qa[j])
    for i in blocked:
        audit = selected[i]['audit']
        if recipient := audit.get('indexed_recipient'):
            require(recipient in predecessors, recipient)
        if peer := audit.get('archived_peer_citations'):
            j = peer['id']
            if j not in targets:
                validate_target(old[j], qa[j], pins[j], False)
                targets[j] = dict(before=old[j], after=qa[j])
            require(targets[j]['after']['detail']['headword_index']['entry_id'] == peer['index_id'], j)


def include_evidence(folder, version, pins, old, qa, targets, selected, arcs):
    """Require unchanged text for metadata corrections, and close every OCR dependency."""
    by_current = {str(a['current_id']): a for a in arcs.values()}
    for i, after in qa.items():
        before = old[i]
        if i in targets or before == after:
            continue
        new, prior = after['detail'], before['detail']
        require(digest(canonical(new)) == pins[i]['detail_sha256'] and new['id'] == before['id'] == i
                and not before['examples'] and not after['examples'] and before['forms'] == after['forms'], i)
        if pins[i]['key'].startswith('GENKAI:') and not prior['senses']:
            arc = by_current[i]
            peer = arc['audit']['indexed_peer']
            j = peer['id']
            require(arc['audit']['method'] == 'image_verified_same_printed_entry'
                    and digest(canonical(arc['previous_detail'])) == arc['audit']['previous_sha256'], i)
            if j not in targets:
                if j in qa:
                    validate_target(old[j], qa[j], pins[j], False)
                    neighbor = qa[j]
                else:
                    neighbor = load_json(folder / f'peer-v{version}.json')
                require(neighbor['id'] == j, j)
                targets[j] = dict(before=neighbor, after=neighbor)
            linked = targets[j]['after']['detail']
            require(linked['headword_index']['entry_id'] == peer['index_id'], j)
            if 'detail_sha256' in peer:
                require(digest(canonical(linked)) == peer['detail_sha256'], j)
            else:
                require(linked['machine_extraction']['image_correction']['audit_sha256']
                        == peer['correction_audit_sha256'], j)
            validate_target(before, after, pins[i], True)
            selected[str(arc['previous_id'])] = arc
        else:
            require(all(prior.get(k) == new.get(k) for k in prior.keys() | new.keys()
                        if k not in {'senses','machine_extraction'}), i)
            if pins[i]['key'].startswith('GENKAI:'):
                require(before['document'] == after['document'] and len(new['senses']) == len(prior['senses'])
                        and all(dict(a, citations=b['citations']) == b
                                for a, b in zip(prior['senses'], new['senses'])), i)
            else:
                require(new['extraction_id'].startswith('3439535_') and not prior['senses']
                        and before['document']['search_text'] in after['document']['search_text']
                        and all(c in new['machine_extraction']['citations']
                                for c in prior['machine_extraction']['citations'])
                        and all(s['definition_original'] and s['citations'] and all(c['source_id']=='3439535'
                                for c in s['citations']) for s in new['senses']), i)
        targets[i] = dict(before=before, after=after)


def prepare(version, folder, complete=False):
    def export(name):
        return load_json(folder / f'{name}-v{version}.json')

    plan, _ = read_plan(version)
    manifest = export('manifest')
    queue = load_json(ROOT / f'codex-registration-public-partition-queue-v{version}.json')
    require(plan == manifest['plan_sha256'] == queue['isolated_plan_sha256'] and not manifest['drift_count']
            and queue['status'] == 'verified_read_only', 'Release mismatch')
    pages = export('source_pages')
    require(digest(canonical(pages)) == manifest['source_fingerprint'], 'Source mismatch')
    report = load_json(ROOT / f'codex-registration-replayed-v{version}.json')
    pins = {r['id']: r for r in report['registered'] + report['retained'] + report['enriched']}
    qa = {r['id']: r for r in export('qa_exact')}
    old = {r['id']: r for r in export('production_before')}
    arcs = {str(r['previous_id']): r for r in export('redirects')}
    selected, targets, already = {}, {}, set()
    for group in queue['groups']:
        legacy = group['previous_id']
        arc = arcs[legacy]
        audit = arc['audit']
        current = str(arc['current_id'])
        require(legacy not in selected and current == group['isolated_redirect_id'] == audit['targets'][0]['id']
                and audit['method'] == 'image_verified_adjacent_entries'
                and digest(canonical(arc['previous_detail'])) == audit['previous_sha256']
                and arc['previous_detail']['id'] == legacy and (len(audit['targets']) > 1 or any(audit.get(k) for k in ('archived_page_marks', 'archived_peer_citations', 'indexed_recipient'))), legacy)
        if complete and old[current] == qa[current]:
            require(all(old[t['id']] == qa[t['id']] for t in audit['targets']), legacy)
            already.add(legacy)
            continue
        selected[legacy] = arc
        for target, key, expected in zip(audit['targets'], audit['parts'], group['targets'], strict=True):
            i = target['id']
            require(i not in targets and pins[i]['key'] == key and expected == dict(target, index_id=key, published=i != current)
                    and all(qa[i]['detail'][k] == v for k, v in target.items()), key)
            validate_target(old[i], qa[i], pins[i], i == current)
            targets[i] = dict(before=old[i], after=qa[i])
    require(len(selected) + len(already) == queue['pending_legacy_groups'] > 0 and selected.keys().isdisjoint(targets), 'Incomplete groups')
    # An external recipient may itself need a sense split. Never remove
    # its old evidence until the complete dependency has been promoted.
    blocked = {i for i, a in selected.items() if a['audit'].get('indexed_recipient')
               or a['audit'].get('archived_peer_citations')}
    if complete:
        include_neighbors(folder, version, pins, old, qa, targets, selected, blocked)
        for pin in report['registered']:
            i = pin['id']
            require(i not in targets and pin == pins[i], i)
            targets[i] = dict(before=qa[i], after=qa[i])
        include_evidence(folder, version, pins, old, qa, targets, selected, arcs)
    for i in blocked if not complete else ():
        for t in selected.pop(i)['audit']['targets']:
            del targets[t['id']]
    require(selected, 'No independent partitions')
    return selected, targets, pages if complete else [p for p in pages if p['source_id'] == '992954']


def render(arcs, targets, pages, base):
    stream = io.StringIO()
    writer = csv.writer(stream, lineterminator='\n')
    for value in [*pages, *(targets[i] for i in sorted(targets)), *(dict(arc=arcs[i]) for i in sorted(arcs))]:
        writer.writerow([canonical(value).decode()])
    sql = Path(__file__).with_suffix('.sql').read_text()
    for key, value in dict(total=base['entry_after'], indexed=base['genkai_senses_after'], setsuyo=base['setsuyo_after'],
                           groups=len(arcs), targets=len(targets), inserted=sum('before' not in t for t in targets.values()),
                           additions=sum('before' in t and not t['before']['detail']['senses']
                                         and 'headword_index' in t['after']['detail'] for t in targets.values())).items():
        sql = sql.replace(':'+key, str(int(value)))
    return sql.replace('-- payload\n', stream.getvalue())


def execute(sql):
    result = subprocess.run(['docker','--context','colima','exec','-i','kojimaru-db-1','psql','-XqAt',
                             '-v','ON_ERROR_STOP=1','-U','postgres','-d','kokusho'],
                            input=sql.encode(), stdout=subprocess.PIPE, check=True)
    return json.loads(result.stdout.splitlines()[-1])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('version', type=int)
    parser.add_argument('--folder', type=Path, default=Path.home()/'temp/dot/kojimaru/promotion')
    parser.add_argument('--complete', action='store_true')
    parser.add_argument('--apply')
    parser.add_argument('--readback', action='store_true', help='Only verify a previously committed batch')
    args = parser.parse_args()
    v = args.version
    main_file = ROOT/f'dot-production-promotion-v{v}-20261226.json'
    receipt = ROOT/f'dot-production-promotion-v{v}-redirects-20261226.json'
    base = load_json(main_file)
    require(base['qa_version'] == v and base['verification']['commit_exit'] == 0 and not receipt.exists()
            and not (ROOT/f'dot-production-promotion-v{v+1}-20261226.json').exists(), 'Stale promotion')
    arcs, targets, pages = prepare(v, args.folder, args.complete)
    plan = read_plan(v)[0]
    require(base['plan_sha256'] == plan and base['source_pages_equal'] == 759, 'Baseline mismatch')
    sql = render(arcs, targets, pages, base)
    sha = digest(sql.encode())
    folder = ROOT / f'partition-v{v}-{sha[:16]}'
    preview = folder/'preview.json'
    save_immutable(folder/'batch.sql', (sql+'ROLLBACK;\n').encode())
    start = perf_counter()
    if not args.apply:
        result = execute(sql+'ROLLBACK;')
        save_immutable(preview, canonical(dict(sha256=sha, **result)))
        print('Rolled back', len(arcs), len(targets), sha, perf_counter()-start)
        return
    require(args.apply == sha == load_json(preview)['sha256'], 'Preview changed')
    if not args.readback:
        execute(sql+'COMMIT;')
    setup = sql.split('CREATE TEMP TABLE baseline')[0]
    helper = sql[sql.index('CREATE FUNCTION pg_temp.forms_for'):sql.index('DO $$')]
    result = execute(setup + helper + sql[sql.index('-- verify'):] + 'ROLLBACK;')
    require(result['genkai_source_entries_after'] == load_json(preview)['genkai_source_entries_after'],
            'Readback mismatch')
    primary = [t['after'] for t in targets.values() if not t['before']['detail']['senses'] and 'headword_index' in t['after']['detail']]
    report = dict(created_at=datetime.now().astimezone().isoformat(), database='kokusho', container='kojimaru-db-1',
                  operator='Codex', qa_version=v, previous_receipt_sha256=digest(main_file.read_bytes()),
                  merged_legacy_duplicates=len(arcs), genkai_enriched_entries=len(primary),
                  genkai_new_senses=sum(len(t['detail']['senses']) for t in primary),
                  legacy_senses_preserved_in_archive=sum(len(a['previous_detail']['senses']) for a in arcs.values()),
                  entry_before=base['entry_after'],entry_after=base['entry_after']-len(arcs),
                  setsuyo_after=base['setsuyo_after'],genkai_senses_after=base['genkai_senses_after']+len(primary),
                  verification=dict(preview_rollback=True,commit_exit=0,post_commit_fresh_counts=True,
                    all_selected_details_documents_forms_exact=True,exact_legacy_archives=len(arcs),
                    all_old_and_new_anonymous_api_detail_in_transaction=len(arcs)+len(targets)),
                  batch_sha256=sha, **result)
    if args.complete:
        report.update(plan_sha256=plan, context='colima', source_pages_equal=759, new_setsuyo=0,
                      setsuyo_before=base['setsuyo_after'], genkai_senses_before=base['genkai_senses_after'],
                      setsuyo_updates=sum('headword_index' not in t['after']['detail'] and t['before'] != t['after'] for t in targets.values()),
                      preceding_corrected=sum(t['before']['detail'].get('original_text') != t['after']['detail'].get('original_text')
                                              for t in targets.values()))
    save_immutable(receipt, canonical(report))
    print(report, perf_counter()-start)


if __name__ == '__main__':
    main()
