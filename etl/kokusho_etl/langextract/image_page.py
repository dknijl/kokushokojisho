"""Verified image-assisted transcription. Only unlabelled columns reach LX."""
import json
from pathlib import Path

from ..storage import canonical, digest

ROOT = Path('data/processed/iroha-3438234-3')
CONFIG = Path('config/extraction/iroha-middle-3.json')
PROFILES = {
    ('3438234',3):(CONFIG,ROOT,'original.jpg',31,'example-31.jpg',89),
    ('3439535',101):(CONFIG.with_name('setsuyo-101.json'),ROOT.parent/'setsuyo-3439535',
                     '101.jpg',103,'103.jpg',109),
}
SECTIONS = {
    ('863016',52):(CONFIG.with_name('jirin-52-section.json'),ROOT.parent/'jirin-863016',
                   '52.jpg',50,'50.jpg',367),
    **{('992954',int(n)):(CONFIG.with_name(f'genkai-{n}-section.json'),ROOT.parent/'genkai-992954',
                            f'{n}.jpg',97,'97.jpg',count)
       for n,count in json.loads(CONFIG.with_name('printed-layout.json').read_bytes())['992954']['section_boxes'].items()},
}


def has_image_page(pages):
    return any((p['source_id'],p['page']) in PROFILES for p in pages)


def source_groups(pages):
    """Separate distinct input types without skipping or joining their pages."""
    pending = []
    for page in pages:
        if (page['source_id'],page['page']) in PROFILES:
            if pending:
                yield pending
                pending = []
            yield [page]
        else:
            pending.append(page)
    if pending:
        yield pending


def overlaps(region,bounds):
    _,_,l,t,r,b = region
    x,y,x2,y2 = bounds
    return max(l,x)<min(r,x2) and max(t,y)<min(b,y2)


def _compared_kana(page, slot, review, original, corrected):
    """One interior kana, pinned to the printed counterpart and its reverse gloss."""
    if (page['page'] != 478 or slot['index_id'] != 'GENKAI:029211'
            or slot['ocr_boxes'] != [253,254,255]
            or original != '黐ニテ鳥ヲ捕フルモノ、今ノはおカト云。'
            or corrected != original.replace('はお','はご')):
        return False
    comparison = review.get('comparison')
    if comparison != dict(page=481, index_id='GENKAI:029436', boxes=[302,303,304,305],
                          image_sha256='10ee7cd4e5d698da0b3fa2eabb2a15807e673e73b67ffab3fa4cc46aaf42bd88',
                          xyxy=[1977,2133,2106,2955]):
        return False
    _, path, image, *_ = SECTIONS[('992954',481)]
    if digest((path/image).read_bytes()) != comparison['image_sha256']:
        return False
    # Check the other scan independently of the corrected entry. No text
    # or offsets on 481 are spliced into the citation on 478.
    from .corpus import load_profile, source_pages
    profile = load_profile('genkai')
    _, (other,) = prepare_section(profile, source_pages(profile,[481]))
    refs = {s['index_id']:s for s in other['lineage']['slots']}
    ref = refs[comparison['index_id']]
    return (not ref['hold'] and ref['headword'] == slot['headword'] == '黐擌'
            and ref['reading'] == ['はご'] and ref['definition'][0].startswith('古言、ハガ。')
            and ref['ocr_boxes'] == comparison['boxes'] and ref['xyxy'] == comparison['xyxy']
            and refs['GENKAI:029438']['reading'] == ['はご-いた']
            and refs['GENKAI:029439']['reading'] == ['はごくむ'])


