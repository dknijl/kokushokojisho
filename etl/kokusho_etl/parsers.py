"""Edition-specific layout extraction. Every result remains a review candidate."""
import re
from defusedxml import ElementTree
from .storage import canonical, digest

PARSER_VERSION = 'genkai-992954-layout-v2'
HEAD = re.compile(r'^[{〔]?([ぁ-ゖーゝゞ]+(?:[-・][ぁ-ゖーゝゞ]+)*)(?=[\s(（名副動形代感接助数〓·、クグスズルムブフツヌ])')
SENSE = re.compile(r'[（(]([一二三四五六七八九十]+)[）)]')


def parse_layout(xml: bytes, page_key: str, seq: int, canvas: str | None):
    if len(xml) > 8 * 1024 * 1024:
        raise ValueError('Layout XML exceeds size limit')
    root = ElementTree.fromstring(xml)
    page = root.find('PAGE')
    if page is None:
        raise ValueError('Missing PAGE in NDL layout')
    if re.fullmatch(r'[0-9]+_[0-9]+',page_key):
        expected=f"{page_key.split('_')[0]}_R{seq:07d}.jp2"
        if page.get('IMAGENAME') != expected:
            raise ValueError('Layout image identity does not match the requested source page')
    width, height = int(page.attrib['WIDTH']), int(page.attrib['HEIGHT'])
    if not 0 < width < 100000 or not 0 < height < 100000:
        raise ValueError('Invalid original-image dimensions')
    lines = []
    for index, line in enumerate(page.iter('LINE')):
        a = line.attrib
        if not a.get('STRING'):
            continue
        bbox = [int(a[k]) for k in ('X', 'Y', 'WIDTH', 'HEIGHT')]
        x, y, w, h = bbox
        if min(bbox) < 0 or x + w > width or y + h > height:
            raise ValueError('OCR coordinate outside original image')
        lines.append({'text': a['STRING'], 'bbox': bbox, 'provider_order': a.get('ORDER'),
                      'type': a.get('TYPE'), 'confidence': float(a.get('CONF', 0)), 'index': index})
    # Preserve provider text order for immutable codepoint spans, independent of
    # the dictionary-specific reading order used by the extractor below.
    offset = 0
    for line in lines:
        line['start'], line['end'] = offset, offset + len(line['text'])
        offset = line['end'] + 1
    return {'page_key': page_key, 'seq': seq, 'raw_text': '\n'.join(l['text'] for l in lines),
            'lines': lines, 'width': width, 'height': height, 'canvas_id': canvas}


def genkai_reading_order(page):
    """Two leaves, each with three horizontal tiers of vertical text.

    Measured on PID 992954. Narrow ruby and marginal running titles are retained
    in the stored layout but excluded from main-text candidate assembly.
    """
    width, height = page['width'], page['height']
    body = [line for line in page['lines']
            if .09 * width < line['bbox'][0] < .85 * width
            and .12 * height < line['bbox'][1] < .93 * height
            and line['bbox'][2] >= .008 * width]
    def position(line):
        x, y, _, _ = line['bbox']
        leaf = 0 if x >= width / 2 else 1
        tier = 0 if y < .39 * height else 1 if y < .66 * height else 2
        return leaf, tier, -x, y, line['index']
    return sorted(body, key=position)


def extract_genkai(pages):
    candidates = []
    current = None
    previous_seq = None
    for page in sorted(pages, key=lambda p: p['seq']):
        if previous_seq is not None and page['seq'] != previous_seq + 1:
            raise ValueError('Extraction pages must be consecutive to preserve continuations')
        previous_seq = page['seq']
        for line in genkai_reading_order(page):
            match = HEAD.match(line['text'])
            if match:
                if current:
                    candidates.append(finalize(current, complete=True))
                # Geometry anchors survive text correction; changed segmentation
                # requires an explicit reviewed key mapping, never hash identity.
                x, y, _, _ = line['bbox']
                current = {'schema_version': 1, 'source_entry_key': f"{page['page_key']}:x{x}:y{y}",
                           'headword_original': match[1], 'reading_original': None,
                           'part_of_speech': None, 'segments': [], 'forms': [], 'requires_review': True}
            if current:
                current['segments'].append({'page_key': page['page_key'], 'start': line['start'],
                                            'end': line['end'], 'quote': line['text'], 'bbox': line['bbox']})
    if current:
        candidates.append(finalize(current, complete=False))
    return candidates


def finalize(candidate, complete):
    original = '\n'.join(s['quote'] for s in candidate['segments'])
    markers = list(SENSE.finditer(original))
    senses = []
    if markers:
        for i, marker in enumerate(markers):
            end = markers[i+1].start() if i+1 < len(markers) else len(original)
            senses.append({'source_label': marker[1], 'definition_original': original[marker.end():end].strip(),
                           'definition_modern': '', 'evidence': candidate['segments']})
    if not senses or any(not sense['definition_original'] for sense in senses):
        # Broken numbering cannot establish a sense boundary. Retain the whole
        # source entry as an unresolved candidate for the reviewer to divide.
        senses = [{'source_label': None, 'definition_original': original, 'definition_modern': '',
                   'evidence': candidate['segments']}]
    candidate.update(original_text=original, senses=senses, boundary_complete=complete,
                     ocr_status='uncorrected', extraction_status='machine_extracted')
    return candidate


def extraction_identity(asset_hash, pages, parser_version=PARSER_VERSION):
    return digest(canonical({'asset': asset_hash, 'pages': pages, 'parser': parser_version, 'schema': 1}))
