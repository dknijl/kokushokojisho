"""Align a complete prior excerpt with consecutive original Genkai OCR boxes."""
import re
from collections import Counter

from kokusho_etl.storage import canonical, digest, load_json
from scripts import scan_ocr

NUMBER = re.compile(r'（([一二三四五六七八九十])）')
DIGITS = '一二三四五六七八九十'


def candidates(original, reread):
    texts = [original]
    if reread and reread[0] == 'read':
        texts.extend(reread[1:])
    # Preserve the spelling from each pass. Both rereads use the same model.
    return Counter(s for s in texts if s.strip() and not re.search('[〓□�]', s))


def unique_alignment(body, boxes):
    """At most two witnesses per offset suffice to reject ambiguous paths."""
    paths = {0: [()]}
    for box in boxes:
        following = {}
        for start, prefixes in paths.items():
            for value in box:
                if body.startswith(value, start):
                    end = start + len(value)
                    dest = following.setdefault(end, [])
                    dest.extend(p + (value,) for p in prefixes[:2-len(dest)])
        paths = following
        if not paths:
            return None
    matches = paths.get(len(body), [])
    return matches[0] if len(matches) == 1 else None


def sense_roles(quotes):
    body = ''.join(quotes)
    if not body.endswith('。') or re.search('[「」〔〕【】〈〉()［］]', body):
        return None
    starts = []
    for i, quote in enumerate(quotes):
        if match := NUMBER.match(quote):
            if i and not quotes[i-1].endswith('。'):
                return None
            starts.append((i, match[1]))
        content = quote[match.end():] if match else quote
        if '（' in content or '）' in content:
            return None
    if not starts:
        return ['1'] * len(quotes)
    if starts[0][0] or len(starts) < 2 or ''.join(s for _, s in starts) != DIGITS[:len(starts)]:
        return None
    return [str(sum(i >= start for start, _ in starts)) for i in range(len(quotes))]


def proposal(item, boxes):
    title, reading = item['title'], item['reading']
    excerpt = item.get('excerpt') or ''
    if (not reading or ';' in title or not excerpt or item.get('unlocated')
            or item['reason'] == 'editorial_hold' or any(p != item['page'] for p, _ in item['boxes'])):
        return None
    heading = [reading, '（名）'] + ([title] if title else [])
    n = len(heading)
    if len(boxes) <= n or not (boxes[1]['(名)'] or boxes[1]['（名）']):
        return None
    if not any(s.replace('-', '') == reading for s in boxes[0]) or title and title not in boxes[2]:
        return None
    prefixes = {'', reading + '（名）' + title}
    if title:
        prefixes.update([title, reading + '（名）' + title + ' ', title + '。', title + ' '])
    paths = [q for prefix in prefixes if excerpt.startswith(prefix)
             if (q := unique_alignment(excerpt[len(prefix):], boxes[n:]))]
    if len(paths) != 1 or not (roles := sense_roles(paths[0])):
        return None
    quotes = paths[0]
    return dict(start=n, quotes=quotes, roles=roles, support=[b[q] for b,q in zip(boxes[n:], quotes, strict=True)])


def attach(items, images):
    engine = scan_ocr.engine_id()
    cache = scan_ocr.CACHE / (engine + '.json')
    results = load_json(cache)['results'] if cache.exists() else {}
    stats = Counter()
    for item in items:
        if item['pid'] != '992954':
            continue
        boxes = []
        for p, b in item['boxes']:
            image = images[f'992954/{p}']
            *rect, original = image['lines'][b]
            key = digest(canonical([image['sha'], rect]))
            boxes.append(candidates(original, results.get(key)))
        if row := proposal(item, boxes):
            item['aligned'] = row
            stats['full_excerpt'] += 1
            stats['multiple_boxes'] += len(row['quotes']) > 1
            stats['overlap_free'] += item.get('overlaps') == {}
    return stats
