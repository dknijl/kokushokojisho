"""Pair the last held index row with the next scan's prefix for review.

No text is borrowed from the next headword. Keep the original OCR ranges
separate from offsets into the two image readings.
"""
from pathlib import Path
import json

from kokusho_etl.langextract.genkai_numbers import SENSE_NUMBERS
from kokusho_etl.langextract.corpus import load_profile,source_pages
from kokusho_etl.langextract.image_page import prepare_section
from kokusho_etl.storage import digest

READINGS=Path('config/extraction/transcriptions/992954-continuations.json')


def part(page,spans,text,start):
    ref=page['lineage']
    chars=[];coords=[]
    for span in spans:
        lo,hi=span['char_start'],span['char_end']
        a,b,*box=ref['ocr_regions'][span['box']]
        if not a<=lo<hi<=b:
            raise ValueError('Continuation outside retained OCR')
        chars.append(ref['ocr'][lo:hi])
        coords.append(box)
    xyxy=[int(f(v)) for f,v in zip((min,min,max,max),zip(*coords),strict=True)]
    return dict(page=page['page'],source_url=page['source_url'],canvas=page['iiif_canvas_id'],
                image_sha256=ref['image_sha256'],ocr_sha256=ref['ocr_sha256'],xyxy=xyxy,
                ocr_ranges=spans,ocr=''.join(chars),text=text,start=start,end=start+len(text))


def numbered_parts(before,definitions,review):
    """Validate independently transcribed sense boundaries on both leaves."""
    audit=review['numbered']
    initial,=definitions
    left=audit['first_fragment']
    end=audit['completion']
    rest=audit['later_senses']
    numbers=SENSE_NUMBERS[1:]
    # A scan starting with (二) has no trailing text from the preceding sense.
    fragments=[initial] if end=='' else [initial,end]
    if (not initial or not before.endswith(initial) or not audit['note']
            or left!=before[:-len(initial)]+'(一)'+initial
            or not isinstance(rest,list) or not 1<=len(rest)<=len(numbers)
            or any(not isinstance(d,str) or not d.strip() or '〓' in d
                   or any('('+n+')' in d for n in ('一',*numbers))
                   or any(c in d for c in '【】') for d in [*fragments,*rest])
            or review['transcription']!=end+''.join('('+n+')'+s for n,s in zip(numbers,rest))):
        raise ValueError('Inconsistent numbered image continuation')
    return left,[initial+end,*rest]


def opening_reading(before, fields, review):
    """Restore only printed kana dividers rechecked on a held first leaf."""
    if 'reading_dividers' not in review:
        return before, fields
    old, = fields['reading']
    audit = review['reading_dividers']
    new = audit['printed']
    if (not before.startswith(old+'(') or old != audit['prior'] or not audit['note']
            or 'numbered' in review or not all(new.split('-')) or old == new
            or new.replace('-', '') != old.replace('-', '')):
        raise ValueError('Changed kana in the opening fragment')
    return new+before[len(old):], dict(fields, reading=[new])


def check_published_prefix(previous, page, pin):
    """Allow review of an overlooked tail without replacing a published item."""
    ledger=json.loads(Path(f"docs/evidence/genkai-{previous['page']}-section.json").read_bytes())
    last=ledger['rows'][-1]
    slot=previous['lineage']['slots'][-1]
    ref=page['lineage']
    carry=ref['leading_fragment']
    if (ledger['run_id']!=pin['run_id'] or last['status']!='provisional'
            or last['entry_id']!=pin['entry_id'] or last['record_sha256']!=pin['record_sha256']
            or last['index_id']!=slot['index_id'] or last['boxes']!=slot['ocr_boxes']
            or last['transcription']!=previous['raw_text'][slot['start']:slot['end']]
            or ref['image_sha256']!=pin['next_image_sha256'] or carry['text']!=pin['next_ocr']
            or [s['box'] for s in carry['ocr_ranges']]!=pin['next_boxes']):
        raise ValueError('Published prefix or following OCR changed')


