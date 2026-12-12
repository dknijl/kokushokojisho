"""Edition-scoped dictionary extraction from NDL's coordinate OCR.

Every character remains traceable to the immutable fulltext artifact. Extracted
entries are published as uncorrected machine interpretations, never human review.
"""
import bisect
import json
import re
import statistics
from .storage import canonical, digest

VERSION = 'ndl-coordinate-dictionaries-v5'
ADAPTERS = {
    '992954': ('genkai', (.13,.395,.65,.94)),
    '863016': ('jirin', (.16,.395,.635,.92)),
    **{pid: ('dainihon', (.12,.32,.51,.70,.92)) for pid in
       ('1870620','1870644','1870670','1870700','1870727')},
}
KANA_HEAD = re.compile(r'^[{〔〓]?([ぁ-ゖゝゞー]+(?:[-－・·][ぁ-ゖゝゞー]+)*)')
POS = re.compile(r'[（(](名|代|副|形動|形|自動|他動|自|他|動|感|接頭|接尾|接|助|連体|連語|熟語)([^）)]{0,12})[）)]')
NUMBER = re.compile(r'[（(]([一二三四五六七八九十]+)[）)]')
POS_TOKENS = {'名','代','副','形動','形','自動','他動','自','他','動','感','接頭','接尾','接','助','連体','連語','熟語'}


