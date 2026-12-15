"""Development agreement with AI readings. Never writes to the dictionary or human gold."""
from hashlib import sha256
import json
from pathlib import Path
from kokusho_etl.genkai_drafts import apply_margin_receipts
if __package__:
    from .extraction_reports import REPORTS
else:
    from extraction_reports import REPORTS

BASELINES={
    '3438234':'iroha-middle-3-baseline',
    '3439535':'setsuyo-101-102-baseline',
    '992954':'genkai-98-100-baseline',
    '863016':'jirin-parser-baseline-20261212',
}


def head_scores(matches, predictions, references):
    return dict(matches=matches,predictions=predictions,references=references,
                precision=matches/predictions if predictions else None,
                recall=matches/references if references else None,
                f1=2*matches/(predictions+references) if predictions+references else None)


def exact_ocr_coverage(rows, candidates, page):
    """Compare all cited OCR code points, independent of corrected reading order."""
    def offsets(spans):
        return {i for span in spans for i in range(span['start'], span['end'])}

    matches = 0
    for row, entries in zip(rows, candidates, strict=True):
        expected = offsets(row['boxes'])
        if not expected:
            continue
        for entry in entries:
            citations = entry['citations']
            if (all(c['page'] == page for c in citations)
                    and offsets(citations) == expected):
                matches += 1
                break
    return head_scores(matches, sum(map(len, candidates)), len(rows))


def variant_agreement(rows):
    """Count ordered printed alternatives only where the image supplies them."""
    correct=total=0
    for row in rows:
        expected=row.get('expected_fields',{}).get('variants')
        if not expected:
            continue
        total+=1
        predictions=row['predictions']
        if predictions and all(p['attributes']==predictions[0]['attributes'] for p in predictions):
            attrs=predictions[0]['attributes']
            correct+=int(attrs.get('headword')==row['headword'] and attrs.get('variants')==expected)
    return [correct,total]


def first_pass(evidence):
    """Compare the original run before slot retries, never a later successful run."""
    first=(evidence.get('same_input_trials') or evidence.get('parents') or [evidence])[0]
    metrics=first.get('metrics')
    if not metrics:
        return None
    return dict(run_id=first['usage']['run_id'],
                spurious_readings=metrics['spurious_readings'],eligible=metrics['eligible'],
                intervals_exact=[metrics['aligned'],metrics['slots']],
                head_reading_pairs=[metrics['pair_matches'],metrics['explicit_readings']],
                headwords=[metrics['head_matches'],metrics['clear']])


def split_publications(name, evidence):
    """Count releases of held records without counting their predictions twice."""
    if not (name.startswith('genkai-') and name.endswith('-section')):
        return 0
    held = {r['record_sha256']: r for r in evidence.get('rows', []) if r.get('publication_hold')}
    count = 0
    for path in sorted(Path('docs/evidence').glob(name.removesuffix('section')+'split-*.json')):
        split = json.loads(path.read_bytes())
        release = split['publication']
        if (split['run_id'] != evidence['run_id'] or release['run_id'] != split['run_id']
                or release['status'] != 'published' or release['entries'] != 2
                or len(split['rows']) != 2 or release['errors']
                or release['entry_ids'] != [r['entry_id'] for r in split['rows']]):
            raise ValueError('Invalid split receipt')
        for row in split['rows']:
            original = held.pop(row['record_sha256'], None)
            if (not original or row['prior_hold'] != original['publication_hold']
                    or any(row[k] != original[k] for k in ('index_id','transcription','boxes'))):
                raise ValueError('Unknown or repeated split prediction')
            count += 1
    return count