def pair(previous,page,review):
    first=previous['lineage']['slots'][-1]
    ref=page['lineage']
    carry=ref['leading_fragment']
    head=ref['slots'][0]
    if not first['hold'] and 'opening_publication' in review:
        check_published_prefix(previous,page,review['opening_publication'])
    if (previous['source_id']!=page['source_id'] or previous['page']+1!=page['page']
            or first['end']!=len(previous['raw_text']) or (not first['hold'] and 'opening_publication' not in review)
            or first['index_id']!=review['index_id'] or carry['index_id']!=first['index_id']
            or head['index_id']==first['index_id'] or not review['transcription']
            or not review['note'] or not carry['ocr_ranges']):
        raise ValueError('Continuation must follow the held final entry')
    before=previous['raw_text'][first['start']:first['end']]
    before,_=opening_reading(before,first['expected_fields'],review)
    if 'numbered' in review:
        before,_=numbered_parts(before,first['expected_fields']['definition'],review)
    parts=[part(previous,first['ocr_ranges'],before,0),
           part(page,carry['ocr_ranges'],review['transcription'],len(before))]
    if (parts[1]['ocr']!=carry['text'] or carry['end']!=len(carry['text'])
            or {r['box'] for r in carry['ocr_ranges']} & set(head['ocr_boxes'])):
        raise ValueError('Continuation overlaps a new entry or differs from OCR')
    return dict(index_id=first['index_id'],following_id=head['index_id'],status='held',
                headword=first['headword'],parts=parts,note=review['note'],
                reading_sha256=digest((before+review['transcription']).encode()))


def continuation(page):
    if not page['lineage'].get('leading_fragment'):
        return None
    review=json.loads(READINGS.read_bytes()).get(str(page['page']))
    if not review:
        return None
    profile=load_profile('genkai')
    _,(previous,)=prepare_section(profile,source_pages(profile,[page['page']-1]))
    return pair(previous,page,review)


def annotated_kana_example(profile, pages):
    """Use a different image containing a kana adjective and two numbered senses."""
    n=114
    if any(page['page']==n for page in pages):
        raise ValueError('Example overlaps the extraction pages')
    _,(sample,)=prepare_section(profile,source_pages(profile,[n]))
    ref=sample['lineage']
    text='いや-ら-し(形・二)〔否ラシ、ノ義〕(一)嫌ハシ。(二)イロメカシ。'
    slot,=[s for s in ref['slots'] if sample['raw_text'][s['start']:s['end']]==text]
    if slot['hold'] or ref['image_sha256']!='a7178c1e1a14ad80f348518524f9e9ecbc2f70804b76944f1196fc0cccca3d59':
        raise ValueError('Changed kana adjective example')
    fields=slot['expected_fields']
    return dict(text=text,page=n,source_url=sample['source_url'],xywh=[3204,2051,135,790],
                image_sha256=ref['image_sha256'],extractions=[dict(extraction_class='entry',
                extraction_text=text,attributes=dict(fields,headword=slot['headword']))])


def annotated_verb_example(profile, pages):
    """An unnumbered sense with a kana lemma, etymology and quotation."""
    n=112
    if any(page['page']==n for page in pages):
        raise ValueError('Example overlaps the extraction pages')
    _,(sample,)=prepare_section(profile,source_pages(profile,[n]))
    ref=sample['lineage']
    text='い-ま-す(自動・規・一)〔往座スノ略カ〕往ク、ノ敬語。「立別レ、君ガイマサバ」'
    slot,=[s for s in ref['slots'] if sample['raw_text'][s['start']:s['end']]==text]
    if slot['hold'] or ref['image_sha256']!='186727eebff8e9fdf00b5ca4002cfc11f80824413236cd78b8321d5e10ae09ca':
        raise ValueError('Changed kana verb example')
    fields=dict(headword='い-ま-す',reading=['い-ま-す'],part_of_speech=['自動・規・一'],
                annotations=['〔往座スノ略カ〕'],definition=['往ク、ノ敬語。「立別レ、君ガイマサバ」'])
    return dict(text=text,page=n,source_url=sample['source_url'],xywh=[3122,1223,129,845],
                image_sha256=ref['image_sha256'],extractions=[dict(extraction_class='entry',
                extraction_text=text,attributes=fields)])


