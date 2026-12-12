"""Account once for each paid or local request across a print recovery chain."""
import argparse
from collections import Counter
import json
from pathlib import Path

from kokusho_etl.langextract.runtime import ROOT,read_run,statistics,validate_run
from kokusho_etl.langextract.printed_report import report
from kokusho_etl.storage import digest


def measurements(identity):
    plan=read_run(identity)['plan']
    if plan['profile']['input_kind']!='ordered_ocr' or not (ROOT/identity/'complete.json').exists():
        raise ValueError('A completed layout run is required')
    phases=[]
    for key in [step['parent'] for step in plan.get('recovery',[])]+[identity]:
        meters=statistics(key)
        directory=ROOT/key
        failures=[json.loads(p.read_bytes())['error_class'] for p in directory.glob('chunks/*/failures/*.json')]
        phases.append(dict(usage=meters,completed=(directory/'complete.json').is_file(),
                           processing_failures=dict(Counter(failures))))
    totals={k:sum(phase['usage'][k] for phase in phases)
            for k in ('successful_requests','failed_attempts','input_tokens_measured',
                      'output_tokens_measured','request_seconds','usage_unavailable_requests')}
    # An HTTP success with unparseable JSON is still metered.
    totals['transport_successes']=totals.pop('successful_requests')
    totals['processing_failures']=sum(sum(p['processing_failures'].values()) for p in phases)
    totals['estimated_usd']=None
    totals['note']='Measured request time includes queueing. Local energy cost unknown. No charge is assumed for reused checkpoints.'
    s=validate_run(identity)
    result=json.loads((ROOT/identity/'validation'/(s['report_id']+'.json')).read_bytes())
    images=report(identity)
    release=None
    for path in sorted((ROOT/identity/'publication').glob('*.json')):
        p=json.loads(path.read_bytes())
        if p['status']=='published' and not p.get('replayed'):
            release=p
    return dict(run_id=identity,profile=plan['profile']['version'],model=plan['settings']['model'],
        langextract_version=plan['langextract_version'],source_pages=[dict(url=p['source_url'],
        ocr_sha256=p['printed_layout']['ocr_sha256'],image_sha256=p['printed_layout']['image_sha256'],
        ordered_sha256=p['input_sha256']) for p in plan['pages']],validation=s,
        validation_errors=dict(Counter(e['reason'] for e in result['errors'])),
        raw_outputs=[dict(chunk_id=w['id'],sha256=digest((ROOT/identity/'chunks'/w['id']/'raw.jsonl').read_bytes()))
                     for w in plan['windows']],image_checks=images,publication=release,phases=phases,totals=totals)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--run',required=True)
    parser.add_argument('--output',required=True)
    args=parser.parse_args()
    result=measurements(args.run)
    with Path(args.output).open('x') as handle:
        json.dump(result,handle,ensure_ascii=False,indent=2)
        handle.write('\n')
    print(json.dumps(result['totals'],ensure_ascii=False))
