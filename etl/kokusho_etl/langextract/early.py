"""Scope NDL OCR to uncovered witnesses and require evidence of column alignment."""
import re
from ..jisho_goi import prepare_public_tables, ndl_location

VOLUMES = {'上': ('upper','3438233'), '中': ('middle','3438234'), '下': ('lower','3438235')}
DATASETS = {'iroha':'jiruisho','setsuyo':'bunmei'}
VERSION = 'vertical-heading-v1'


def excluded_pages(profile, selected):
    """Do not send even part of a transcribed page, including unresolved rows."""
    dataset = DATASETS.get(profile['dictionary'])
    if not dataset:
        return set()
    _, _, _, entries, report, _ = prepare_public_tables(dataset)
    locations = [loc for e in entries for loc in e['locations']]
    for error in report['exceptions']:
        for cell in error['row']['cells']:
            for url in cell['links']:
                if url.startswith('https://dl.ndl.go.jp/'):
                    locations.append(ndl_location(url,''))
    excluded = {c['page'] for c in locations if c['pid']==profile['source_id']}
    conflict = excluded.intersection(set(selected or []) | {e['page'] for e in profile['examples']})
    if conflict:
        raise ValueError('Existing transcription on these pages; use jisho-goi: ' + str(sorted(conflict)))
    return excluded


def check_layout(dictionary, entry, pages):
    """Reject a candidate spanning columns, tiers, or partial OCR lines.

    These witnesses have small glosses beneath large vertical headers. Merely
    following a header in the flattened OCR is insufficient evidence of a gloss.
    """
    if dictionary=='genkai' and any('joined' in p.get('lineage',{}) for p in pages.values()):
        from .genkai_continuation import check_joined
        return check_joined(entry,list(pages.values()))
    if dictionary not in DATASETS and 'lineage' not in pages[entry['source_segments'][0]['page_id']]:
        return
    if len(entry['source_segments']) != 1:
        raise ValueError('unresolved_cross_page_layout')
    span = entry['source_segments'][0]
    start,end = span['char_start'],span['char_end']
    page = pages[span['page_id']]
    if 'lineage' in page:
        from .image_page import check_slot
        check_slot(entry,page)
        return
    lines = [r for r in page['line_regions'] if r[0]<end and r[1]>start]
    if not lines or lines[0][0]!=start or lines[-1][1]!=end:
        raise ValueError('unresolved_ocr_line_boundary')
    head = entry['fields']['headword'][0]['source_segments']
    if (len(head)!=1 or head[0]['page_id']!=span['page_id'] or
            head[0]['char_start']!=start or head[0]['char_end']>lines[0][1]):
        raise ValueError('headword_outside_first_line')
    check_column(lines)


def check_column(lines):
    _,_,left,_,right,bottom = lines[0]
    width = right-left
    for _,_,x,y,x2,y2 in lines[1:]:
        if not left <= (x+x2)/2 <= right or abs(y-bottom)>width/2 or y2<=bottom:
            raise ValueError('unresolved_ocr_column_or_tier')
        bottom=y2


# Baseline only. An isolated box is a testable prediction, not proof of a word.
HEADER = r'[㐀-䶿一-鿿][㐀-䶿一-鿿々]{1,5}'
KANA = r'[ァ-ヺ][ァ-ヺヽヾー]{1,11}'


def _candidate(dictionary, text, lines, index):
    start,end,x,y,x2,y2 = lines[index]
    token = text[start:end]
    if dictionary=='iroha':
        pair = re.fullmatch(f'({HEADER})({KANA})', token)
        if pair:
            return *pair.groups(), 1
    if not re.fullmatch(HEADER,token) or token.endswith(('附','付','同','也')):
        return
    if dictionary=='setsuyo':
        # A vertically isolated title, without transferring the following title.
        aspect = (y2-y)/(x2-x)/len(token)
        if .60 <= aspect <= 1.45:
            return token,None,1
    elif index+1<len(lines):
        a,b,*_ = lines[index+1]
        if not text[end:a].strip() and re.fullmatch(KANA,text[a:b]):
            check_column(lines[index:index+2])
            return token,text[a:b],2


def predict(dictionary, pages):
    if dictionary not in DATASETS:
        raise ValueError('Missing vertical heading adapter')
    rows,issues=[],[]
    for p in pages:
        lines=p['line_regions']
        text=p['raw_text']
        if text.strip() and not lines:
            issues.append({'page_id':p['id'],'reason':'missing_verified_coordinates'})
        for i,line in enumerate(lines):
            try:
                match=_candidate(dictionary,text,lines,i)
            except ValueError as error:
                issues.append({'page_id':p['id'],'reason':str(error),'start':line[0],
                               'end':lines[i+1][1],'raw_text':text[line[0]:lines[i+1][1]]})
                continue
            if not match:
                continue
            head,reading,count=match
            quotes=[dict(page_id=p['id'],page=p['page'],start=a,end=b,quote=text[a:b],
                         bbox=[x,y,x2-x,y2-y],source_url=p['source_url'],canvas_id=p['iiif_canvas_id'])
                    for a,b,x,y,x2,y2 in lines[i:i+count]]
            rows.append(dict(id=f"{p['id']}_{line[0]}",source_id=p['source_id'],page=p['page'],
                             headword=head,reading=reading,senses=[],citations=quotes))
    return rows,issues