def numbered_verb_example(profile, pages):
    """Use the two senses of いどむ on a separate image, without a framed heading."""
    n=107
    if any(page['page']==n for page in pages):
        raise ValueError('Example overlaps the extraction pages')
    _,(sample,)=prepare_section(profile,source_pages(profile,[n]))
    ref=sample['lineage']
    text='いど-む(他動・規・一)(一)競ヒ爭フ。張合フ。爭(二)戀慕ヲシカクル。挑'
    slot,=[s for s in ref['slots'] if sample['raw_text'][s['start']:s['end']]==text]
    if slot['hold'] or ref['image_sha256']!='8e8a0316f1b22ad64ceaa943d19b39a708e7872c8e67549ec692e43b4d2ea7e3':
        raise ValueError('Changed numbered verb example')
    return dict(text=text,page=n,source_url=sample['source_url'],xywh=[3052,419,128,797],
                image_sha256=ref['image_sha256'],extractions=[dict(extraction_class='entry',
                extraction_text=text,attributes=dict(slot['expected_fields'],headword=slot['headword']))])


def prepare_joined(profile, raw, *, version=None):
    """Present only the two inspected fragments to LX, retaining independent offsets."""
    if profile['source_id']!='992954' or len(raw)!=2 or raw[0]['page']+1!=raw[1]['page']:
        raise ValueError('Select two adjacent Genkai pages')
    final=raw[-1]['page']
    review=json.loads(READINGS.read_bytes()).get(str(final))
    if not review or not review.get('join_verified') or '〓' in review['transcription']:
        raise ValueError('No verified continuation for these pages')
    first_profile,(before,)=prepare_section(profile,raw[:1])
    _,(after,)=prepare_section(profile,raw[1:])
    joined=pair(before,after,review)
    latest=review.get('profile_version',1)
    single_note='opening_note' in review
    numbered='numbered' in review
    if (latest not in range(1,6) or (latest>1 and 'deferred_senses' not in review and not single_note and not numbered)
            or (numbered and (latest>2 or 'deferred_senses' in review))
            or (single_note and (latest not in (2,3) or 'deferred_senses' in review or 'numbered' in review))):
        raise ValueError('Invalid continuation profile')
    versions={f'genkai-joined-{final-1}-{final}-{n}':n for n in range(1,latest+1)}
    name=version if version is not None else next(reversed(versions))
    if name not in versions:
        raise ValueError('Unknown continuation profile')
    revision=versions[name]
    slot=before['lineage']['slots'][-1]
    _,fields=opening_reading(before['raw_text'][slot['start']:slot['end']],
                             slot['expected_fields'].copy(),review)
    tail=review['transcription']
    if not fields.get('definition') or '〓' in joined['parts'][0]['text']:
        raise ValueError('Incomplete opening fragment')
    if 'deferred_senses' in review:
        # The heading, introductory note and first number are on the left
        # leaf. Both definitions start on the following scan.
        audit=review['deferred_senses']
        note=audit['annotation']
        first,second=audit['definitions']
        if ('numbered' in review or fields['definition']!=[note+'(一)']
                or not note.startswith('〔') or not note.endswith('〕')
                or not before['raw_text'].endswith(note+'(一)')
                or not first.strip() or not second.strip() or tail!=first+'(二)'+second
                or any(mark in first+second for mark in ('(一)','(二)','(三)','【','】'))):
            raise ValueError('Invalid second-leaf senses')
        fields.update(annotations=[note],definition=[first,second])
        first_profile=dict(first_profile,introductory_notes=True)
        if revision>=2:
            examples=[e for e in first_profile['examples'] if '【' not in e['text']]
            if not examples or fields['headword']!=fields['reading'] or '【' in joined['parts'][0]['text']:
                raise ValueError('Expected a kana-only heading and examples')
            first_profile.update(examples=examples,
                prompt='仮名見出しの一項目全体をentryに転記する。最初の丸括弧より前の文字列を'
                       'ハイフンも含めheadwordとreadingの両方に同じ形で引用する。'
                       '丸括弧内をpart_of_speechとし、〔〕の中身は語源であり見出しにはしない。')
            if revision>=3:
                first_profile['examples']=[annotated_kana_example(profile,raw)]
                first_profile['example_image_sha256']=first_profile['examples'][0]['image_sha256']
                if revision>=4:
                    # The ordinary numbered example has a framed kanji
                    # heading and would override the kana-only demonstration.
                    first_profile.pop('numbered_senses',None)
                    if revision>=5:
                        first_profile['required_fields']=['reading','part_of_speech','definition']
    elif 'numbered' in review:
        _,fields['definition']=numbered_parts(before['raw_text'][slot['start']:slot['end']],
                                               fields['definition'],review)
        if revision==2:
            if fields['headword']!=fields['reading'] or '【' in joined['parts'][0]['text']:
                raise ValueError('Expected a kana-only heading')
            example=numbered_verb_example(profile,raw)
            first_profile=dict(first_profile,examples=[example],example_image_sha256=example['image_sha256'],
                schema_fields=['headword','reading','part_of_speech','definition'],
                required_fields=['reading','part_of_speech','definition'],
                prompt='仮名見出しの一項目。entryに全文を引用する。最初の丸括弧より前の仮名をハイフンも含めて'
                       'headwordとreadingの両方に同じ形で引用。丸括弧内はpart_of_speech。'
                       '漢数字の番号ごとにdefinitionを分け、番号を除き用例と末尾の漢字もすべて原文通りに転記する。')
            first_profile.pop('numbered_senses',None)
    elif any(marker in tail for marker in ('(一)','(二)','(三)','【')):
        raise ValueError('Expected an uninterrupted final definition')
    else:
        fields['definition']=[*fields['definition'][:-1],fields['definition'][-1]+tail]
        if single_note and revision>=2:
            note=review['opening_note']
            gloss,=fields['definition']
            if (fields['headword']!=fields['reading'] or '【' in joined['parts'][0]['text']
                    or not note.startswith('〔') or not note.endswith('〕') or note.count('〕')!=1
                    or not gloss.startswith(note) or not joined['parts'][0]['text'].endswith(gloss[:-len(tail)])
                    or len(gloss)<=len(note)+len(tail)):
                raise ValueError('Expected a separate opening note before a single gloss')
            fields.update(annotations=[note],definition=[gloss[len(note):]])
            example=(annotated_verb_example if revision==3 else annotated_kana_example)(profile,raw)
            first_profile=dict(first_profile,examples=[example],example_image_sha256=example['image_sha256'],
                schema_fields=['headword','reading','part_of_speech','annotations','definition'],
                required_fields=['reading','part_of_speech','annotations','definition'],
                prompt='仮名見出しの一項目。entryに全文を引用する。最初の丸括弧の前までをハイフンも含めて'
                       'headwordとreadingの両方に引用。丸括弧内をpart_of_speech、〔〕の語源注を括弧ごと'
                       'annotationsに転記。今回は番号がないのでdefinitionは〕の直後から最後の字までの一要素。'
                       'かぎ括弧の用例と末尾の漢字も残す。追加や言い換えは禁止。')
            first_profile.pop('numbered_senses',None)
    pages=[]
    for src,part in zip((before,after),joined['parts'],strict=True):
        text=part['text']
        sha=digest(text.encode())
        ref=src['lineage']
        lineage={k:ref[k] for k in ('ocr_id','ocr','ocr_sha256','ocr_regions','image_sha256')}
        lineage.update(joined=joined,expected_fields=fields)
        pages.append(dict(src,id=ref['ocr_id']+'_fragment_'+sha,raw_text=text,input_sha256=sha,
                          line_regions=[[0,len(text),*part['xyxy']]],lineage=lineage,
                          has_previous=False,has_next=False))
    return dict(first_profile,version=name,continuation=True),pages


