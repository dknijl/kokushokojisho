"""Publish only verified additions, never replace an existing definition."""
import argparse
from datetime import datetime
import json
import subprocess

from scripts.publish_genkai_partitions import execute, render, validate_target
from scripts.scan_review import ROOT, digest, load_json, require, save_immutable
from kokusho_etl.storage import canonical


def fetch(ids, qa):
    host, db = ('kojimaru-editorial-qa','kojimaru_editorial_qa') if qa else ('kojimaru-db-1','kokusho')
    sql = f"""
    BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;
    SELECT jsonb_build_object('id',d.lexeme_id::text,'detail',d.detail,'document',to_jsonb(e),
      'forms',coalesce((SELECT jsonb_agg(to_jsonb(f) ORDER BY surface,form_type,conjugation NULLS FIRST)
      FROM published.lookup_forms f WHERE f.lexeme_id=d.lexeme_id),'[]'::jsonb),
      'examples',coalesce((SELECT jsonb_agg(to_jsonb(x) ORDER BY example_id)
      FROM published.example_documents x WHERE x.lexeme_id=d.lexeme_id),'[]'::jsonb))
    FROM published.entry_details d JOIN published.entry_documents e USING (lexeme_id)
    WHERE d.lexeme_id IN ({','.join(str(int(i)) for i in ids)}) ORDER BY d.lexeme_id;
    SELECT jsonb_build_object('source_id',source_id,'page',page,'sha',md5(raw_text),
      'source_url',source_url,'canvas_id',canvas_id) FROM published.ocr_pages
    WHERE source_id IN ('992954','3439535') ORDER BY source_id,page;
    COMMIT;
    """
    out = subprocess.check_output(['docker','--context','colima','exec','-i',host,'psql','-XqAt',
                                   '-v','ON_ERROR_STOP=1','-U','postgres','-d',db], input=sql.encode())
    rows = list(map(json.loads, out.splitlines()))
    return {r['id']:r for r in rows if 'id' in r}, [r for r in rows if 'page' in r]


def baseline(v):
    path = ROOT/f'dot-production-promotion-v{v}-20261226.json'
    base = load_json(path)
    require(base['database']=='kokusho' and base['verification']['commit_exit']==0 and base['qa_version']==v,
            'Unverified public release')
    for label in ('redirects-20261226','withdrawal-20261227','jirin-additions-20261226','jirin-followup-20261227'):
        extra = ROOT/f'dot-production-promotion-v{v}-{label}.json'
        if extra.exists():
            row = load_json(extra)
            require(row['previous_receipt_sha256']==digest(path.read_bytes()) and row['entry_before']==base['entry_after']
                    and row['verification']['commit_exit']==0 and row['database']=='kokusho', 'Broken public chain')
            base.update(row)
            path = extra
    return base, digest(path.read_bytes())


def verified(v, chain):
    audit = load_json(ROOT/f'codex-verified-chain-v{chain}.json')
    require(audit['status']=='passed' and audit['steps'][0]['scope']=='full', 'Unverified QA chain')
    steps = {s['version']:s for s in audit['steps']}
    for n in (v-1, v):
        for name, sha in steps[n]['sha256'].items():
            require(digest((ROOT/name).read_bytes())==sha, name)
    report = load_json(ROOT/f'codex-registration-replayed-v{v}.json')
    require(report['status']=='verified' and report['registered'] and not any(report[k] for k in
            ('conflicts','enriched','redirects','withdrawn','indexed_tail_archives')), 'Not an additive release')
    return report


def collect(pins):
    qa, pages = fetch(pins, True)
    public, before = fetch(pins, False)
    require(pages == before and pages and qa.keys()==pins.keys(), 'Source or target changed')
    targets = {}
    for i, pin in pins.items():
        row = qa[i]
        detail = row['detail']
        require(row['id']==detail['id']==str(row['document']['lexeme_id']) and not row['examples']
                and all(str(f['lexeme_id'])==i for f in row['forms']) and detail['extraction_id']==pin['key']
                and detail['machine_extraction']['engine']=='editorial-registration'
                and digest(canonical(detail))==pin['detail_sha256'], i)
        if pin['key'].startswith('GENKAI:'):
            validate_target(public[i],row,pin,True)
            targets[i] = dict(before=public[i], after=row)
        else:
            require(pin['key'].startswith('3439535_') and i not in public and
                    detail['machine_extraction']['citations'][0]['source_id']=='3439535', i)
            targets[i] = dict(after=row)
    return targets, pages


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('version', type=int)
    parser.add_argument('--chain', type=int)
    parser.add_argument('--apply')
    args = parser.parse_args()
    v = args.version
    receipt = ROOT/f'dot-production-promotion-v{v}-20261226.json'
    require(not receipt.exists(), 'Already published')
    base, previous = baseline(v-1)
    report = verified(v, args.chain or v)
    prior = load_json(ROOT/f'codex-registration-replayed-v{v-1}.json')
    require(prior['plan_sha256']==base['plan_sha256']
            and sorted(report['retained'],key=lambda r:r['id'])==sorted(
                prior['registered']+prior['retained']+prior['enriched'],key=lambda r:r['id']), 'Baseline changed')
    pins = {r['id']:r for r in report['registered']}
    targets, pages = collect(pins)
    sql = render({}, targets, pages, base)
    sha = digest(sql.encode())
    folder = ROOT / f'delta-v{v}-{sha[:16]}'
    save_immutable(folder/'batch.sql',(sql+'ROLLBACK;\n').encode())
    if not args.apply:
        result = execute(sql+'ROLLBACK;')
        save_immutable(folder/'preview.json',canonical(dict(sha256=sha,**result)))
        print('Rolled back',len(targets),sha)
        return
    require(args.apply==sha==load_json(folder/'preview.json')['sha256'], 'Changed preview')
    execute(sql+'COMMIT;')
    actual, sources = fetch(pins,False)
    require(actual=={i:t['after'] for i,t in targets.items()} and sources==pages, 'Post-commit mismatch')
    new = sum('before' not in t for t in targets.values())
    count = len(pins)-new
    result = dict(created_at=datetime.now().astimezone().isoformat(),database='kokusho',container='kojimaru-db-1',
                  context='colima',operator='Codex',qa_version=v,plan_sha256=report['plan_sha256'],
                  previous_receipt_sha256=previous,new_setsuyo=new,genkai_enriched_entries=count,
                  genkai_new_senses=sum(t['sense_count'] for t in pins.values() if t['key'].startswith('GENKAI:')),
                  entry_before=base['entry_after'],entry_after=base['entry_after']+new,
                  setsuyo_before=base['setsuyo_after'],setsuyo_after=base['setsuyo_after']+new,
                  genkai_senses_before=base['genkai_senses_after'],genkai_senses_after=base['genkai_senses_after']+count,
                  batch_sha256=sha,source_pages_equal=len(pages),verification=dict(preview_rollback=True,commit_exit=0,
                  all_selected_details_documents_forms_exact=True,anonymous_details_in_transaction=len(pins)))
    save_immutable(receipt,canonical(result))
    print(result)


if __name__=='__main__':
    main()