def reread_definition(page, slot, text):
    """Only re-open a single held gloss with an image-pinned second reading."""
    key=slot['index_id']
    path=CONFIG.parent/'transcriptions'/f"992954-{page['page']}-entry-{key[7:]}-reread.json"
    if not path.exists():
        path=CONFIG.parent/'transcriptions'/f"992954-{page['page']}-reread.json"
    review=json.loads(path.read_bytes()).get(key) if path.exists() else None
    if (not review or not slot['hold'] or review['reason']!=slot['hold']
            or review['image_sha256']!=page['lineage']['image_sha256']
            or review['parent_sha256']!=page['input_sha256']
            or review['boxes']!=slot['ocr_boxes'] or not review['note'].strip()
            or review['status']!='ai_unreviewed' or len(slot['definition'])!=1):
        raise ValueError('No verified second reading for this held interval')
    original,=slot['definition']
    corrected=review['definition']
    if (not original or not text.endswith(original) or slot['expected_fields']['definition']!=[original]
            or not corrected or '〓' in corrected or any(c in corrected for c in '【】\n')
            or not (corrected.startswith(original[:-1])
                    or _compared_kana(page,slot,review,original,corrected))):
        raise ValueError('Second reading outside the verified text')
    fields=dict(slot['expected_fields'],definition=[corrected])
    return (dict(slot,definition=[corrected],expected_fields=fields,hold='',reread=review),
            text[:-len(original)]+corrected)


def prepare_entry(profile,pages,key):
    """Re-infer one reviewed interval while retaining its complete OCR mapping."""
    if (profile['dictionary']!='genkai' or not key.startswith('GENKAI:') or len(key)!=13
            or not key[7:].isascii() or not key[7:].isdigit()):
        raise ValueError('Expected a Genkai index identifier')
    config,(page,)=prepare_section(profile,pages)
    ref=page['lineage']
    matches=[s for s in ref['slots'] if s.get('index_id')==key]
    if len(matches)!=1 or not matches[0].get('ocr_ranges'):
        raise ValueError('No legible image interval for this index identifier')
    slot,=matches
    a,b=slot['start'],slot['end']
    text=page['raw_text'][a:b]
    if slot['hold']:
        slot,text=reread_definition(page,slot,text)
    sha=digest(text.encode())
    lineage=dict(ref,slots=[dict(slot,start=0,end=len(text))],
                 parent_interval=dict(start=a,end=b,sha256=page['input_sha256'],version=config['version']),
                 excluded=sorted(set(range(len(ref['ocr_regions'])))-set(slot['ocr_boxes'])),
                 status='指定した一項目のみ。画像に基づくAI補正翻刻、未校正。')
    lineage.pop('leading_fragment',None)
    selected=dict(page,id=ref['ocr_id']+'_entry_'+key[7:]+'_'+sha,raw_text=text,
                  input_sha256=sha,line_regions=[[0,len(text),*slot['xyxy']]],lineage=lineage)
    config=dict(config,version='genkai-entry-'+key[7:]+'-1',numbered_alignment=True)
    return config,[selected]