def check_joined(entry, pages):
    """Require the model to supply the entire item and every printed field."""
    left,right=pages
    joined=left['lineage']['joined']
    text=left['raw_text']+right['raw_text']
    attrs={k:[v['text'] for v in values] for k,values in entry['fields'].items() if values}
    if (joined!=right['lineage']['joined'] or digest(text.encode())!=joined['reading_sha256']
            or entry['raw_text']!=text or (entry['start'],entry['end'])!=(0,len(text))
            or attrs!=left['lineage']['expected_fields'] or len(entry['source_segments'])!=2):
        raise ValueError('continuation_mismatch')
    for page,span,part in zip(pages,entry['source_segments'],joined['parts'],strict=True):
        if (span['page_id']!=page['id'] or span['raw_text']!=part['text']
                or part['page']!=span['page'] or page['raw_text']!=part['text']):
            raise ValueError('continuation_source_mismatch')
        span['ocr_ranges']=part['ocr_ranges']
    for value in [entry,*[v for vs in entry['fields'].values() for v in vs]]:
        if ''.join(s['raw_text'] for s in value['source_segments'])!=value.get('text',entry['raw_text']):
            raise ValueError('continuation_quote_mismatch')
        for span in value['source_segments']:
            span['evidence_kind']='image_transcription_unreviewed'
    entry['ocr_status']='image_transcription_unreviewed'
    entry['image_reference']=dict(parts=joined['parts'],index_id=joined['index_id'],
        transcription_sha256=joined['reading_sha256'],review_status='ai_unreviewed')


