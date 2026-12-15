"""Order NDL boxes inside image-checked right/left leaves and horizontal tiers.

The output is an OCR derivative. Every character uses its original line's box,
and an explicit mapping back to the unmodified provider text.
"""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from functools import lru_cache
import json
from pathlib import Path
from ..storage import digest

CONFIG = Path('config/extraction/printed-layout.json')

# The final dictionary leaf (1110a–b) ends in the middle tier. The
# facing page and bottom tier are blank. Preserve all non-entry regions.
GENKAI_LAST_LEAF = (2880,4265,355,1217,2090,2963,0,0)
GENKAI_LAST_IMAGE = 'b88e36a1835b21aa40cbbe906a6748bd2365b686dd78401757d4405dcd0d6581'
GENKAI_LAST_OCR = '117dbdf46b4c6df0676262c47e6435ff624c2cd03ff6572f4e4897ed613bf834'


def final_genkai_bands(page, leaves, bands, outside, image_hash):
    """Validate the exception by both source fingerprints and complete box sets."""
    return (page.get('source_id') == '992954' and page.get('page') == 632
            and page['input_sha256'] == GENKAI_LAST_OCR and image_hash == GENKAI_LAST_IMAGE
            and leaves == [list(GENKAI_LAST_LEAF)] and len(bands) == 3 and not bands[2]
            and set(bands[0]) == {*range(25,63),73,75}
            and set(bands[1]) == set(range(1,25))
            and set(outside) == {0,*range(63,73),74,76,77})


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
    # The volume can end on a right-hand page with the facing leaf blank.
    # Still require three nonempty tiers on every declared printed leaf.
    if len(leaves) not in (1,2):
        raise ValueError('Expected one or two printed leaves')
    bands=[[] for _ in range(3*len(leaves))]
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
        if (any(type(i) is not int or i < 0 for i in (*before, *after))
                or len(before)<2 or len(set(before))!=len(before) or sorted(before)!=sorted(after)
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
            if (type(box) is not int or type(item['tier']) is not int or box<0 or not item['note']
                    or not 0<=item['tier']<len(bands) or box not in bands[item['tier']]):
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
    if not all(bands) and not final_genkai_bands(page, leaves, bands, outside,
                                                  layout['images'][str(page['page'])]):
        raise ValueError('Missing OCR lines in a printed tier')
    raw=page['raw_text']
    text=''
    lines=[]
    mapping=[]
    seen={}
    for tier,band in enumerate(bands):
        if not band:
            continue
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


@lru_cache(maxsize=1)
def _layouts(contents):
    # Re-read the entire configuration on each call. Cache only its parse.
    return json.loads(contents)


def prepare(profile,pages):
    layout=_layouts(CONFIG.read_bytes()).get(profile['source_id'])
    if not layout or not pages or any(str(p['page']) not in layout['spreads'] for p in pages):
        raise ValueError('No inspected print layout for this selection')
    source=Path('data/processed')/layout['folder']
    def verify_image(n):
        if digest((source/f'{n}.jpg').read_bytes())!=layout['images'][str(n)]:
            raise ValueError('NDL image fingerprint mismatch')

    numbers = dict.fromkeys([layout['sample'], *(p['page'] for p in pages)])
    with ThreadPoolExecutor(max_workers=3) as pool:
        checks = pool.map(verify_image, numbers)
        # Only the selected spreads' mutable values may escape the parse cache.
        keys = [str(p['page']) for p in pages]
        selected = dict(images=layout['images'],
                        spreads={k:deepcopy(layout['spreads'][k]) for k in keys},
                        box_order={k:deepcopy(layout.get('box_order',{}).get(k)) for k in keys})
        ordered = [reorder(p,selected) for p in pages]
        list(checks)
    examples=[]
    for example,region in zip(profile['examples'],layout['sample_regions'],strict=True):
        if example['page']!=layout['sample']:
            raise ValueError('Example outside inspected sample image')
        if profile['dictionary']=='genkai' and example['text'].startswith('い-とく'):
            # The OCR reading of 異國 is suspect in this typeface.
            continue
        examples.append({**example,'xywh':deepcopy(region),'image_sha256':layout['images'][str(layout['sample'])]})
    return {**profile,'examples':examples,'input_kind':'ordered_ocr',
        'version':profile['version']+'-tiers-1',
        'schema_fields':['headword','reading','part_of_speech','definition','category',
                         'variants','examples','citations','annotations']}, ordered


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


def leading_ranges(page, end):
    """Project a continued entry across tiers, preserving the ordered offset."""
    if not 0 < end <= len(page['raw_text']):
        raise ValueError('Invalid continuation range')
    spans = []
    start = 0
    for block in page['raw_text'][:end].split('\n'):
        if not block:
            raise ValueError('Empty continuation tier')
        spans.extend(provider_ranges(page, start, start + len(block)))
        start += len(block) + 1
    return spans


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
