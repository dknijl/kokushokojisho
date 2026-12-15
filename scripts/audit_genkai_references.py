"""Check literal pointers in published LangExtract senses against the pinned index.

No discovery of entries, inferred readings, automatic retargeting or DB writes.
"""
import json
from collections import Counter,defaultdict
from pathlib import Path

from kokusho_etl.langextract.corpus import load_profile
from kokusho_etl.langextract.genkai_binding import load_catalog
from kokusho_etl.langextract.runtime import ROOT,read_run
from kokusho_etl.storage import canonical,digest


def direct_pointer(text):
    """Only a standalone cross-reference, never a quotation within an explanation."""
    if not text.endswith('ヲ見ヨ。'):
        return None
    term=text.removesuffix('ヲ見ヨ。').removesuffix('、').removesuffix('ノ條')
    if not term or term in ('其','其條') or any(c in term for c in '。、〔〕「」()ー〇 '):
        return None
    return term


def check_proposal(review,row,slots,image_sha,index):
    if (review['status']!='ai_unreviewed' or review['image_sha256']!=image_sha
            or row['record_sha256']!=review['record_sha256'] or row['quote']!=review['original']
            or row['targets'] or index.get(direct_pointer(review['proposed']))!={review['target']}):
        raise ValueError('Review no longer matches the facsimile, source or index')
    for crop in [dict(index_id=row['index_id'],xyxy=review['glyph_xyxy']),*review['compare']]:
        slot=slots[crop['index_id']]
        x,y,r,b=slot['xyxy']
        i,j,u,v=crop['xyxy']
        if not (x<=i<u<=r and y<=j<v<=b) or ('glyph' in crop and
                not any(crop['glyph'] in text for text in slot['reading'])):
            raise ValueError('Review crop outside the cited heading')


def page_references(evidence,index,reviews):
    run=evidence['run_id']
    page,=read_run(run)['plan']['pages']
    image_sha=page['lineage']['image_sha256']
    if digest((ROOT.parent/'genkai-992954'/f"{page['page']}.jpg").read_bytes())!=image_sha:
        raise ValueError('Changed facsimile')
    slots={s['index_id']:s for s in page['lineage']['slots']}
    published={r['record_sha256']:r for r in evidence['rows'] if r['status']=='provisional'}
    if len(published)!=evidence['publication']['entries']:
        raise ValueError('Missing publication evidence')
    for line in (ROOT/run/'entries.jsonl').read_bytes().splitlines():
        record=json.loads(line)
        sha=record.pop('record_sha256')
        if digest(canonical(record))!=sha:
            raise ValueError('Changed extraction')
        if sha not in published:
            continue
        item=published.pop(sha)
        if item['transcription']!=record['raw_text']:
            raise ValueError('Mismatched transcription')
        for value in record['fields']['definition']:
            term=direct_pointer(value['text'])
            if not term:
                continue
            span,=value['source_segments']
            start,end=span['char_start'],span['char_end']
            if (span['page_id']!=page['id'] or not item['start']<=start<end<=item['end']
                    or page['raw_text'][start:end]!=value['text'] or span['raw_text']!=value['text']):
                raise ValueError('Reference outside the extracted sense')
            targets=sorted(index.get(term,()))
            key=item['index_id']
            row=dict(index_id=key,entry_id=item['entry_id'],record_sha256=sha,run_id=run,
                     source=span['source_url'],range=[start,end],quote=value['text'],
                     region=span['image_region'],term=term,targets=targets,
                     status='missing' if not targets else 'unique' if len(targets)==1 else 'ambiguous')
            if key in reviews:
                check_proposal(reviews[key],row,slots,image_sha,index)
                row['pending_review']=reviews[key]
            yield row
    if published:
        raise ValueError('Incomplete coverage of published entries')


def audit():
    catalog=load_catalog(load_profile('genkai'))
    index=defaultdict(set)
    for item in catalog['entries']:
        for text in [item['reading'],*item['headwords']]:
            index[text].add(item['key'])
    reviews=json.loads(Path('config/extraction/genkai-reference-review.json').read_bytes())
    rows=[]
    pages=[]
    from kokusho_etl.genkai_drafts import genkai_ledgers
    for path in genkai_ledgers():
        evidence=json.loads(path.read_bytes())
        if not evidence.get('summary',{}).get('index_rows'):
            continue
        if path.name.endswith('-section.json'):
            pages.append(int(path.stem.split('-')[1]))
        rows.extend(page_references(evidence,index,reviews))
    if set(reviews)!={row['index_id'] for row in rows if row.get('pending_review')}:
        raise ValueError('Missing source of pending correction')
    return dict(scope='Direct pointers in published Genkai image spreads. Exact index candidates only.',
                index_sha256=catalog['sha256'],pages=pages,counts=Counter(r['status'] for r in rows),
                database_written=False,rows=rows)


if __name__=='__main__':
    result=audit()
    Path('docs/evidence/genkai-references.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(result['pages'],result['counts'])
