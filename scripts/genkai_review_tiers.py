"""Display original OCR in reading order, beside independent index anchors.

No page text or dictionary fields are filled from these suggestions.
"""
import argparse
import json
from pathlib import Path
from kokusho_etl.langextract.corpus import load_profile,source_pages
from kokusho_etl.langextract.printed_layout import CONFIG,prepare,reorder
from kokusho_etl.langextract.genkai_binding import load_catalog
from kokusho_etl.storage import digest
if __package__:
    from .genkai_locations import locate,estimate
else:
    from genkai_locations import locate,estimate


def preview(raw,folder,leaves=None,revision=None):
    """Try a spread before registering it. Never change publication inputs."""
    key=str(raw['page'])
    layout=dict(spreads={key:estimate(raw['line_regions']) if leaves is None else leaves},
                images={key:digest((folder/f'{key}.jpg').read_bytes())},
                box_order={key:revision})
    return reorder(raw,layout)


def regions(page):
    layout=page['printed_layout']
    yield json.dumps(dict(page=page['page'],image_sha256=layout['image_sha256'],
        ocr_sha256=layout['ocr_sha256'],section_boxes=len(layout['ocr_regions']),
        leaves=layout['leaves'],excluded=layout['excluded']))
    for line in layout['mapping']:
        for box in line['ocr_boxes']:
            yield region(layout,line['tier'],line['start'],box)
    for box in layout['excluded']:
        yield region(layout,'outside','-',box)


def region(layout,tier,start,box):
    a,b,*rect=layout['ocr_regions'][box]
    return ' '.join(map(str,[tier,start,box,*rect,layout['ocr'][a:b]]))


def tiers(n,*,show_regions=False,trial=False,leaves=None,revision=None):
    profile=load_profile('genkai')
    raw,=source_pages(profile,[n])
    if trial:
        folder=Path('data/processed')/json.loads(CONFIG.read_bytes())['992954']['folder']
        ordered=preview(raw,folder,leaves,revision)
    else:
        _,(ordered,)=prepare(profile,[raw])
    if show_regions:
        yield from regions(ordered)
        return
    layout=ordered['printed_layout']
    entries=[e for e in load_catalog(profile)['entries'] if e['page']==n]
    positions=locate(raw,entries,layout['leaves'],layout.get('box_order'))
    offsets={i:r['start'] for r in layout['mapping'] for i in r['ocr_boxes']}
    headings=[[] for _ in range(6)]
    for entry,pos in zip(entries,positions,strict=True):
        assert entry['key']==pos['index_id']
        offset=offsets.get(pos.get('box'),'?')
        kana=entry['reading']
        form='/'.join(h for h in entry['headwords'] if h!=kana)
        headings[pos['tier']].append(f"{offset}:{kana}:{entry['part_of_speech']}:{form}")
    for i,group in enumerate(headings):
        lines=[f"[{r['start']}]"+ordered['raw_text'][r['start']:r['end']]
               for r in layout['mapping'] if r['tier']==i]
        yield ' '.join(group)+'\n'+''.join(lines)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('page',type=int)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--tier',type=int,choices=range(6))
    mode.add_argument('--regions',action='store_true',help='Show box IDs, rectangles and excluded OCR')
    parser.add_argument('--preview',action='store_true',help='Inspect an unregistered image without writing')
    parser.add_argument('--leaves',type=json.loads,help='JSON boundaries for preview, default estimated')
    parser.add_argument('--revision',type=Path,help='OCR hash and inspected permutations for preview')
    args=parser.parse_args()
    if (args.leaves is not None or args.revision) and not args.preview:
        parser.error('--leaves and --revision require --preview')
    revision=json.loads(args.revision.read_bytes()) if args.revision else None
    for i,block in enumerate(tiers(args.page,show_regions=args.regions,trial=args.preview,
                                   leaves=args.leaves,revision=revision)):
        if args.tier in (i,None):
            print(block)