def aligned_ruby(regions, kept, ruby):
    """NDL sometimes boxes the small print a few pixels above the main column."""
    x,y,u,v=regions[ruby['box']][2:]
    anchor=ruby.get('main_box')
    for i in kept:
        if i==ruby['box'] or (anchor is not None and anchor!=i):
            continue
        l,t,r,d=regions[i][2:]
        if not (0<u-x and x+u>l+r and y<v<=d):
            continue
        if 2*(u-x)>r-l:
            # At 131/賣先 the 59 px column has a 30 px annotation.
            # Allow rounding up only on a pinned right edge, fully inside
            # the column height. Never combine two rounding allowances.
            if (anchor==i and 2*(u-x)==r-l+1 and l<x<=r<u
                    and t<=y and 2*(v-y)<d-t):
                return True
            continue
        if t<=y:
            return True
        # Require an explicit, touching column and at least 95% overlap in height.
        if anchor==i and l<x<=r<u and t-y<=2 and 20*(t-y)<=v-y:
            return True
    return False


def verify_legacy(old, pages, review):
    """Account for the old quote, including excluded margins and any spillover."""
    from ..storage import canonical
    if review.get('redirect_unindexed'):
        identity_ok = 'headword_index' not in old and old['extraction_id'].startswith('992954_')
    else:
        index = old.get('headword_index', {})
        identity_ok = index.get('entry_id') == review['index_id'] and 'header_binding' not in index
    # The old parser sometimes attached the same whole-entry citations to
    # each numbered sense. Require a pin and validate every copy below.
    count=review.get('previous_sense_count',1)
    if (old['id']!=review['previous_id'] or digest(canonical(old))!=review['previous_sha256']
            or old.get('publication_status')!='provisional' or old.get('examples')
            or old.get('machine_extraction') or not old['senses'] or len(old['senses'])!=count
            or (count>1 and count!=len(pages[0]['lineage']['expected_fields']['definition']))
            or not identity_ok):
        raise ValueError('Changed previous publication')
    for sense in old['senses']:
        if (sense['review_status']!='provisional' or sense['definition_modern']
                or sense['ocr_status']!='uncorrected' or sense['modernization_status']!='not_created'):
            raise ValueError('Protected previous gloss')
    profile=load_profile('genkai')
    _,(left,)=prepare_section(profile,source_pages(profile,[pages[0]['page']]))
    _,(right,)=prepare_section(profile,source_pages(profile,[pages[1]['page']]))
    follow=right['lineage']['slots'][0]
    boxes=review['following_boxes']
    if (not set(review['margin'])<=set(left['lineage']['excluded'])
            or follow['index_id']!=review['following_id'] or follow['ocr_boxes'][:len(boxes)]!=boxes
            or not review['note']):
        raise ValueError('Unaccounted margin or following entry')
    expected=[]
    extension=review.get('missing_tail')
    if extension is not None:
        # A running title may have been appended to the incomplete entry.
        # Check its exact position and text in the excluded margin as well as
        # in the old citations below. Never discard a body box to make a join.
        margin=review['margin']
        evidence=review.get('trailing_margin', [])
        if len(set(margin))!=len(margin) or len(evidence)!=len(margin):
            raise ValueError('Missing trailing margin evidence')
        ref=left['lineage']
        for box,proof in zip(margin,evidence,strict=True):
            a,b,*xyxy=ref['ocr_regions'][box]
            if proof!=dict(box=box,xyxy=xyxy,quote=ref['ocr'][a:b]):
                raise ValueError('Changed trailing margin evidence')
    for page,part,kept,extras in zip(pages,pages[0]['lineage']['joined']['parts'],
            review['boxes'],[review['margin'],boxes],strict=True):
        ref=page['lineage']
        if kept!=[v['box'] for v in part['ocr_ranges']] or set(kept)&set(extras):
            raise ValueError('Unexpected OCR ranges')
        if extension is not None and page is pages[1]:
            # The original publication stopped at the page break. Require
            # the complete first fragment and pin the entire new prefix.
            # Several senses may repeat the same whole-entry citations.
            # Their count is pinned above and every copy is checked below.
            if (not review.get('redirect_unindexed') or not expected
                    or (count > 1 and not pages[0]['lineage']['expected_fields']['definition'][-1].endswith(part['text']))
                    or extras or review.get('additional_ruby')
                    or not matches_legacy_lines(old['original_text'],[c[-1] for c in expected])
                    or part['page']!=pages[0]['page']+1
                    or part['ocr_ranges']!=right['lineage']['leading_fragment']['ocr_ranges']
                    or extension!=dict(page=page['page'],sha256=digest(canonical(part)))):
                raise ValueError('Unverified extension of incomplete OCR')
            continue
        # A marginal reading may have its own OCR box omitted by the old
        # parser. Retain it in the new image evidence, never drop body text.
        omitted=set()
        ruby_key='additional_ruby' if page is pages[1] else 'opening_ruby'
        if ruby_key in review:
            for ruby in review[ruby_key]:
                box=ruby['box']
                if box not in kept or box in omitted or len(kept)<2 or not ruby['note']:
                    raise ValueError('Invalid continuation ruby')
                a,b,x,y,u,v=ref['ocr_regions'][box]
                if (ruby['xyxy']!=[x,y,u,v] or ruby['quote']!=ref['ocr'][a:b]
                        or not aligned_ruby(ref['ocr_regions'],kept,ruby)):
                    raise ValueError('Unverified continuation ruby')
                omitted.add(box)
        for box in kept+extras:
            if box in omitted:
                continue
            a,b,*_=ref['ocr_regions'][box]
            expected.append(('992954',page['page'],a,b,ref['ocr'][a:b]))
    for sense in old['senses']:
        if expected!=[(c['source_id'],c['page'],c['span_start'],c['span_end'],c['quote']) for c in sense['citations']]:
            raise ValueError('Previous citation mismatch')


