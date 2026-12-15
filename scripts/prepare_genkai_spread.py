"""Compile AI image readings into review labels and separate, unlabeled LX input.

The editorial sheet has ordered OCR offsets, original kana, POS, framed spelling
(or - for kana alone), and the gloss(es) separated by /. A ? flags uncertainty.
An absent printed POS is marked - in the sheet only. Hold unless a kana explanation.
No index spelling or OCR content is copied into the image reading.
"""
import argparse
import json
from pathlib import Path

from kokusho_etl.langextract.genkai_numbers import SENSE_NUMBERS
from kokusho_etl.langextract.grounding import kana_explanation
from kokusho_etl.langextract.corpus import load_profile,source_pages
from kokusho_etl.langextract.printed_layout import leading_ranges,prepare,provider_ranges
from kokusho_etl.langextract.genkai_binding import printed_reading,image_spellings,load_catalog,printed_headwords,printed_pos
from kokusho_etl.storage import digest
if __package__:
    from .genkai_locations import first_tier
else:
    from genkai_locations import first_tier

CONFIG=Path('config/extraction')


def include_printed_headings(n, layout, groups):
    """Expand only the image crop when the OCR misses the top of a column."""
    path = CONFIG/'transcriptions'/f'992954-{n}-headings.json'
    if not path.exists():
        return
    pins = json.loads(path.read_bytes())
    if (pins['image_sha256'] != layout['image_sha256'] or
            pins['ocr_sha256'] != layout['ocr_sha256'] or not pins['entries']):
        raise ValueError('Unverified printed heading source')
    rows = {r['index_id']: r for group in groups for r in group}
    for key, pin in pins['entries'].items():
        row = rows.get(key)
        if (not row or row['xyxy'] != pin['ocr_bounds'] or not pin['note'].strip()
                or row['fields']['reading'] != [pin['reading']]):
            raise ValueError('Changed printed heading or OCR bounds')
        left, top, right, bottom = row['xyxy']
        x, y, x2, y2 = pin['heading']
        if (not all(type(i) is int for i in pin['heading']) or
                not (left <= x < x2 <= right and 0 <= y < top <= y2 <= bottom)):
            raise ValueError('Heading must extend the same column above its OCR')
        row['xyxy'] = [left, y, right, bottom]
        row['printed_heading'] = pin


def examples(profile):
    # 992954/97 左頁中段. Retain the parallel glosses and kana-only heads.
    sample=profile['examples'][0]
    def example(rect,text,head,kana,pos,glosses):
        attrs=dict(headword=head,reading=[kana],part_of_speech=[pos],definition=glosses)
        return dict(page=97,source_url=sample['source_url'],xywh=rect,text=text,
            extractions=[dict(extraction_class='entry',extraction_text=text,attributes=attrs)])
    profile['examples'] += [
        example([1190,1230,130,810],'いさみ-はだ(名)市虎ノ風采。','いさみ-はだ','いさみ-はだ','名',['市虎ノ風采。']),
        example([797,1230,75,810],'いさめる(動)諫ムノ訛。','いさめる','いさめる','動',['諫ムノ訛。'])]
    numbered=profile['numbered_senses']
    numbered['examples'].append(example([1310,1230,147,825],
        'いさみ(名)【勇】(一)勇ムコト。イキホヒ。(二)市人ノ氣概ヲ衒フ者。市虎',
        '勇','いさみ','名',['勇ムコト。イキホヒ。','市人ノ氣概ヲ衒フ者。市虎']))
    for spec in [profile,numbered]:
        spec['prompt']+=' 【】が無い項目では、冒頭のかなと区切りをそのままheadwordとreading両方に引用する。品詞は中点を含め丸括弧内の全文。かぎ括弧の用例、角括弧の注も語釈本文に含め、一字も変えない。'
        spec['schema_fields']=['headword','reading','part_of_speech','definition']


def transcription_fields(line):
    """Keep spaces inside the printed gloss, e.g. Kilo gramme. on scan 206."""
    if line.startswith('@previous '):
        return line.split(maxsplit=2)
    body, marker, note = line.partition(' ?')
    return body.split(maxsplit=4) + (['?' + note] if marker else [])


def leading_fragment(page, key, fragment, first_offset):
    # On 419 the previous entry fills the entire first tier. The newline
    # before the next head is a layout separator with no provider box.
    prefix = page['raw_text'][:first_offset].removesuffix('\n')
    # On 444 the entry for 取 crosses an internal tier break. Keep its
    # literal offset in the ordered text, but no citation for the separator.
    if not prefix or prefix.replace('\n', r'\n') != fragment:
        raise ValueError('Leading OCR fragment differs from image reading')
    end = len(prefix)
    return dict(index_id=key, end=end, text=prefix, ocr_ranges=leading_ranges(page, end))


