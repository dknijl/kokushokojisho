"""Plan immutable OCR windows, retaining page boundaries and every codepoint."""
from functools import lru_cache
import json
from pathlib import Path
from ..providers import file_version, source_config
from ..ocr import checked_batch, read_ocr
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
            x, y, right, bottom = token['xmin'], token['ymin'], token['xmax'], token['ymax']
            if type(x) is bool or type(y) is bool or type(right) is bool or type(bottom) is bool:
                return []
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


REGION_CACHE_SIZE = 64


def _object_versions(batch):
    for name in ('manifest.json', 'fulltext.json'):
        path = Path('data/raw/objects') / batch['files'][name]['sha256']
        yield file_version(path.stat())


# A review batch often alternates among the three Iroha volumes. Keep a
# bounded set of decoded volumes so that selecting a page need not reload one.
@lru_cache(maxsize=3)
def _volume(batch_json, versions):
    manifest, raw, pages = read_ocr(json.loads(batch_json))
    canvases = {c['@id']: c for c in manifest['sequences'][0]['canvases']}
    index = {p[2]: p for p in pages}
    layouts = {r['page']: r.get('coordjson') for r in raw}

    def regions(n):
        page = index[n]
        return line_regions(page[3], layouts[n], canvases[page[5]])

    cached = lru_cache(maxsize=REGION_CACHE_SIZE)(regions)

    def page_regions(n, bulk):
        # A scan larger than the cache would evict hot pages and copy every box.
        if bulk:
            return regions(n)
        return [box.copy() for box in cached(n)]

    return index, page_regions


def source_pages(profile, selected=None, limit=None):
    if limit is not None and (type(limit) is not int or limit < 1):
        raise ValueError('--limit must be positive')
    selected = tuple(selected or ())
    excluded = excluded_pages(profile, selected)
    source = source_config('ndl', profile['source_id'])
    batch_id, batch = checked_batch(source)
    index, regions = _volume(canonical(batch), tuple(_object_versions(batch)))
    for example in profile['examples']:
        n = example['page']
        if type(n) is not int or n not in index:
            raise ValueError('Few-shot example does not match the retained source')
        text = index[n][3]
        start, end = example['page_char_start'], example['page_char_end']
        if (example['source_id'] != profile['source_id'] or
                digest(text.encode()) != example['input_sha256'] or
                type(start) is not int or type(end) is not int or
                not 0 <= start < end <= len(text) or text[start:end] != example['text']):
            raise ValueError('Few-shot example does not match the retained source')
    if any(type(n) is not int or n not in index for n in selected):
        raise ValueError('Requested page is not available')
    numbers = sorted(set(selected or index) - excluded)[:limit]
    result = []
    for n in numbers:
        key, pid, _, text, url, canvas = index[n]
        result.append(dict(id=key, source_id=pid, page=n, raw_text=text, source_url=url,
                           iiif_canvas_id=canvas, image_region=None, volume=profile['volume'],
                           line_regions=regions(n, len(numbers) > REGION_CACHE_SIZE), source=source,
                           batch_id=batch_id, input_sha256=digest(text.encode()),
                           has_previous=n > 1, has_next=n < len(index)))
    return result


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
