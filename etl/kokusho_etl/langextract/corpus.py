"""Plan immutable OCR windows, retaining page boundaries and every codepoint."""
import json
from pathlib import Path
from ..providers import source_config, batch_for, artifact, check_rights
from ..ocr import prepare_pages
from ..storage import canonical, digest
from .grounding import validate_extraction
from .early import VOLUMES, excluded_pages


def load_profile(dictionary, volume=None):
    if dictionary == 'ruiju':
        raise ValueError('Ruiju uses pinned KRM v1.2.7 TSV; use krm import, never LangExtract')
    if dictionary not in {'genkai','jirin','iroha','setsuyo'}:
        raise ValueError('Unsupported extraction dictionary')
    name = dictionary
    if dictionary == 'iroha':
        if volume not in VOLUMES:
            raise ValueError('Select an Iroha volume with --volume 上, 中 or 下')
        name += '-' + VOLUMES[volume][0]
    path = Path('config/extraction') / (name + '.json')
    if not path.is_file():
        raise ValueError('No approved extraction profile for ' + dictionary + '; inspect existing structured sources first')
    profile = json.loads(path.read_bytes())
    if profile['dictionary'] != dictionary or profile['input_kind'] != 'ndl_ocr':
        raise ValueError('Extraction profile identity mismatch')
    if volume is not None and profile['volume'] != volume:
        raise ValueError('This profile does not cover the requested volume')
    if ((dictionary=='iroha' and profile['source_id']!=VOLUMES[volume][1])
            or (dictionary=='setsuyo' and profile['source_id']!='3439535')):
        raise ValueError('Incorrect NDL edition for extraction profile')
    if not profile['examples']: raise ValueError('Real source examples are required')
    for example in profile['examples']:
        if not example.get('source_url') or not example.get('input_sha256'):
            raise ValueError('Example lacks provenance')
        for extraction in example['extractions']:
            validate_extraction(extraction, example['text'])
    return profile


def line_regions(text, layout, canvas):
    """Accept a whole page in provider order or no boxes. Never skip OCR letters."""
    try:
        tokens = json.loads(layout)
        if not isinstance(tokens,list):
            return []
        result = []
        cursor = 0
        for token in tokens:
            quote = token['contenttext']
            if quote == '':
                continue
            start = text.find(quote,cursor)
            if start < 0 or text[cursor:start].strip():
                return []
            x,y,right,bottom = (token[k] for k in ('xmin','ymin','xmax','ymax'))
            if not (0 <= x < right <= canvas['width'] and 0 <= y < bottom <= canvas['height']):
                return []
            cursor = start + len(quote)
            result.append([start,cursor,x,y,right,bottom])
        return [] if text[cursor:].strip() else result
    except (KeyError,TypeError,ValueError):
        return []


def enclosing_region(page, start, end):
    """Bounding rectangle of intersecting OCR lines, never inferred glyph positions."""
    boxes = [r for r in page.get('line_regions',[]) if r[0] < end and r[1] > start]
    if not boxes:
        return page.get('image_region')
    x,y = min(r[2] for r in boxes),min(r[3] for r in boxes)
    return [x,y,max(r[4] for r in boxes)-x,max(r[5] for r in boxes)-y]