def measured_tiers(tokens, height, bounds, kind):
    """Locate inter-tier gutters in one leaf of the evaluated three-tier editions."""
    changes = [0] * (int(height)+2)
    for token in tokens:
        _,y,_,h = token['bbox']
        changes[int(y)] += 1
        changes[int(y+h)] -= 1
    density = []
    count = 0
    for change in changes:
        count += change
        density.append(count)
    cuts = []
    for expected in bounds[1:-1]:
        low, high = int((expected-.06)*height), int((expected+.06)*height)
        minimum = min(density[low:high])
        runs = []
        start = None
        for y in range(low,high+1):
            if y < high and density[y] == minimum:
                if start is None:
                    start = y
            elif start is not None:
                runs.append((start,y))
                start = None
        # The longest least-ink interval is the gutter. OCR rectangles may
        # cross it; assigning by their centers keeps those tokens together.
        start,end = max(runs,key=lambda r:(r[1]-r[0],-abs(sum(r)/2-expected*height)))
        cuts.append((start+end)/(2*height))
    top = .095
    if kind == 'jirin':
        starts = sorted(y for t in tokens for _,y,w,h in [t['bbox']]
                        if .10*height<y<.23*height and h>=2.5*w)
        if starts:
            # Horizontal running titles and isolated glyphs above the body
            # must not become prefixes of the first dictionary heading.
            clusters = [[y for y in starts if start<=y<=start+.025*height]
                        for start in starts]
            cluster = max(clusters,key=len)
            top = max(.08,cluster[len(cluster)//4]/height-.008)
    return (top,*cuts,bounds[-1])


def coordinate_lines(row, canvas, adapter):
    """Map provider tokens to exact raw spans, then order body columns by tier."""
    width,height = canvas['width'],canvas['height']
    if not width or not height:
        raise ValueError('Image dimensions required for dictionary extraction')
    coordinates = json.loads(row['coordjson'])
    if not coordinates:
        return []
    tokens = []
    cursor = 0
    for token in coordinates:
        quote = token['contenttext']
        # Empty provider boxes carry no text or source span. They must not
        # quarantine every other word on an otherwise aligned source page.
        if quote == '':
            continue
        start = row['contents'].find(quote,cursor)
        if start < 0:
            raise ValueError(f"OCR coordinates do not match raw text: {row['id']}")
        cursor = start + len(quote)
        x,y,x2,y2 = (token[k] for k in ('xmin','ymin','xmax','ymax'))
        if not (0 <= x < x2 <= width and 0 <= y < y2 <= height):
            raise ValueError('OCR coordinate outside source image')
        tokens.append(dict(page_id=row['id'],page=row['page'],start=start,end=cursor,
                           quote=quote,bbox=[x,y,x2-x,y2-y]))
    if not tokens:
        return []
    body_width = statistics.median(t['bbox'][2] for t in tokens)
    kind,bounds = adapter
    body = [t for t in tokens if .09*width < t['bbox'][0] < .835*width
            and t['bbox'][2] >= .68*body_width]
    leaf_bounds = {leaf:measured_tiers([t for t in body if (0 if t['bbox'][0]>=.48*width else 1)==leaf],height,bounds,kind)
                   for leaf in (0,1)} if kind in ('genkai','jirin') and len(bounds)==4 else {}
    groups = {}
    for token in body:
        x,y,w,h = token['bbox']
        leaf = 0 if x >= .48*width else 1
        limits = leaf_bounds.get(leaf,bounds)
        if not limits[0]*height <= y < limits[-1]*height:
            continue
        tier = bisect.bisect_right(limits,(y+h/2 if leaf_bounds else y)/height)-1
        if tier >= len(limits)-1:
            continue
        groups.setdefault((leaf,tier),[]).append(token)
    result = []
    for key,parts in sorted(groups.items()):
        columns = []
        for token in sorted(parts,key=lambda p:-p['bbox'][0]):
            x = token['bbox'][0]
            if not columns or columns[-1][0]-x > .65*body_width:
                columns.append((x,[]))
            columns[-1][1].append(token)
        baseline = min(t['bbox'][1] for t in parts)
        for x,tokens in columns:
            ordered = sorted(tokens,key=lambda t:t['bbox'][1])
            # Bound pages curve and tilt across a leaf. Compare nearby columns
            # instead of treating the highest character on the leaf as the
            # heading indent for every column.
            nearby = sorted(min(t['bbox'][1] for t in ts) for cx,ts in columns
                            if abs(cx-x)<=.08*width
                            and any(t['bbox'][3]>=1.5*t['bbox'][2] for t in ts))
            # Ignore one isolated high glyph when there are enough nearby
            # columns to establish the indent independently.
            local_baseline = nearby[len(nearby)//10] if leaf_bounds and nearby else baseline
            result.append({'text':''.join(t['quote'] for t in ordered),'segments':ordered,
                           'at_head_indent':ordered[0]['bbox'][1] <= local_baseline+.009*height})
    return result


def spaced_written_form(line, match):
    """Read separated spelling/POS boxes after a heading-sized vertical gap."""
    tokens = line['segments']
    if len(tokens) < 2 or len(match[1]) < 2 or tokens[0]['quote'] != match[0]:
        return None
    first, written = tokens[:2]
    if not re.fullmatch(r'[一-龥々〆ヶ]{1,18}',written['quote']):
        return None
    if written['quote'] in POS_TOKENS:
        return None
    pos = tokens[2]['quote'] if len(tokens)>2 and tokens[2]['quote'] in POS_TOKENS else None
    if len(written['quote']) < 2 and not pos:
        return None
    if not first.get('bbox') or not written.get('bbox'):
        return None
    gap = written['bbox'][1] - first['bbox'][1] - first['bbox'][3]
    # Ordinary word breaks are much narrower than a character. Require the
    # explicit spacing used between kana and written forms in this edition.
    if gap < (.5 if pos else .65) * max(first['bbox'][2],written['bbox'][2]):
        return None
    return {'written':written['quote'],'pos':pos,
            'header_end':match.end()+len(written['quote'])+len(pos or '')}


def separated_pos_header(line, match):
    """Accept a standalone POS box after a separately boxed kana heading."""
    tokens = line['segments']
    if len(tokens) < 3 or tokens[0]['quote'] != match[0]:
        return None
    first, label = tokens[:2]
    if label['quote'] not in POS_TOKENS or not first.get('bbox') or not label.get('bbox'):
        return None
    gap = label['bbox'][1] - first['bbox'][1] - first['bbox'][3]
    if gap < .25 * max(first['bbox'][2],label['bbox'][2]):
        return None
    return {'written':None,'pos':label['quote'],
            'header_end':match.end()+len(label['quote'])}


def parse_heading(line, kind):
    """Require a kana heading and edition-specific heading/part-of-speech cues."""
    text = line['text']
    match = KANA_HEAD.match(text)
    if not match or not line['at_head_indent']:
        return None
    original = match[1]
    reading = re.sub('[-－・·]','',original)
    if not 1 <= len(reading) <= 24:
        return None
    pos = POS.search(text,match.end(),min(len(text),match.end()+65))
    rest = text[match.end():]
    braced_written = None
    separated_header = None
    if kind == 'dainihon':
        # NDL often reads the small (名) as (40)/(イク). Preserve it in the
        # original, but do not invent a part of speech from those OCR errors.
        cue = re.match(r'[{〔]?[一-龥々〆ヶー・\s]{0,20}[（(]',rest)
        # A separately boxed kana heading followed by a braced spelling is
        # still a heading when OCR loses the POS. Do not infer a POS or repair
        # the reading, and do not apply this rule to arbitrary inline prose.
        if len(line['segments']) > 1 and line['segments'][0]['quote'] == match[0]:
            braced_written = re.fullmatch(r'\{([一-龥々〆ヶ]{1,18})',line['segments'][1]['quote'])
        if not pos and not cue and not braced_written:
            separated_header = spaced_written_form(line,match) or separated_pos_header(line,match)
            if not separated_header:
                return None
    elif kind == 'genkai' and not pos and re.match(r'(名|副|形|感|代|助|接)',rest):
        pos = re.match(r'(名|副|形|感|代|助|接)',rest)
    elif not pos:
        return None
    written = braced_written[1] if braced_written else (separated_header['written'] if separated_header else None)
    header_end = (match.end()+pos.end() if kind=='genkai' and pos and pos.string==rest else pos.end()) if pos else match.end()
    if braced_written and not pos:
        header_end += len(line['segments'][1]['quote'])
    if separated_header:
        header_end = separated_header['header_end']
    brackets = re.search(r'[\[〔「]([一-龥々〆ヶ]{1,18})[\]〕」]',text[match.end():header_end])
    if brackets:
        written = brackets[1]
    elif kind == 'dainihon':
        kanji = re.match(r'[{〔]?([一-龥々〆ヶ]{1,18})[（(]',rest)
        if kanji:
            written = kanji[1]
    elif kind == 'genkai' and pos:
        offset = 0
        for token in line['segments']:
            if offset == header_end and re.fullmatch(r'[一-龥々〆ヶ]{1,12}',token['quote']):
                written = token['quote'].strip('一') or None
                break
            offset += len(token['quote'])
    # The original reading is kana, with only printed separators removed.
    heading = dict(headword=written or reading,reading=reading,headword_original=original,
                written_form=written,part_of_speech=pos[1] if pos else (separated_header['pos'] if separated_header else None),
                header_end=header_end)
    if separated_header:
        heading['heading_method'] = 'spaced_written_form' if separated_header['written'] else 'separate_pos_label'
    return heading


def split_senses(text):
    """Split explicit, ordered sense numbers only; retain ambiguous text intact."""
    markers = list(NUMBER.finditer(text))
    if len(markers)>1 and [m[1] for m in markers] == list('一二三四五六七八九十')[:len(markers)]:
        senses = []
        preface = text[:markers[0].start()].strip()
        for i,marker in enumerate(markers):
            end = markers[i+1].start() if i+1<len(markers) else len(text)
            definition = text[marker.end():end].strip()
            if not definition:
                return [{'label':None,'definition_original':text}]
            senses.append({'label':marker[1], 'definition_original':
                           (preface+'\n' if i==0 and preface else '')+definition})
        return senses
    return [{'label':None,'definition_original':text}]


def extract_dictionary(source_id, rows, manifest):
    """Close entries at the next detected heading, retaining cross-page evidence."""
    if source_id not in ADAPTERS:
        raise ValueError('No evaluated adapter for this edition')
    adapter = ADAPTERS[source_id]
    canvases = {int(c['label']):c for c in manifest['sequences'][0]['canvases']}
    entries,unresolved = [],[]
    current = None

    def finish(complete):
        if not current:
            return
        original = '\n'.join(line['text'] for line in current['lines'])
        definition = original[current['header_end']:].strip()
        segments = [s for line in current['lines'] for s in line['segments']]
        if not complete or len(definition)<3 or len(original)>3000:
            unresolved.append({'id':current['id'],'reason':'incomplete_or_ambiguous_boundary'})
            return
        entry = {k:v for k,v in current.items() if k not in ('lines','header_end')}
        entry.update(original_text=original,senses=split_senses(definition),citations=segments,
                     status='machine_extracted',ocr_status='uncorrected',parser_version=VERSION)
        entries.append(entry)

    previous = 0
    for row in sorted(rows,key=lambda r:r['page']):
        if row['page'] != previous+1 or row['book']!=source_id or row['id']!=f"{source_id}_{row['page']}":
            raise ValueError('Source pages must be consecutive and belong to the selected edition')
        previous = row['page']
        try:
            lines = coordinate_lines(row,canvases[row['page']],adapter)
        except ValueError as error:
            finish(False);current=None
            unresolved.append({'page_id':row['id'],'reason':str(error)})
            continue
        for line in lines:
            heading = parse_heading(line,adapter[0])
            # A plausible but damaged heading is still a boundary. Do not merge
            # its definition into the preceding successfully parsed entry.
            first_text = line['segments'][0]['quote']
            uncertain_head = line['at_head_indent'] and (
                (re.fullmatch(r'[{〔]?[ぁ-ゖゝゞー]+(?:[-－・][ぁ-ゖゝゞー]+)*',first_text) and len(first_text)>1)
                or POS.search(line['text'],0,65))
            if uncertain_head and not heading:
                finish(True);current=None
                unresolved.append({'page_id':row['id'],'reason':'unresolved_heading','text':first_text})
            if heading:
                finish(True)
                first = line['segments'][0]
                x,y,_,_ = first['bbox']
                current = dict(heading,id=f'{source_id}_{row["page"]}_{int(x)}_{int(y)}',
                               source_id=source_id,page=row['page'],lines=[])
            if current:
                current['lines'].append(line)
        if not lines:
            finish(False);current=None
    finish(False)
    return entries,unresolved