def matches_legacy_lines(text, lines):
    """Permit optional line breaks only between verified complete OCR boxes."""
    offsets={0}
    for line in lines:
        offsets={i+len(part) for i in offsets for part in ([line,'\n'+line] if i else [line])
                 if text.startswith(part,i)}
    return len(text) in offsets


def check_empty_index(target, ref, review):
    """A new joined gloss must not silently displace an existing OCR gloss."""
    if (target['id']!=review['index_only_id'] or target['senses'] or target.get('examples')
            or target['headword_index'].get('definition_status')!='unlinked'
            or set(review)!={'index_only_id','index_id','following_id','record_sha256','boxes','note'}
            or not review['note']
            or review['boxes']!=[[r['box'] for r in part['ocr_ranges']] for part in ref['parts']]):
        raise ValueError('Expected an unoccupied, image-pinned continuation destination')


def plan_joined(records, existing, snapshot, catalog):
    """Bind a cross-page gloss while retaining the identity and history of any earlier OCR."""
    from .genkai_binding import _publication_plan
    from ..storage import canonical
    if not records:
        return [],[]
    record,=records
    pages=snapshot['pages']
    ref=pages[0]['lineage']['joined']
    review=json.loads(READINGS.parent.parent.joinpath(f"genkai-{pages[1]['page']}-join.json").read_bytes())
    key=review['index_id']
    if (key!=ref['index_id'] or review['following_id']!=ref['following_id']
            or record['record_sha256']!=review['record_sha256'] or record['image_reference']['parts']!=ref['parts']):
        raise ValueError('Joined record is not the inspected extraction')
    target,=[o for o in existing if o.get('headword_index',{}).get('entry_id')==key]
    if 'machine_extraction' in target:
        if target['machine_extraction'].get('image_correction',{}).get('joined')!=review:
            raise ValueError('Another extraction already occupies this entry')
        return _publication_plan(records,existing,snapshot,catalog)
    redirect=review.get('redirect_unindexed',False)
    if 'index_only_id' in review:
        check_empty_index(target,ref,review)
        old=None
    elif redirect:
        old,=[o for o in existing if o['id']==review['previous_id']]
        if target['senses'] or target['id']==old['id']:
            raise ValueError('Continuation destination already occupied')
    else:
        old=target
    rows=existing
    if old is not None:
        verify_legacy(old,pages,review)
        rows=[o for o in existing if o['id']!=old['id']]
        if not redirect:
            rows.append(dict(old,senses=[]))
    items,errors=_publication_plan(records,rows,snapshot,catalog)
    if errors:
        return [],errors
    item,=items
    detail=item['detail']
    if detail['id']!=target['id'] or not item['added_senses'] or item.get('redirect'):
        raise ValueError('Continuation changed the target identity')
    machine=detail['machine_extraction']
    audit=dict(joined=review,audit_sha256=digest(canonical(review)),quote_sha256=digest(record['raw_text'].encode()))
    if old is not None:
        machine.update(previous_ocr_text=old['original_text'],previous_ocr_senses=old['senses'])
        audit.update(previous_id=old['id'],headword=old['headword'])
    machine['image_correction']=audit
    if redirect:
        item['redirect']=machine['image_correction']
        item['redirect']['previous_sha256']=review['previous_sha256']
    machine['image_reference']={**machine['image_reference'],'category':'左頁下段から次のコマの右頁上段',
                                'ocr_boxes':review['boxes'][0]}
    detail['original_text']=record['raw_text']
    return items,errors