def prepare_section(profile,pages,*,version=None):
    """Only explicitly selected portions, never presented as a complete page."""
    if version and version.startswith('genkai-entry-'):
        if not version.endswith('-1'):
            raise ValueError('Unknown image entry profile')
        return prepare_entry(profile,pages,'GENKAI:'+version[len('genkai-entry-'):-2])
    if version and version.startswith('genkai-joined-'):
        from .genkai_continuation import prepare_joined
        return prepare_joined(profile,pages,version=version)
    from .printed_layout import leading_ranges, prepare as print_order, provider_ranges
    if len(pages)!=1 or (profile['source_id'],pages[0]['page']) not in SECTIONS:
        raise ValueError('No image section for these pages')
    raw, = pages
    _,(ordered,) = print_order(profile,pages)
    path,folder,image,example_page,sample,count = SECTIONS[raw['source_id'],raw['page']]
    data = json.loads(path.read_bytes())
    if version is not None and 'prior_sections' in data:
        base = data.get('profile_sections',{}).get(version,version)
        if base in data['prior_sections']:
            data = {**data, **data['prior_sections'][base]}
    config = data['profile']
    # A new few-shot prompt must not change the evidence of previous runs.
    if version in data.get('prior_profiles',{}):
        config=data['prior_profiles'][version]
    if version is not None and config['version']!=version:
        raise ValueError('Unknown image section version')
    if (any(profile[k]!=config[k] for k in ('source_id','dictionary','volume')) or config['page']!=raw['page']
            or len(raw['line_regions'])!=count or config['ocr_sha256']!=raw['input_sha256']
            or digest((folder/image).read_bytes())!=config['image_sha256']
            or digest((folder/sample).read_bytes())!=config['example_image_sha256']):
        raise ValueError('Image section differs from retained source')
    for example in [*config['examples'],*config.get('numbered_senses',{}).get('examples',[])]:
        separator='' if 'passages' in data else '\n'
        if example['page']!=example_page or example['text']!=separator.join(e['extraction_text'] for e in example['extractions']):
            raise ValueError('Incorrect section example')
    if profile.get('structured_index'):
        config['structured_index']=profile['structured_index']
    slots=[]; text=''; used=set()
    continuous = 'passages' in data
    if continuous and len(data['passages']) != len(data['groups']):
        raise ValueError('Missing transcription passage')
    cursor_ocr = 0
    carry = data.get('leading_fragment')
    if carry or 'index_rows' in data:
        from ..genkai_scans import previous_spread
        from .genkai_binding import spread_keys
        keys, previous = spread_keys(profile, raw['page'])
    if carry:
        cursor_ocr = carry['end']
        if (previous != (previous_spread(raw['page']), carry['index_id'])
                or not carry['text'] or carry['text']!=ordered['raw_text'][:cursor_ocr]
                or carry['ocr_ranges']!=leading_ranges(ordered,cursor_ocr)):
            raise ValueError('Invalid preceding entry fragment')
        used.update(span['box'] for span in carry['ocr_ranges'])
    if 'sheet_sha256' in data:
        sheet = path.parent/'transcriptions'/f"{raw['source_id']}-{raw['page']}.txt"
        if digest(sheet.read_bytes())!=data['sheet_sha256']:
            raise ValueError('Image reading sheet changed')
    for i,group in enumerate(data['groups']):
        if i: text+='\n\n'
        if continuous:
            passage=data['passages'][i]
            if not passage or '\n' in passage or passage!=''.join(row['quote'] for row in group):
                raise ValueError('Image references must cover the full continuous transcription')
            cursor=len(text)
            text+=passage
        for j,row in enumerate(group):
            if continuous:
                start=cursor
                cursor+=len(row['quote'])
            else:
                if j: text+='\n'
                start=len(text)
                text+=row['quote']
            if 'ranges' in row:
                spans=[]
                for a,b in row['ranges']:
                    if a < cursor_ocr or ordered['raw_text'][cursor_ocr:a].strip('\n'):
                        raise ValueError('Gap or overlap in OCR coverage')
                    spans.extend(provider_ranges(ordered,a,b))
                    cursor_ocr=b
            else:
                spans=provider_ranges(ordered,*row['range'])
            ids=[s['box'] for s in spans]
            if any(not overlaps(raw['line_regions'][k],row['xyxy']) for k in ids):
                raise ValueError('Image section does not intersect its OCR boxes')
            used.update(ids)
            f=row['fields']
            if any(not v or v not in row['quote'] for vs in f.values() for v in vs):
                raise ValueError('Section check outside transcription')
            slots.append(dict(column=i,start=start,end=start+len(row['quote']),category=row.get('location',data.get('location','右頁上段')),category_box=None,
                ocr_boxes=ids,xyxy=row['xyxy'],headword=f['headword'][0],reading=f['reading'],
                annotations='',definition=f['definition'],expected_fields=f,hold=row.get('hold','')))
            if 'index_id' in row:
                slots[-1]['index_id']=row['index_id']
            if continuous:
                slots[-1]['ocr_ranges']=spans
    if 'index_rows' in data:
        indexed=[]
        for slot in slots:
            key=slot['index_id']
            if key.startswith('NDL:'):
                offset=next(r['start'] for r in ordered['printed_layout']['mapping']
                            if slot['ocr_boxes'][0] in r['ocr_boxes'])
                if key!=f"NDL:{raw['source_id']}:{raw['page']}:{offset}":
                    raise ValueError('Supplement differs from the source column')
                slot['supplement']=True
            else:
                indexed.append(key)
        if (cursor_ocr!=len(ordered['raw_text']) or len(indexed)!=data['index_rows'] or
                tuple(indexed)!=keys or len({s['index_id'] for s in slots})!=len(slots)):
            raise ValueError('Incomplete indexed spread')
    sha=digest(text.encode())
    lineage=dict(ocr_id=raw['id'],ocr=raw['raw_text'],ocr_sha256=raw['input_sha256'],
        image_sha256=config['image_sha256'],ocr_regions=raw['line_regions'],slots=slots,
        status=data['status'],excluded=sorted(set(range(count))-used),partial=True)
    if carry:
        lineage['leading_fragment']=carry
    return config,[{**raw,'id':raw['id']+'_section_'+sha,'raw_text':text,'input_sha256':sha,
                    'line_regions':[[s['start'],s['end'],*s['xyxy']] for s in slots],'lineage':lineage}]


