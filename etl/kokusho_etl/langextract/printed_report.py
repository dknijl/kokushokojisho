"""Offline, per-candidate comparison of ordered lines, NDL OCR and raw LX."""
import json
from pathlib import Path

from ..storage import canonical, digest, save_immutable
from .image_page import verify_responses
from .printed_layout import CONFIG
from .printed_review import compare
from .runtime import ROOT, read_run, statistics, validate_run


def report(identity, root=ROOT):
    plan = read_run(identity,root)['plan']
    if plan['profile'].get('input_kind') != 'ordered_ocr':
        raise ValueError('Expected ordered OCR')
    directory = root/identity
    validation = validate_run(identity,root)
    completed = [w for w in plan['windows'] if (directory/'chunks'/w['id']/'raw.jsonl').is_file()]
    verify_responses({'windows':completed,'profile':plan['profile']},directory)
    result = json.loads((directory/'validation'/(validation['report_id']+'.json')).read_bytes())
    entries,holds,checks = compare(plan['pages'],result['entries'])
    hold_by_start = {h['candidate']['start']:h['reason'] for h in holds}
    layout = json.loads(CONFIG.read_bytes())[plan['profile']['source_id']]
    folder = Path('data/processed')/layout['folder']
    target = folder/identity
    pages = []
    for page in plan['pages']:
        original = folder/f"{page['page']}.jpg"
        if digest(original.read_bytes()) != page['printed_layout']['image_sha256']:
            raise ValueError('Image changed since extraction')
        rows = []
        pending = checks[page['id']].copy()
        for entry in result['entries']:
            span = entry['source_segments'][0]
            if span['page_id'] != page['id']:
                continue
            start = span['char_start']
            check = pending.pop(start,None)
            rows.append(dict(start=start,end=span['char_end'],quote=entry['raw_text'],
                fields={k:[v['text'] for v in vs] for k,vs in entry['fields'].items() if vs},
                status=hold_by_start.get(entry['start'],'matched'),check=check,
                alignment=entry.get('alignment_method','langextract')))
        for start,check in pending.items():
            rows.append(dict(start=start,end=start+len(check['quote']),status='no_match',check=check))
        pages.append(dict(number=page['page'],image='../'+original.name,source=page['source_url'],
            raw=page['raw_text'],layout=page['printed_layout'],rows=sorted(rows,key=lambda r:r['start'])))
    metrics = dict(missing_chunks=validation['missing_chunks'],output_candidates=len(result['entries']),image_checks=sum(len(c) for c in checks.values()),
        copied_examples=sum(e['reason']=='few_shot_quote_outside_input' for e in result['errors']),
        eligible=len(entries),held=len(holds),validation_errors=len(result['errors']),
        uncovered=len(result['uncovered']),human_evaluation='not_evaluated')
    if plan['profile']['dictionary']=='genkai':
        from .genkai_binding import load_catalog,index_coverage
        metrics['index_coverage']=index_coverage(result['entries'],load_catalog(plan['profile']),
                                                  [p['page'] for p in plan['pages']])
    data = dict(title=plan['pages'][0]['source']['title'],pages=pages,run_id=identity,metrics=metrics,
                usage=statistics(identity,root),validation=validation,errors=result['errors'],
                uncovered=result['uncovered'],examples=plan['profile']['examples'])
    payload = canonical(data)
    snapshot = target/('comparison-'+digest(payload)+'.json')
    save_immutable(snapshot,payload)
    template = Path('config/extraction/printed-report.html').read_text()
    html = template.replace('{{snapshot}}',snapshot.name).replace('{{run}}',identity)
    (target/'index.html').write_text(html.replace('/*REPORT*/',payload.decode().replace('<','\\u003c')))
    return {'report':str(target/'index.html'),**metrics}