def compare(name,folder):
    evidence=json.loads(Path('docs/evidence',name+'.json').read_bytes())
    if 'metrics' not in evidence:
        return None
    run=evidence['run_id']
    root=Path('data/processed',folder,run)
    raw=next(p.read_bytes() for p in sorted(root.glob('comparison-*.json'))
             if json.loads(p.read_bytes())['metrics']==evidence['metrics'])
    report=json.loads(raw)
    assert report['run_id']==run
    pid,_,n=report['source_url'].rstrip('/').split('/')[-3:]
    file=f'genkai-{n}-baseline' if pid=='992954' and int(n)>=101 else BASELINES[pid]
    path=Path('data/reviews',file+'.json')
    baseline=json.loads(path.read_bytes())
    assert baseline['source_id']==pid
    assert any(p['page_id']==pid+'_'+n and p['input_sha256']==report['lineage']['ocr_sha256']
               for p in baseline['pages'])
    # Match the first cited OCR codepoint to a single image slot. Do not
    # borrow an identical headword from another part of the page.
    rows=[r for r in report['rows'] if not r['hold'] and '〓' not in r['text']]
    candidates=[[] for _ in rows]
    for entry in baseline['raw_predictions']:
        c=entry['citations'][0]
        if c['page']!=int(n):
            continue
        found=[i for i,r in enumerate(rows) if any(b['start']<=c['start']<b['end'] for b in r['boxes'])]
        if len(found)==1:
            candidates[found[0]].append(entry)
    hits=sum(any(e['headword']==r['headword'] for e in entries)
             for entries,r in zip(candidates,rows,strict=True))
    # A merged response is a false positive and leaves both reference
    # intervals missing. Exclude only predictions wholly inside a held slot.
    held=[r for r in report['rows'] if r['hold'] or '〓' in r['text']]
    predictions=sum(not any(r['start']<=v['start']<v['end']<=r['end'] for r in held)
                    for v in report['predictions'])
    assert predictions>=sum(r['head_match'] for r in rows)
    m=evidence['metrics']
    assert len(rows)==m['clear']
    plan=json.loads(Path('data/processed/langextract',run,'plan.json').read_bytes())['plan']
    stages=[p['usage'] for p in evidence.get('parents',[])]+[evidence['usage']]
    if [u['run_id'] for u in stages]!=[r['parent'] for r in plan.get('recovery',[])]+[run]:
        raise ValueError('Missing inference stage for '+name)
    trials=evidence.get('interrupted_trials',[])
    if trials:
        if any(not t['interrupted'] or t['reused'] or t['usage']['run_id']!=t['run_id'] for t in trials):
            raise ValueError('Expected independent, interrupted model trials')
        stages=[t['usage'] for t in trials]+stages
        if len({u['run_id'] for u in stages})!=len(stages):
            raise ValueError('Interrupted trial counted twice')
    if evidence.get('same_input_trials'):
        if plan.get('recovery'):
            raise ValueError('Overlapping trial and recovery histories')
        stages=[t['usage'] for t in evidence['same_input_trials']]+stages
        if len({u['run_id'] for u in stages})!=len(stages):
            raise ValueError('Duplicate inference trial')
    extra={}
    margins=apply_margin_receipts(Path('docs/evidence',name+'.json'),evidence)
    if margins:
        extra['margin_publications']=margins
    released=split_publications(name,evidence)
    if released:
        extra['split_publications']=released
    if 'parent_interval' in evidence:
        extra['parent_interval']=evidence['parent_interval']
    return dict(run_id=run,dictionary=plan['profile']['dictionary'],source=report['source_url'],**extra,
                reference='AI image transcription, development sample',
                stages=stages,first_pass=first_pass(evidence),
                published=evidence['publication']['entries']+evidence.get('retained_entries',0)+released+margins,
                head_reading_pairs=[m['pair_matches'],m['explicit_readings']],
                spurious_readings=m['spurious_readings'],
                assisted_intervals=len(report.get('assisted_intervals', [])),
                comparison_sha256=sha256(raw).hexdigest(),baseline=str(path),
                baseline_sha256=sha256(path.read_bytes()).hexdigest(),
                clear_headwords=head_scores(m['head_matches'],predictions,len(rows)),
                ocr_parser_anchored_headwords=head_scores(hits,sum(map(len,candidates)),len(rows)),
                ocr_parser_exact_coverage=exact_ocr_coverage(rows,candidates,int(n)),
                reading_exact=[m['reading_matches'],m['explicit_readings']],
                variant_lists_exact=variant_agreement(rows),
                definition_lists_exact=[sum(r['definition_match'] for r in rows if r.get('definition')),
                                        sum(bool(r.get('definition')) for r in rows)],
                intervals_exact=[m['aligned'],m['slots']],missing=m['missing'],
                ungrounded=[m['ungrounded'],m['outputs']],all_fields=[m['field_matches'],m['slots']],
                held=m['held'],usage=evidence.get('cumulative_usage',evidence['usage']))


