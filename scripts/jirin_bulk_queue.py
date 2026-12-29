"""Classify the full Jirin inventory into original-image review queues."""
import argparse
from bisect import bisect_left
from collections import Counter, defaultdict
from pathlib import Path
from time import perf_counter
import json
import re

from kokusho_etl.storage import digest

GLYPH = re.compile(r'[〓□�]')
HEADING = re.compile(r'[\[「〔【（]([^\]」〕】）]{1,20})[\]」〕】）][（(][^）)]{1,6}[）)]')


def load_json(path):
    return json.loads(path.read_bytes())


def lines(path):
    with path.open() as stream:
        for line in stream:
            if line.strip():
                yield json.loads(line)


def raw_citations_match(row, text):
    references = row['citations']
    return bool(references) and all(
        c['page']==row['page'] and 0<=c['start']<c['end']<=len(text)
        and text[c['start']:c['end']]==c['quote'] and c.get('bbox')
        for c in references)


def classify(row, text, tier, next_start):
    if not raw_citations_match(row, text):
        return 'boundary', 'raw_ocr_span_or_geometry'
    citations = row['citations']
    senses = row['senses']
    if not senses or len(citations)<2:
        return 'boundary', 'missing_definition'
    if len(senses)!=1 or senses[0].get('label') is not None:
        return 'boundary', 'multiple_or_numbered_senses'
    body = senses[0]['definition_original']
    if HEADING.search(body):
        return 'boundary', 'heading_marker_in_definition'
    if not body.endswith('。'):
        return 'boundary', 'missing_sentence_terminator'
    if any(a['end']>b['start'] for a,b in zip(citations,citations[1:])):
        return 'boundary', 'ocr_ranges_out_of_order'
    if ''.join(c['quote'] for c in citations[1:])!=body.replace('\n',''):
        return 'boundary', 'definition_not_literal_to_spans'
    last = citations[-1]['end']
    if next_start is not None and next_start<last:
        return 'boundary', 'following_heading_inside_definition'
    if next_start is None or next_start-last>130:
        return 'boundary', 'following_heading_not_local'
    if GLYPH.search(row['headword']+(row['reading'] or '')+body):
        return 'difficult', 'undeciphered_character'
    if tier!='unique_noun':
        return 'difficult', 'no_unique_lexical_witness'
    if len(citations)>4 or len(body)>95:
        return 'difficult', 'long_definition'
    return 'priority', 'short_definition_with_unique_lexical_witness'


def duplicate_query(priority):
    def literal(value):
        return "'" + value.replace("'", "''") + "'"

    values=',\n'.join('('+','.join(map(literal,row))+')' for row in priority)
    if not values:
        return 'SELECT NULL WHERE false;\n'
    return f"""BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;
WITH targets(key,headword,reading) AS (VALUES {values}), existing AS MATERIALIZED (
    SELECT d.lexeme_id,d.detail FROM published.entry_rank r JOIN published.entry_details d USING(lexeme_id)
    WHERE r.sources ? '863016'
), matches AS (
    SELECT t.key,f.lexeme_id FROM targets t JOIN published.lookup_forms f
      ON f.match_key=published.word_key(t.headword) AND f.form_type='headword'
    JOIN existing e ON e.lexeme_id=f.lexeme_id AND e.detail->>'reading'=t.reading
    UNION SELECT t.key,e.lexeme_id FROM targets t JOIN existing e ON e.detail->>'extraction_id'=t.key
)
SELECT jsonb_build_object('candidate_id',key,'existing_entry_id',lexeme_id::text)
FROM matches ORDER BY key,lexeme_id;
COMMIT;
"""


def make_queue(base, delta, triage, raw_pages, output):
    start=perf_counter()
    old=load_json(base)
    new=load_json(delta)['entries']
    items={r['id']:(origin,r) for origin,batch in [('old',old),('new',new)] for r in batch}
    if len(items)!=len(old)+len(new):
        raise ValueError('Duplicate Jirin candidate ID')
    lexicon={}
    for tier in ('unique_noun','lexical_match','no_lexical_match','bad_glyph'):
        source=triage/f'{tier}.jsonl'
        if not source.is_file():
            continue
        for row in lines(source):
            key=row['id']
            if key in lexicon or key not in items or row['status']!='unverified_machine_candidate':
                raise ValueError(f'Invalid candidate in lexical triage: {key}')
            lexicon[key]=tier
    raw={p['page']:p['text'] for p in lines(raw_pages)}
    starts=defaultdict(set)
    for _,row in items.values():
        citations=row['citations']
        if citations:
            first=citations[0]
            page=row['page']
            if first['page']==page and raw[page][first['start']:first['end']]==first['quote']:
                starts[page].add(first['start'])
    starts={page:sorted(values) for page,values in starts.items()}
    output.mkdir(exist_ok=False, parents=True)
    counts=Counter()
    priority=[]
    with (output/'queue.jsonl').open('w') as stream:
        for key,(origin,row) in items.items():
            page=row['page']
            citations=row['citations']
            positions=starts.get(page,[])
            heading_end=citations[0]['end'] if citations else 0
            after=bisect_left(positions,heading_end)
            following=positions[after] if after<len(positions) else None
            tier=lexicon.get(key)
            route,reason=classify(row,raw[page],tier,following)
            counts[route,reason]+=1
            result=dict(id=key,page=page,origin=origin,headword=row['headword'],reading=row['reading'],
                        route=route,reason=reason,lexical_tier=tier,
                        prior_review_reference=tier is None,status='unverified_machine_candidate')
            if route=='priority':
                result.update(heading=citations[0],definition=citations[1:],following_heading_start=following)
                priority.append((key,row['headword'],row['reading']))
            stream.write(json.dumps(result,ensure_ascii=False,separators=(',',':'))+'\n')

    totals=Counter()
    for (route,_),count in counts.items():
        totals[route]+=count
    assert sum(totals.values())==len(items)
    (output/'duplicate-check.sql').write_text(duplicate_query(priority))
    report=dict(status='classified',candidates=len(items),old=len(old),new=len(new),
                prior_review_references=len(items)-len(lexicon),routes=dict(totals),
                reasons={f'{route}:{reason}':count for (route,reason),count in sorted(counts.items())},
                source_sha256={p.name:digest(p.read_bytes()) for p in (base,delta,raw_pages,triage/'triage.json')},
                elapsed_seconds=perf_counter()-start)
    (output/'summary.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path,default=Path('data/processed/jirin-geometry-candidates.json'))
    parser.add_argument('--delta',type=Path,required=True)
    parser.add_argument('--triage',type=Path,required=True)
    parser.add_argument('--raw-pages',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    print(json.dumps(make_queue(args.base,args.delta,args.triage,args.raw_pages,args.output),ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
