"""Validate model output against unmodified OCR, without repairing it.

All offsets are Unicode codepoints, half-open. Text equality proves grounding,
not that an OCR reading or a model's semantic boundary is correct.
"""
from ..storage import canonical

FIELDS = frozenset(('headword','reading','historical_reading','definition',
                    'part_of_speech','variants','onyomi','kunyomi','examples',
                    'citations','category','annotations'))


def numbered_offsets(raw, values):
    """Accept repeated text only within an exact, complete list in print order."""
    from .genkai_numbers import SENSE_NUMBERS
    if not 2<=len(values)<=len(SENSE_NUMBERS) or raw.count('【')!=1 or raw.count('】')!=1:
        return None
    body=raw.partition('】')[2]
    cursor=len(raw)-len(body)
    offsets=[]
    for number,value in zip(SENSE_NUMBERS,values):
        marker='('+number+')'
        if not raw.startswith(marker+value,cursor) or any('('+n+')' in value for n in SENSE_NUMBERS):
            return None
        offsets.append(cursor+len(marker))
        cursor+=len(marker)+len(value)
    return offsets if cursor==len(raw) else None


def validate_extraction(extraction, text, *, clipped_left=False, clipped_right=False, framed=False,
                        numbered_alignment=False):
    """Return independently grounded fields or reject the whole candidate."""
    if extraction.get('extraction_class') != 'entry':
        raise ValueError('unsupported_extraction_class')
    interval = extraction.get('char_interval') or {}
    start, end = interval.get('start_pos'), interval.get('end_pos')
    raw = extraction.get('extraction_text')
    if (type(start) is not int or type(end) is not int or
            not 0 <= start < end <= len(text) or not isinstance(raw,str) or
            text[start:end] != raw):
        raise ValueError('entry_span_mismatch')
    if (start == 0 and clipped_left) or (end == len(text) and clipped_right):
        raise ValueError('entry_touches_chunk_boundary')
    attributes = extraction.get('attributes')
    if not isinstance(attributes,dict) or set(attributes)-FIELDS:
        raise ValueError('unsupported_attributes')
    fields = {}
    for name, value in attributes.items():
        values = [value] if isinstance(value,str) else value
        if value is None: values = []
        if not isinstance(values,list) or any(not isinstance(v,str) or not v for v in values):
            raise ValueError('invalid_attribute_shape:'+name)
        spans = []
        for position,v in enumerate(values):
            offset = raw.find(v)
            if offset < 0: raise ValueError('attribute_absent:'+name)
            if raw.find(v,offset+1) >= 0:
                # 名 can recur in a gloss such as 小キ灌木ノ名. Locate the
                # model's POS only when the printed frame is unambiguous.
                marker = '('+v+')【'
                if framed and name=='part_of_speech' and raw.count('【')==1 and raw.count(marker)==1:
                    offset = raw.index(marker)+1
                elif (framed and name=='part_of_speech' and '【' not in raw and
                      raw.count('('+v+')')==1 and raw.index('('+v+')')==raw.index('(')):
                    offset = raw.index('(')+1
                elif framed and name=='headword' and raw.count('【')==1 and raw.count('【'+v+'】')==1:
                    offset = raw.index('【'+v+'】')+1
                elif (framed and name=='variants' and len(values)==len(set(values))
                      and raw.count('】')==raw.count('〈')==raw.count('〉')==1
                      and '】〈'+'・'.join(values)+'〉' in raw
                      and all('・' not in item for item in values)):
                    # 珍 has 美 in both the variant list and the gloss.
                    # Bind only the complete, ordered list adjacent to the head.
                    offset = raw.index('】〈')+2+sum(len(item)+1 for item in values[:position])
                elif (framed and name=='definition' and numbered_alignment
                      and (offsets:=numbered_offsets(raw,values)) is not None):
                    offset=offsets[position]
                elif (framed and name=='definition' and not numbered_alignment and len(values)==2
                      and raw.count('】')==raw.count('(一)')==raw.count('(二)')==1
                      and '(三)' not in raw
                      and raw.endswith('】(一)'+values[0]+'(二)'+values[1])):
                    # In 巖, 岩。 ends sense one and is also the entire second
                    # sense. Require the model's complete list, in print order.
                    offset = raw.index(('(一)','(二)')[position])+3
                elif framed and name in ('reading','headword') and raw.startswith(v+'(') and (
                        name=='reading' or '【' not in raw):
                    offset = 0
                else:
                    raise ValueError('attribute_ambiguous:'+name)
            span = {'text':v,'start':start+offset,'end':start+offset+len(v)}
            if span not in spans: spans.append(span)
        fields[name] = spans
    if len(fields.get('headword',[])) != 1:
        raise ValueError('one_headword_required')
    return {'raw_text':raw,'start':start,'end':end,'fields':fields,
            'boundary_status':'machine_unreviewed','ocr_status':'uncorrected'}


def reconcile(entries):
    """Deduplicate identical overlap results; quarantine conflicting boundaries."""
    unique = {}
    for entry in entries:
        unique.setdefault((entry['start'],entry['end'],canonical(entry['fields'])),entry)
    ordered = sorted(unique.values(),key=lambda e:(e['start'],e['end']))
    conflicts = set()
    for i, entry in enumerate(ordered):
        for j in range(i+1,len(ordered)):
            other = ordered[j]
            if other['start'] >= entry['end']: break
            conflicts.update((i,j))
    return ([e for i,e in enumerate(ordered) if i not in conflicts],
            [{'reason':'conflicting_entry_boundaries','candidate':e}
             for i,e in enumerate(ordered) if i in conflicts])