def summarize(samples):
    """Micro-average final predictions over distinct pages, charging each stage once."""
    pages=[s for s in samples if 'parent_interval' not in s]
    if len({s['source'] for s in pages})!=len(pages):
        raise ValueError('Multiple assessments of the same page')
    sources={(p['dictionary'],p['source']) for p in pages}
    rechecks=[s for s in samples if 'parent_interval' in s]
    if any((s['dictionary'],s['source']) not in sources for s in rechecks):
        raise ValueError('Entry recheck has no page assessment')
    intervals=set()
    for sample in rechecks:
        region=sample['parent_interval']
        key=sample['source'],region['start'],region['end']
        if key in intervals:
            raise ValueError('Duplicate entry recheck')
        intervals.add(key)
    result={}
    for name in sorted({s['dictionary'] for s in samples}):
        rows=[s for s in pages if s['dictionary']==name]
        retries=[s for s in rechecks if s['dictionary']==name]
        stages={}
        for row in rows+retries:
            for stage in row['stages']:
                if stages.setdefault(stage['run_id'],stage)!=stage:
                    raise ValueError('Conflicting usage for one inference run')
        runs=list(stages.values())
        usage={key:sum(u[key] for u in runs) for key in (
            'successful_requests','failed_attempts','input_tokens_measured','output_tokens_measured',
            'request_seconds','invocation_wall_seconds_measured','usage_unavailable_requests')}
        usage['possible_unrecorded_requests']=any(u['possible_unrecorded_requests'] for u in runs)
        usage['estimated_usd']=None
        billed=[u for u in runs if u['successful_requests'] or u['failed_attempts']]
        if (billed and not usage['possible_unrecorded_requests'] and not usage['usage_unavailable_requests']
                and all(u['estimated_usd'] is not None for u in billed)):
            usage['estimated_usd']=sum(u['estimated_usd'] for u in billed)
        totals={key:sum(s[key] for s in rows) for key in (
            'assisted_intervals','published','held','missing','spurious_readings')}
        if retries:
            # Count actual requests and newly released IDs, never a second reference page.
            totals['recheck_publications']=sum(s['published'] for s in retries)
            totals['published']+=totals['recheck_publications']
        initial=[s['first_pass'] for s in rows if s['first_pass'] is not None]
        totals['first_pass']=dict(samples=len(initial),unavailable=len(rows)-len(initial))
        for key in ('spurious_readings','eligible'):
            if initial and all(key in m for m in initial):
                totals['first_pass'][key]=sum(m[key] for m in initial)
        for key in ('headwords','head_reading_pairs','intervals_exact'):
            totals['first_pass'][key]=[sum(m[key][i] for m in initial) for i in range(2)]
        for key in ('clear_headwords','ocr_parser_anchored_headwords','ocr_parser_exact_coverage'):
            totals[key]=head_scores(*(sum(s[key][k] for s in rows)
                                     for k in ('matches','predictions','references')))
        for key in ('head_reading_pairs','reading_exact','definition_lists_exact','variant_lists_exact',
                    'intervals_exact','ungrounded','all_fields'):
            totals[key]=[sum(s[key][i] for s in rows) for i in range(2)]
        seconds=usage['invocation_wall_seconds_measured']
        result[name]=dict(samples=len(rows),runs=len(runs),usage=usage,**totals,
            intervals_per_second=totals['intervals_exact'][1]/seconds if seconds and not usage['possible_unrecorded_requests'] else None)
    return result


if __name__=='__main__':
    results={name:r for _,name,folder in REPORTS if (r:=compare(name,folder))}
    for name,r in results.items():
        print(name,'OCR heads',r['ocr_parser_anchored_headwords'],
              'OCR coverage',r['ocr_parser_exact_coverage'],'LX fields',r['all_fields'])
    Path('docs/evidence/image-sample-comparison.json').write_text(json.dumps(dict(
        independent_human_review=False,
        scope='Clear slots only for headwords. OCR baseline restricted to first citation in one clear OCR box group. Coverage compares the entire set of cited OCR code point positions to the reference boxes, independent of order and spelling. Different inputs. Assisted intervals use image boundaries in the prompt. No full-page recall inference.',
        dictionaries=summarize(list(results.values())),samples=results),ensure_ascii=False,indent=2)+'\n')
