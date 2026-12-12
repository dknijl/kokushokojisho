"""Order NDL boxes inside image-checked right/left leaves and horizontal tiers.

The output is an OCR derivative. Every character uses its original line's box,
and an explicit mapping back to the unmodified provider text.
"""
import json
from pathlib import Path
from ..storage import digest

CONFIG = Path('config/extraction/printed-layout.json')


def tier_position(region,leaves):
    _,_,l,t,r,b=region
    cx,cy=(l+r)/2,(t+b)/2
    for leaf,(left,right,top,mid,low,foot,dy,dx) in enumerate(leaves):
        x=cx-(cy-top)*dx
        y=cy-(x-left)*dy
        if not left<=x<right or not top<=y<foot:
            continue
        tier=leaf*3+int(y>=mid)+int(y>=low)
        return tier,x,y


def ordered_boxes(regions,leaves):
    # Group fragments of a single print column before ordering top-to-bottom.
    bands=[[] for _ in range(6)]
    outside=[]
    for i,box in enumerate(regions):
        location=tier_position(box,leaves)
        if location is None:
            outside.append(i)
        else:
            band,x,y=location
            bands[band].append((x,y,i))
    groups=[]
    for band in bands:
        columns=[]
        for x,y,i in sorted(band,reverse=True):
            if not columns or columns[-1][0]-x>0.48*(regions[i][4]-regions[i][2]):
                columns.append((x,[]))
            columns[-1][1].append((y,i))
        groups.append([i for _,group in columns for _,i in sorted(group)])
    return groups,outside


def apply_box_order(bands, corrections):
    """Apply inspected permutations only within a contiguous part of one tier."""
    seen=set()
    for change in corrections:
        before,after=change['before'],change['after']
        if (len(before)<2 or len(set(before))!=len(before) or sorted(before)!=sorted(after)
                or seen.intersection(before) or not change['note'] or before==after):
            raise ValueError('Invalid OCR permutation')
        matches=[(b,b.index(before[0])) for b in bands if before[0] in b]
        if len(matches)!=1:
            raise ValueError('Missing OCR permutation anchor')
        band,i=matches[0]
        if band[i:i+len(before)]!=before:
            raise ValueError('Changed OCR order or cross-tier permutation')
        band[i:i+len(before)]=after
        seen.update(before)


def reviewed_boxes(page, leaves, revision):
    bands,outside=ordered_boxes(page['line_regions'],leaves)
    if revision:
        if revision['ocr_sha256']!=page['input_sha256']:
            raise ValueError('Reordered OCR source changed')
        apply_box_order(bands,revision['changes'])
        for item in revision.get('headings',[]):
            box=item['box']
            if box<0 or not item['note'] or not 0<=item['tier']<6 or box not in bands[item['tier']]:
                raise ValueError('Missing or repeated heading')
            a,b,*xyxy=page['line_regions'][box]
            if page['raw_text'][a:b]!=item['quote'] or xyxy!=item['xyxy']:
                raise ValueError('Heading differs from inspected text or region')
            bands[item['tier']].remove(box)
            outside.append(box)
    return bands,outside


def reorder(page,layout):
    leaves=layout['spreads'][str(page['page'])]
    regions=page['line_regions']
    revision=layout.get('box_order',{}).get(str(page['page']))
    bands,outside=reviewed_boxes(page,leaves,revision)
    if not all(bands):
        raise ValueError('Missing OCR lines in a printed tier')
    raw=page['raw_text']
    text=''
    lines=[]
    mapping=[]
    seen={}
    for tier,band in enumerate(bands):
        if text: text+='\n'
        for i in band:
            a,b,*xyxy=regions[i]
            quote=raw[a:b]
            key=(quote,*xyxy)
            if key in seen:
                seen[key]['ocr_boxes'].append(i)
                continue
            start=len(text)
            text+=quote
            lines.append([start,len(text),*xyxy])
            item=dict(tier=tier,start=start,end=len(text),ocr_boxes=[i])
            mapping.append(item)
            seen[key]=item
    all_ids=outside+[i for line in mapping for i in line['ocr_boxes']]
    if sorted(all_ids)!=list(range(len(regions))):
        raise ValueError('Incomplete printed OCR box mapping')
    sha=digest(text.encode())
    provenance=dict(ocr_id=page['id'],ocr=raw,ocr_regions=regions,ocr_sha256=page['input_sha256'],
        excluded=outside,mapping=mapping,leaves=leaves,image_sha256=layout['images'][str(page['page'])])
    if revision:
        provenance['box_order']=revision
    return {**page,'id':page['id']+'_ordered_'+sha,'input_sha256':sha,
            'raw_text':text,'line_regions':lines,'printed_layout':provenance}


def prepare(profile,pages):
    layout=json.loads(CONFIG.read_bytes()).get(profile['source_id'])
    if not layout or not pages or any(str(p['page']) not in layout['spreads'] for p in pages):
        raise ValueError('No inspected print layout for this selection')
    source=Path('data/processed')/layout['folder']
    for n in [layout['sample'],*[p['page'] for p in pages]]:
        if digest((source/f'{n}.jpg').read_bytes())!=layout['images'][str(n)]:
            raise ValueError('NDL image fingerprint mismatch')
    examples=[]
    for example,region in zip(profile['examples'],layout['sample_regions'],strict=True):
        if example['page']!=layout['sample']:
            raise ValueError('Example outside inspected sample image')
        if profile['dictionary']=='genkai' and example['text'].startswith('い-とく'):
            # The OCR reading of 異國 is suspect in this typeface.
            continue
        examples.append({**example,'xywh':region,'image_sha256':layout['images'][str(layout['sample'])]})
    return {**profile,'examples':examples,'input_kind':'ordered_ocr',
        'version':profile['version']+'-tiers-1',
        'schema_fields':['headword','reading','part_of_speech','definition','category',
                         'variants','examples','citations','annotations']}, [reorder(p,layout) for p in pages]


def locate_unaligned(extraction, text):
    """Locate a verbatim model quote skipped by LX after an overlong match.

    Do not override any interval supplied by LX or alter the model's wording.
    """
    if extraction.get('char_interval') is not None or extraction.get('alignment_status') is not None:
        return extraction
    quote = extraction.get('extraction_text')
    if not isinstance(quote, str) or not quote:
        return extraction
    start = text.find(quote)
    if start < 0 or text.find(quote, start+1) >= 0:
        return extraction
    return {**extraction, 'char_interval': {'start_pos': start, 'end_pos': start+len(quote)}}


def provider_ranges(page, start, end):
    """Project a printed interval onto NDL text, including duplicate boxes."""
    layout = page['printed_layout']
    spans = []
    cursor = start
    for line in layout['mapping']:
        a, b = max(line['start'],start), min(line['end'],end)
        if a >= b:
            continue
        if a != cursor:
            raise ValueError('printed_tier_crossing')
        for i in line['ocr_boxes']:
            origin, limit = layout['ocr_regions'][i][:2]
            lo = origin + a - line['start']
            hi = lo + b - a
            if hi > limit or layout['ocr'][lo:hi] != page['raw_text'][a:b]:
                raise ValueError('printed_ocr_mismatch')
            spans.append(dict(box=i, char_start=lo, char_end=hi))
        cursor = b
    if cursor != end or not spans:
        raise ValueError('printed_ocr_unmapped')
    return spans