def source_pages(profile, selected=None, limit=None):
    excluded = excluded_pages(profile, selected)
    source = source_config('ndl', profile['source_id']); check_rights(source)
    batch_id, batch = batch_for(source); check_rights(batch['source'])
    manifest = json.loads(artifact(batch, 'manifest.json'))
    if manifest.get('@id') != source['iiif_manifest_url']:
        raise ValueError('Manifest identity mismatch')
    restrictions = [m.get('value') for m in manifest.get('metadata', []) if m.get('label') == 'Access Restrictions']
    if restrictions != ['PDM']: raise ValueError('OCR extraction requires a verified PDM source')
    fulltext = json.loads(artifact(batch, 'fulltext.json'))
    rows = prepare_pages(source, fulltext, manifest)
    layouts = {r['page']:r.get('coordjson') for r in fulltext['list']}
    canvases = {int(c['label']):c for c in manifest['sequences'][0]['canvases']}
    by_number = {row[2]: row[3] for row in rows}
    for example in profile['examples']:
        text = by_number.get(example['page'])
        if (example['source_id'] != profile['source_id'] or text is None or
                digest(text.encode()) != example['input_sha256'] or
                text[example['page_char_start']:example['page_char_end']] != example['text']):
            raise ValueError('Few-shot example does not match the retained source')
    if selected and set(selected) - {row[2] for row in rows}:
        raise ValueError('Requested page is not available')
    if limit is not None and limit < 1: raise ValueError('--limit must be positive')
    result = [{'id': row[0], 'source_id': row[1], 'page': row[2], 'raw_text': row[3],
               'source_url': row[4], 'iiif_canvas_id': row[5], 'image_region': None,
               'line_regions': line_regions(row[3],layouts[row[2]],canvases[row[2]]),
               'volume': profile['volume'], 'source': source,
               'batch_id': batch_id, 'input_sha256': digest(row[3].encode()),
               'has_previous': row[2] > 1, 'has_next': row[2] < len(rows)}
              for row in sorted(rows, key=lambda r: r[2])
              if row[2] not in excluded and (not selected or row[2] in selected)]
    return result[:limit] if limit is not None else result


def windows(pages, size, overlap):
    """Adjacent pages share windows; skipped pages never become false neighbors."""
    if not 0 < overlap < size / 2: raise ValueError('Invalid overlap')
    if any('joined' in p.get('lineage',{}) for p in pages):
        if len(pages)!=2 or any('joined' not in p.get('lineage',{}) for p in pages):
            raise ValueError('Incomplete joined fragments')
        text=''.join(p['raw_text'] for p in pages)
        if len(text)>size:
            raise ValueError('Increase buffer to fit joined entry')
        mid=len(pages[0]['raw_text'])
        window=dict(text=text,group_start=0,group_end=len(text),clipped_left=False,clipped_right=False,
                    segments=[dict(page_id=pages[0]['id'],start=0,end=mid),
                              dict(page_id=pages[1]['id'],start=mid,end=len(text))])
        return [dict(window,id=digest(canonical(window)))]
    if len(pages)==1 and 'lineage' in pages[0]:
        from .image_page import column_windows
        return column_windows(pages[0],size)
    groups = []; current = []
    for page in pages:
        if current and (page['source_id'] != current[-1]['source_id'] or page['page'] != current[-1]['page'] + 1):
            groups.append(current); current = []
        current.append(page)
    if current: groups.append(current)
    result = []
    for group in groups:
        parts = []; segments = []; offset = 0
        for page in group:
            if parts: parts.append('\n'); offset += 1
            segments.append({'page_id': page['id'], 'start': offset, 'end': offset + len(page['raw_text'])})
            parts.append(page['raw_text']); offset += len(page['raw_text'])
        text = ''.join(parts); position = 0
        while position < len(text):
            end = min(len(text), position + size)
            value = {'text': text[position:end], 'segments': segments,
                     'group_start': position, 'group_end': end,
                     'clipped_left': position > 0 or group[0].get('has_previous', False),
                     'clipped_right': end < len(text) or group[-1].get('has_next', False)}
            value['id'] = digest(canonical(value))
            result.append(value)
            if end == len(text): break
            position = end - overlap
    return result


def source_spans(start, end, window, pages):
    """Map synthetic-window offsets back to original pages, excluding separators."""
    result = []
    for segment in window['segments']:
        a, b = max(start, segment['start']), min(end, segment['end'])
        if a >= b: continue
        page = pages[segment['page_id']]; lo, hi = a - segment['start'], b - segment['start']
        result.append({'page_id': page['id'], 'source_id': page['source_id'], 'volume': page['volume'],
                       'page': page['page'], 'char_start': lo, 'char_end': hi,
                       'raw_text': page['raw_text'][lo:hi], 'source_url': page['source_url'],
                       'iiif_canvas_id': page['iiif_canvas_id'], 'image_region': enclosing_region(page,lo,hi)})
    return result