def build(n, *, revised=True, reread_only=False):
    base=load_profile('genkai')
    _,(page,)=prepare(base,source_pages(base,[n]))
    layout=page['printed_layout']
    initial_tier=first_tier(layout['leaves'],layout.get('box_order'))
    source=CONFIG/'transcriptions'/f'992954-{n}.txt'
    labels=[transcription_fields(line) for line in source.read_text().splitlines()]
    carry=None
    if labels[0][0]=='@previous':
        _,key,fragment=labels.pop(0)
        carry=leading_fragment(page,key,fragment,int(labels[0][0]))
    elif int(labels[0][0])!=0:
        raise ValueError('Missing preceding entry fragment')
    catalog=[e for e in load_catalog(base)['entries'] if e['page']==n]
    index_count=len(catalog)
    # A +offset is a separately inspected printed column missing from the
    # external TSV. It has no NINJAL identifier and cannot inherit one.
    for i,parts in enumerate(labels):
        if parts[0].startswith('+'):
            offset,kana,pos,form=parts[:4]
            parts[0]=str(int(offset[1:]))
            reading=kana.replace('-','')
            heads=[reading] if form=='-' else form.split('|')
            if any(e['reading']==reading and e['part_of_speech']==pos and
                   set(heads).intersection(e['headwords']) for e in catalog):
                raise ValueError('Supplement overlaps a catalog row')
            catalog.insert(i,dict(key=f"NDL:992954:{n}:{parts[0]}",reading=reading,
                                  part_of_speech=pos,headwords=heads))
    corrections=CONFIG/'transcriptions'/f'992954-{n}-boundaries.json'
    changes=json.loads(corrections.read_bytes()) if revised and not reread_only and corrections.exists() else []
    moved=set()
    for change in changes:
        pos=next(i for i,e in enumerate(catalog) if e['key']==change['key'])
        moved.update(e['key'] for e in catalog[max(0,pos-1):pos+1])
        line=labels[pos]
        a,b=change['new'],change['old']
        if (int(line[0])!=b or a==b or min(a,b)<=0 or max(a,b)>=len(page['raw_text'])
                or page['raw_text'][min(a,b):max(a,b)]!=change['ocr']):
            raise ValueError('Boundary correction does not match retained text')
        line[0]=str(a)
    reread=CONFIG/'transcriptions'/f'992954-{n}-reread.json'
    resolved=json.loads(reread.read_bytes()) if revised and reread.exists() else {}
    if resolved:
        if (moved.intersection(resolved['entries']) or resolved['image_sha256']!=layout['image_sha256']
                or not resolved['entries']):
            raise ValueError('Rereading requires the original scan and unchanged boundaries')
        pending=resolved['entries'].copy()
        for entry,parts in zip(catalog,labels,strict=True):
            if entry['key'] not in pending:
                continue
            fix=pending.pop(entry['key'])
            gloss=fix['gloss']
            if (len(parts)!=6 or not parts[5].startswith('?') or not parts[5][1:]
                    or digest(' '.join(parts).encode())!=fix['prior_sha256']
                    or not fix['note'].strip() or '〓' in gloss or '\n' in gloss
                    or not all(s.strip() for s in gloss.split('/'))):
                raise ValueError('Rereading must resolve an identified held gloss')
            parts[4:]=[gloss]
        if pending:
            raise ValueError('Rereading outside this spread')
    profile=json.loads((CONFIG/'genkai-100-section.json').read_bytes())['profile']
    profile.update(page=n,version=f'genkai-spread-{n}-1',image_sha256=layout['image_sha256'],
                   ocr_sha256=layout['ocr_sha256'])
    examples(profile)
    groups=[]
    for i,(entry,parts) in enumerate(zip(catalog,labels,strict=True)):
        offset,kana,pos,form,gloss,*flags=parts
        hold=' '.join(flags).removeprefix('?')
        if pos=='-':
            if entry['part_of_speech'] is not None or (not hold and not (
                    form=='-' and kana_explanation(kana,gloss) and '/' not in gloss and '|' not in gloss)):
                raise ValueError('An absent POS requires an empty index field and a kana explanation or hold')
            if not hold and not profile.get('kana_explanations'):
                profile['kana_explanations']=True
                profile['prompt']+=' 仮名そのものの解説で品詞がない場合は、冒頭の一字をheadwordとreadingにし、part_of_speechを省き、続く解説全体をdefinitionにする。'
        form,*variants=form.split('|')
        head=form if form!='-' else kana
        if variants and (form=='-' or [head,*variants]!=printed_headwords(entry,layout['image_sha256'])
                         or not all(variants)):
            raise ValueError('Printed variant order differs from index')
        if (kana.replace('-','')!=printed_reading(entry,layout['image_sha256']) or
                (None if pos=='-' else pos)!=printed_pos(entry,layout['image_sha256']) or
                head.replace('-','') not in image_spellings(entry,layout['image_sha256'])) and not hold:
            raise ValueError((entry['key'],kana,head,pos))
        # A note preceding the first sense number belongs to the whole entry.
        note,sep,rest=gloss.partition('|')
        if sep:
            if not (note and '/' in rest and '|' not in rest):
                raise ValueError('Expected an introductory note before numbered senses')
            if not (note.startswith('〔') and note.endswith('〕')):
                # 柄 has an etymology followed by a general description before (一).
                description=note
                if note.startswith('〔') and note.count('〔')==note.count('〕')==1:
                    etymology,_,description=note.partition('〕')
                    if len(etymology)==1 or any(c in etymology for c in '()【】/'):
                        raise ValueError('Invalid introductory etymology')
                if not (pos!='-' and description.endswith('。') and
                        not any(c in description for c in '〔〕()【】/')):
                    raise ValueError('Expected a complete introductory sentence after the headword')
                profile['unbracketed_preamble']=True
            gloss=rest
            profile['introductory_notes']=True
        senses=gloss.split('/')
        if not all(senses) or len(senses)>len(SENSE_NUMBERS): raise ValueError('Invalid senses')
        text=kana+('('+pos+')' if pos!='-' else '')+('【'+form+'】' if form!='-' else '')
        if variants:
            text+='〈'+'・'.join(variants)+'〉'
            profile['printed_variants']=True
        if sep:
            text+=note
        text+=gloss if len(senses)==1 else ''.join('('+k+')'+v for k,v in zip(SENSE_NUMBERS,senses))
        lo=int(offset); hi=int(labels[i+1][0]) if i+1<len(labels) else len(page['raw_text'])
        if not 0<=lo<hi<=len(page['raw_text']):
            raise ValueError('OCR boundaries must remain in reading order')
        spans=[]; ranges=[]
        for block in page['raw_text'][lo:hi].split('\n'):
            if block:
                spans+=provider_ranges(page,lo,lo+len(block))
                ranges.append([lo,lo+len(block)])
            lo+=len(block)+1
        regions=[layout['ocr_regions'][s['box']][2:] for s in spans]
        bbox=[int(f(vals)) for f,vals in zip([min,min,max,max],zip(*regions))]
        tier=page['raw_text'][:int(offset)].count('\n')
        label=('右頁','左頁')[(initial_tier+tier)//3]+'上中下'[tier%3]+'段'
        row=dict(quote=text,ranges=ranges,xyxy=bbox,location=label,hold=hold,index_id=entry['key'],
                 fields=dict(headword=[head],reading=[kana],part_of_speech=[pos],definition=senses))
        if pos=='-':
            del row['fields']['part_of_speech']
        if variants:
            row['fields']['variants']=variants
        if sep:
            row['fields']['annotations']=[note]
        if (not groups or len(groups[-1])>=3 or len(senses)>1 or
                len(groups[-1][-1]['fields']['definition'])>1 or groups[-1][0]['location']!=label
                or bool(groups[-1][-1]['hold'])!=bool(hold) or
                sum(len(r['quote']) for r in groups[-1])+len(text)>122):
            groups.append([])
        groups[-1].append(row)
    include_printed_headings(n, layout, groups)
    data=dict(profile=profile,groups=groups,passages=[''.join(r['quote'] for r in g) for g in groups],
        sheet_sha256=digest(source.read_bytes()),index_rows=index_count,
        status='見開き6段のAI判読、未校正。枠は【】、仮名区切りは-、語義番号は丸括弧で転記。品詞と活用種別は中点で区切り、傍訓と小字の活用列は省略。末尾の次コマへの続きは保留。')
    if len(layout['leaves'])==1:
        data['status']=data['status'].replace('見開き6段',('左頁' if initial_tier else '右頁')+'3段')
    if carry:
        data['leading_fragment']=carry
        data['status']+=' 冒頭の「'+carry['text']+'」は前コマ末項の続きとして別に保存。'
    if not revised:
        return data
    if changes or resolved:
        initial=build(n,revised=False)
        data['prior_sections']={profile['version']:initial}
        profile['version']=f'genkai-spread-{n}-2'
        if changes:
            data['boundary_changes']=changes
        if resolved:
            data['reread']=resolved
        if changes and resolved:
            # Replay the reread before applying an independent OCR boundary fix.
            prior=build(n,reread_only=True)
            prior.pop('prior_sections')
            if data['passages'] != prior['passages'] or data['profile'] != prior['profile']:
                raise ValueError('Boundary adjustment changed a reread passage or prompt')
            data['prior_sections'][prior['profile']['version']]=prior
            profile['version']=f'genkai-spread-{n}-3'
    if reread_only:
        return data
    # Keep earlier validation plans replayable. The prompt and text are unchanged.
    if any(('annotations' in r['fields'] or len(r['fields']['definition']) > 2) and any(r['quote'].count(v) > 1
            for v in r['fields']['definition']) for group in groups for r in group):
        data['prior_profiles']={profile['version']:profile.copy()}
        profile.update(version=profile['version']+'-numbered', numbered_alignment=True)
    path=CONFIG/f'genkai-{n}-section.json'
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
    print(path,len(labels),len(groups),sum(bool(r['hold']) for g in groups for r in g),'held')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('page',type=int)
    build(parser.parse_args().page)