def defer_unreadable_field(slot, line, field):
    """Exclude one entire illegible column. Preserve its earlier reading in the audit."""
    head,readings,note,_,hold=slot
    if field=='side_note':
        # The reference below the heading is distinct from the left column.
        if (hold!='左の割注難読' or not head or '〓' in head or readings
                or not note.startswith('同') or '〓' not in note[1:] or line!=head+' '+note):
            raise ValueError('Expected a separate reference and illegible left note')
        slot[2]=note[0]
        return head+' '+slot[2]
    if (not hold or not head or '〓' in head or not readings or not note
            or line!=' '.join([head,*readings,note])):
        raise ValueError('Expected a held heading with separate printed columns')
    if field=='reading' and '〓' in ''.join(readings) and '〓' not in note:
        slot[1]=[]
        slot.append('definition')
        return head+' '+note
    if field=='annotations' and '〓' in note and '〓' not in ''.join(readings):
        slot[2]=''
        return ' '.join([head,*readings])
    raise ValueError('Cannot defer a legible field or publish another uncertain field')


def prepare(profile, pages, *, version=None):
    if not has_image_page(pages):
        return profile, pages
    if len(pages)!=1:
        raise ValueError('Run each image-assisted page separately from raw OCR pages')
    from .early import excluded_pages
    raw, = pages
    path,folder,original,example_page,sample,count = PROFILES[raw['source_id'],raw['page']]
    config = json.loads(path.read_bytes())
    if any(profile[k]!=config[k] for k in ('source_id','dictionary','volume')) or config['page']!=raw['page']:
        raise ValueError('Image profile differs from the source')
    excluded_pages(config,[raw['page']])
    if digest(raw['raw_text'].encode()) != config['ocr_sha256'] or len(raw['line_regions'])!=count:
        raise ValueError('OCR or coordinates have changed')
    for file,key in [(original,'image_sha256'), (sample,'example_image_sha256')]:
        if digest((folder/file).read_bytes())!=config[key]:
            raise ValueError('Image fingerprint mismatch: '+file)
    columns = config.pop('columns')
    audit = json.loads(path.with_suffix('.audit.json').read_bytes())
    # Apply only the requested chain of image reviews. Previous evidence is
    # replayable. Verify each old line before replacing a missing reading.
    deferred={}
    revisions = ('.revision.json', *(f'.review{n}.json' for n in range(8,22))) if path == CONFIG else ()
    for suffix in revisions:
        if version == config['version']:
            break
        revision = json.loads(path.with_suffix(suffix).read_bytes())
        if revision['base_version'] != config['version'] or revision['image_sha256'] != config['image_sha256']:
            raise ValueError('Revision is for another image or transcription')
        for review in revision['rechecked']:
            slot = audit['columns'][review['column']]['slots'][review['row']]
            if slot[:3] != review['observed'] or not slot[4] or not review['note']:
                raise ValueError('Recheck must match an existing held transcription')
            if 'defer' in review:
                i,j=review['column'],review['row']
                lines=columns[i].split('\n')
                deferred[i,j]=dict(field=review['defer'],previous=lines[j],note=review['note'])
                lines[j]=defer_unreadable_field(slot,lines[j],review['defer'])
                columns[i]='\n'.join(lines)
            elif 'gloss_and_note' in review:
                i,j=review['column'],review['row']
                lines=columns[i].split('\n')
                gloss,note=review['gloss_and_note']
                before=' '.join([slot[0],*slot[1],slot[2]])
                if (lines[j]!=before or not gloss.endswith('也') or not note.startswith('又作')
                        or len(note)!=3 or slot[2]!=gloss+'又作'+review['partial_glyph']
                        or '〓' not in review['partial_glyph'] or '〓' in gloss+note
                        or any(c.isspace() for c in gloss+note)):
                    raise ValueError('Invalid gloss and alternate graph review')
                slot[2]=gloss+' '+note
                slot.append('gloss_and_note')
                lines[j]=' '.join([slot[0],*slot[1],slot[2]])
                columns[i]='\n'.join(lines)
            elif 'replacement' in review:
                i,j=review['column'],review['row']
                lines=columns[i].split('\n')
                before=' '.join([slot[0],*slot[1]]+([slot[2]] if slot[2] else []))
                after=review['replacement']
                if (lines[j]!=before or before.count('〓')!=1 or '〓' not in slot[1]
                        or '〓' in after or review.get('field')!='definition' or not slot[2]):
                    raise ValueError('Invalid image reading revision')
                reading=after.split(' ')[1:-1]
                if (len(reading)!=len(slot[1]) or any(a!='〓' and a!=b for a,b in zip(slot[1],reading))
                        or not all(reading) or after!=' '.join([slot[0],*reading,slot[2]])):
                    raise ValueError('Only the unreadable kana may change')
                slot[1]=reading
                slot.append('definition')
                lines[j]=after
                columns[i]='\n'.join(lines)
            slot[4] = ''
        config['examples'].extend(revision.get('additional_examples',[]))
        config.update(revision['profile'])
        audit['status'] += ' ' + ' '.join(r['note'] for r in revision['rechecked'])
    if version is not None and version!=config['version']:
        raise ValueError('Unknown image review version')
    for example in config['examples']:
        if example['page']!=example_page or '\n'.join(e['extraction_text'] for e in example['extractions'])!=example['text']:
            raise ValueError('Invalid image example')
    text = '\n\n'.join(columns)
    slots = []
    offset = 0
    used = list(audit['outside'])
    for i,(column,layout) in enumerate(zip(columns,audit['columns'],strict=True)):
        category,cat_box = audit['categories'][layout['category']]
        x,x2 = layout['x']
        pos = 0
        for j,(top,bottom,slot) in enumerate(zip(layout['y'][:-1],layout['y'][1:],layout['slots'],strict=True)):
            head,readings,note,ids,hold,*kind = slot
            quote = ' '.join([head,*readings]+([note] if note else []))
            if column[pos:pos+len(quote)]!=quote or column[pos+len(quote):pos+len(quote)+1] not in ('','\n',' '):
                raise ValueError('Image reference disagrees with transcription')
            region = [x,top,x2,bottom]
            if audit.get('map_by_overlap'):
                ids = [j for j,r in enumerate(raw['line_regions'])
                       if j not in audit['outside'] and overlaps(r,region)]
            for box in ids:
                if not overlaps(raw['line_regions'][box],region):
                    raise ValueError(f'OCR box {box} outside image region')
            used.extend(ids)
            start = offset+pos
            slots.append(dict(column=i,start=start,end=start+len(quote),category=category,
                              category_box=cat_box,ocr_boxes=ids,xyxy=[x,top,x2,bottom],
                              headword=head,reading=readings,annotations=note if not kind else '',hold=hold))
            if kind==['gloss_and_note']:
                gloss,annotation=note.split(' ')
                slots[-1].update(definition=[gloss],annotations=annotation)
            elif kind:
                if kind!=['definition']: raise ValueError('Unknown gloss type')
                slots[-1]['definition']=[note]
            if (i,j) in deferred:
                slots[-1]['deferred']=deferred[i,j]
            if 'category_regions' in audit:
                slots[-1]['category_region']=audit['category_regions'][layout['category']]
            pos += len(quote)+1
        if pos!=len(column)+1: raise ValueError('Incomplete reference')
        offset += len(column)+2
    if sorted(set(used) if audit.get('map_by_overlap') else used)!=list(range(count)):
        raise ValueError(f'OCR coverage is incomplete: {set(range(count))-set(used)}')
    sha = digest(text.encode())
    lineage = dict(ocr_id=raw['id'],ocr=raw['raw_text'],ocr_sha256=raw['input_sha256'],
                   image_sha256=config['image_sha256'],ocr_regions=raw['line_regions'],
                   slots=slots,excluded=audit['outside'],status=audit['status'])
    if config.get('isolate_variant_notes'):
        lineage['isolate_variant_notes']=True
    if config.get('isolate_references'):
        lineage['isolate_references']=True
    return config,[{**raw,'id':raw['id']+'_image_'+sha,'raw_text':text,'input_sha256':sha,
                    'line_regions':[[s['start'],s['end'],*s['xyxy']] for s in slots],
                    'lineage':lineage}]


