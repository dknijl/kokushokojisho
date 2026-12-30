"""Byte offsets for already validated, immutable NDL OCR volumes."""
import json
from functools import lru_cache
from pathlib import Path

from kokusho_etl.langextract.corpus import line_regions
from kokusho_etl.langextract.early import excluded_pages
from kokusho_etl.ocr import checked_batch, read_ocr
from kokusho_etl.providers import artifact, source_config
from kokusho_etl.storage import digest


INDEX = Path(__file__).with_suffix('.json')


def build_index(batch):
    # Only a volume that passes the normal whole-book checks is eligible.
    _, records, _ = read_ocr(batch)
    raw = artifact(batch, 'fulltext.json')
    offsets = []
    start = raw.index(b'[ {') + 2
    for number, record in enumerate(records, 1):
        last = number == len(records)
        end = raw.index(b' } ]' if last else b' }, {\n', start) + 2
        if record['page'] != number or json.loads(raw[start:end]) != record:
            raise ValueError(f'Unexpected OCR layout on page {number}')
        offsets.append(start)
        start = end + 2
    return offsets + [end + 2]


@lru_cache(maxsize=1)
def index():
    return json.loads(INDEX.read_bytes()) if INDEX.is_file() else {}


def indexed_pages(profile, numbers):
    """Return None for unindexed or newer editions to use the full reader."""
    pid = profile['source_id']
    record = index().get(pid)
    if not record or profile['dictionary'] != 'coordinate' or profile['examples']:
        return None
    source = source_config('ndl', pid)
    batch_id, batch = checked_batch(source)
    if record['batch'] != batch_id:
        return None
    manifest = json.loads(artifact(batch, 'manifest.json'))
    raw = artifact(batch, 'fulltext.json')
    canvases = {int(c['label']): c for c in manifest['sequences'][0]['canvases']}
    offsets = record['offsets']
    if len(offsets) != len(canvases)+1:
        raise ValueError('OCR index differs from canvas count')
    excluded = excluded_pages(profile, tuple(numbers))
    result = []
    for n in numbers:
        if type(n) is not int or n not in canvases:
            raise ValueError('Requested page is not available')
        if n in excluded:
            continue
        row = json.loads(raw[offsets[n-1]:offsets[n]-2])
        canvas = canvases[n]
        if (row['id'] != f'{pid}_{n}' or row['book'] != pid or row['page'] != n
                or canvas['@id'] != f'https://dl.ndl.go.jp/api/iiif/{pid}/canvas/{n}'):
            raise ValueError('OCR index points to another page')
        text = row['contents']
        result.append(dict(id=row['id'],source_id=pid,page=n,raw_text=text,
                           source_url=f'https://dl.ndl.go.jp/pid/{pid}/1/{n}',
                           iiif_canvas_id=canvas['@id'],image_region=None,volume=profile['volume'],
                           line_regions=line_regions(text,row.get('coordjson'),canvas),source=source,
                           batch_id=batch_id,input_sha256=digest(text.encode()),
                           has_previous=n>1,has_next=n<len(canvases)))
    return result


if __name__ == '__main__':
    from scripts.index_dainihon_anchors import SOURCES
    volumes = {}
    for pid in SOURCES:
        batch_id, batch = checked_batch(source_config('ndl',pid))
        volumes[pid] = dict(batch=batch_id, offsets=build_index(batch))
    INDEX.write_text(json.dumps(volumes, separators=(',',':'))+'\n')
