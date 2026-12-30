"""Read each requested OCR volume once and bind crops to the verified JPEG."""
from collections import defaultdict
from contextlib import contextmanager
from io import BytesIO
import json

from PIL import Image

from kokusho_etl.langextract.corpus import source_pages
from kokusho_etl.storage import digest
from scripts.editorial_jpeg import decode_region
from scripts.review_page_index import indexed_pages


def review_pages(keys):
    volumes = defaultdict(set)
    for source, number in keys:
        volumes[source].add(number)
    for source, numbers in volumes.items():
        profile = dict(dictionary='coordinate', source_id=source, volume='', examples=[])
        ordered = sorted(numbers)
        pages = indexed_pages(profile, ordered)
        if pages is None:
            pages = source_pages(profile, ordered)
        for page in pages:
            numbers.remove(page['page'])
            yield (source, page['page']), page
        if numbers:
            raise ValueError(f'Missing OCR for {source}: {sorted(numbers)}')


def decision_fragments(packet, decisions, *, line_indices=None):
    """Load only cited OCR lines when the decisions specify line indices per slot."""
    requested = defaultdict(set)
    for card in packet:
        slot = card['slot']
        if slot in decisions:
            indices = requested[card['source_id'], card['page']]
            if line_indices is not None:
                indices.update(line_indices[slot])

    fragments = {}
    for key, page in review_pages(requested):
        regions = page['line_regions']
        indices = range(len(regions)) if line_indices is None else sorted(requested[key])
        for i in indices:
            if not 0 <= i < len(regions):
                raise ValueError(f'OCR line {i} is outside {key}')
            start, end, *bounds = regions[i]
            fragments[*key, i] = dict(i=i, start=start, end=end,
                                      text=page['raw_text'][start:end], bbox=bounds)
    return fragments


@contextmanager
def checked_scan(path, canvas, ocr_sha256):
    proof = json.loads(path.with_suffix('.iiif.json').read_bytes())
    raw = path.read_bytes()
    if (proof['canvas'], proof['ocr_sha256'], proof['sha256']) != (canvas, ocr_sha256, digest(raw)):
        raise ValueError(f'Scan differs from captured OCR and image evidence: {path}')
    with Image.open(BytesIO(raw)) as image:
        yield image, raw, proof['sha256']


def scan_crops(image, raw, boxes):
    if not boxes:
        return
    if any(not (0 <= l < r <= image.width and 0 <= t < b <= image.height) for l,t,r,b in boxes):
        raise ValueError('Crop outside the source image')
    region = decode_region(raw, image.size, boxes) if image.mode == 'RGB' and image.format == 'JPEG' else None
    scan, dx, dy = region or (image, 0, 0)
    for l, t, r, b in boxes:
        yield scan.crop((l-dx, t-dy, r-dx, b-dy)).convert('RGB')


def short_definition_tiles(chosen):
    """Bind Dainihon short definitions to shared scans in rank order."""
    from concurrent.futures import ThreadPoolExecutor
    from pathlib import Path

    groups = defaultdict(list)
    for slot, card in enumerate(chosen, 1):
        card['slot'] = slot
        groups[Path(card['image'])].append(card)

    def render(group):
        path, cards = group
        ctx = cards[0]['image_context']
        with checked_scan(path, ctx['canvas'], ctx['ocr_sha256']) as (image, raw, sha):
            boxes = []
            for card in cards:
                if card['image_context'] != ctx:
                    raise ValueError(f'Inconsistent OCR on {path}')
                x,y,w,h = card['source']['bbox']
                left,top,right,bottom = zip((x,y,x+w,y+h), *(q[2:] for q in card['parts']), strict=True)
                boxes.append((max(0,int(min(left))-92), max(0,int(min(top))-50),
                              min(image.width,int(max(right))+31), min(image.height,int(max(bottom))+70)))
            result = []
            for card, box, tile in zip(cards, boxes, scan_crops(image, raw, boxes), strict=True):
                card.update(original_sha256=sha, bounds=box, crop_sha256=digest(tile.tobytes()))
                result.append((card['slot'], tile))
            return result

    with ThreadPoolExecutor(max_workers=3) as pool:
        return sorted(tile for group in pool.map(render, groups.items()) for tile in group)


def resolve_receipts(root, references, known):
    """Resolve missing immutable review receipts in at most one tree walk."""
    pending = defaultdict(set)
    for item in references:
        sha = item['receipt_sha256']
        if sha not in known:
            pending[item['receipt']].add(sha)
    if not pending:
        return

    def match(path):
        if not path.is_file() or path.is_symlink():
            return
        sha = digest(path.read_bytes())
        if sha in pending[path.name]:
            known[sha] = str(path.resolve())
            pending[path.name].remove(sha)
            if not pending[path.name]:
                del pending[path.name]

    for name in list(pending):
        if not name or '/' in name or name in ('.', '..'):
            raise ValueError('Expected a receipt filename')
        match(root / name)
    if pending:
        for path in root.rglob('*'):
            if path.name in pending:
                match(path)
                if not pending:
                    break
    if pending:
        raise ValueError(f'Missing matching receipts: {sorted(pending)}')


def verify_approval_frames(root, scans, frames_by_page):
    """Check each page once and hash the approved crop pixels in entry order."""
    from concurrent.futures import ThreadPoolExecutor

    def verify_page(key):
        rows = frames_by_page[key]
        image = scans[key]
        expected = rows[0]['raw_ocr_sha256']
        if any(r['raw_ocr_sha256'] != expected for r in rows):
            raise ValueError(f'Inconsistent OCR for {key}')
        with checked_scan(root/image['file'], image['canvas'], expected) as (opened, raw, sha):
            if sha != image['sha256'] or opened.size != tuple(image['size']):
                raise ValueError(f'Original changed for {key}')
            bounds = [tuple(map(round, row['crop_bounds'])) for row in rows]
            return [digest(tile.tobytes()) for tile in scan_crops(opened, raw, bounds)]

    with ThreadPoolExecutor(max_workers=3) as pool:
        for rows, hashes in zip(frames_by_page.values(), pool.map(verify_page, frames_by_page), strict=True):
            for row, sha in zip(rows, hashes, strict=True):
                row['crop_rgb_sha256'] = sha


def bind_review_scan(root, work, path, page, expected):
    """Link an external original and its IIIF receipt without copying either."""
    import os
    root = root.resolve()
    work = work.resolve()
    path = path.resolve()
    if path.is_relative_to(root):
        return str(path.relative_to(root))
    if not work.is_relative_to(root) or type(page) is not int or page < 1:
        raise ValueError('Invalid review destination')
    receipt = path.with_suffix('.iiif.json')
    if receipt.is_symlink() or json.loads(receipt.read_bytes())['sha256'] != expected:
        raise ValueError('External original has a different receipt')
    if digest(path.read_bytes()) != expected:
        raise ValueError('External original changed')
    dest = work/f'{page}.jpg'
    for source, target in [(path,dest),(receipt,dest.with_suffix('.iiif.json'))]:
        try:
            os.link(source,target)
        except FileExistsError:
            if target.is_symlink() or not target.is_file() or (
                    not target.samefile(source) and target.read_bytes()!=source.read_bytes()):
                raise ValueError(f'Conflicting review original: {target}')
    return str(dest.relative_to(root))