def column_windows(page,size):
    result = []
    text = page['raw_text']
    start = 0
    def passages(column):
        if not page.get('lineage',{}).get('isolate_variant_notes'):
            yield column,False
            return
        group=[]
        for line in column.split('\n'):
            reference=page['lineage'].get('isolate_references') and line.count(' ')==1 and line.endswith(' 同')
            if '也 又作' in line or reference:
                if group:
                    yield '\n'.join(group),False
                    group=[]
                yield line,'reference_note' if reference else 'variant_note'
            else:
                group.append(line)
        if group:
            yield '\n'.join(group),False
    for column,isolated in (part for col in text.split('\n\n') for part in passages(col)):
        while start<len(text) and text[start]=='\n':
            start+=1
        if len(column)>size: raise ValueError('Increase buffer to fit full columns')
        window = dict(text=column,segments=[dict(page_id=page['id'],start=0,end=len(text))],
                      group_start=start,group_end=start+len(column),clipped_left=False,clipped_right=False)
        if isolated:
            window[isolated]=True
        result.append(dict(window,id=digest(canonical(window))))
        start += len(column)
    return result


def check_slot(entry,page):
    """The reference can veto a model prediction, never supply a missing field."""
    lineage = page['lineage']
    slot = next((s for s in lineage['slots'] if
                 (entry['start'],entry['end'])==(s['start'],s['end'])),None)
    if slot is None:
        raise ValueError('image_boundary_mismatch')
    fields = {k:[v['text'] for v in values] for k,values in entry['fields'].items() if values}
    expected = {'headword':[slot['headword']]}
    if slot['reading']: expected['reading'] = slot['reading']
    if slot['annotations']: expected['annotations'] = [slot['annotations']]
    if slot.get('definition'): expected['definition']=slot['definition']
    if 'expected_fields' in slot: expected=slot['expected_fields']
    if fields!=expected:
        raise ValueError('image_field_mismatch')
    if slot['hold'] or '〓' in entry['raw_text']:
        raise ValueError('image_transcription_uncertain')
    entry['ocr_status'] = 'image_transcription_unreviewed'
    if 'ocr_ranges' in slot:
        # An entry can be related to the original OCR even if its individual
        # corrected characters cannot. Never invent word-level OCR offsets.
        entry['source_segments'][0]['ocr_ranges']=slot['ocr_ranges']
    entry['image_reference'] = dict(image_sha256=lineage['image_sha256'],
        transcription_sha256=page['input_sha256'],ocr_sha256=lineage['ocr_sha256'],
        ocr_boxes=slot['ocr_boxes'],category=slot['category'],category_box=slot['category_box'],
        classification_source='image_layout',review_status='ai_unreviewed')
    if 'deferred' in slot:
        entry['image_reference']['deferred_field']=slot['deferred']['field']
    if 'category_region' in slot:
        entry['image_reference']['category_xyxy']=slot['category_region']
    for field in [entry,*[v for values in entry['fields'].values() for v in values]]:
        for segment in field['source_segments']:
            segment['evidence_kind'] = 'image_transcription_unreviewed'


def verify_responses(plan,directory):
    """Refuse import if LX annotations differ from the recorded model response."""
    for window in plan['windows']:
        path = directory/'chunks'/window['id']
        docs = [json.loads(s) for s in (path/'raw.jsonl').read_bytes().splitlines()]
        calls = [json.loads(p.read_bytes()) for p in (path/'requests').glob('*.json')]
        calls = sorted((c for c in calls if 'outputs' in c),key=lambda c:c['ordinal'])
        if not calls or len(calls)!=len(docs):
            raise ValueError('Missing model responses')
        for call,doc in zip(calls,docs,strict=True):
            items = json.loads(call['outputs'][0]['output'])['extractions']
            resolved = [{'entry':e['extraction_text'],'entry_attributes':e['attributes']}
                        for e in (doc.get('extractions') or [])]
            abstention = plan.get('profile',{}).get('input_kind')=='ordered_ocr' and items==[]
            if (not items and not abstention) or items!=resolved:
                raise ValueError('Recorded LLM output differs from LX extraction')
