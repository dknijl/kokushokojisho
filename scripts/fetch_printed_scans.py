"""Fetch the exact IIIF image associated with each selected OCR canvas."""
import argparse
import json
import re
import urllib.parse
import urllib.request
from pathlib import Path

from kokusho_etl.langextract.corpus import load_profile, source_pages
from kokusho_etl.langextract.printed_layout import CONFIG
from kokusho_etl.providers import Downloader, SourceRedirect, artifact, batch_for, safe_url
from kokusho_etl.storage import canonical, digest, save_immutable


class ScanRedirect(SourceRedirect):
    """Allow only NDL's image delivery redirect for the requested work."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        source = re.fullmatch(r'https://dl\.ndl\.go\.jp/api/iiif/([0-9]+)/R[0-9]{7}/full/full/0/default\.jpg',
                              req.full_url)
        target = urllib.parse.urlsplit(newurl)
        if (source and code == 307 and target.scheme == 'https'
                and target.netloc == 'dss-r4-prod-contents-download.s3.amazonaws.com'
                and re.fullmatch(r'/[a-f0-9-]{36}/digidepo_' + source[1] +
                                 r'_pn_null_[a-f0-9-]{36}\.jpg', target.path)):
            return urllib.request.HTTPRedirectHandler.redirect_request(
                self, req, fp, code, msg, headers, newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def image_url(canvas, page):
    pid, n = page['source_id'], page['page']
    base = f'https://dl.ndl.go.jp/api/iiif/{pid}'
    if (type(n) is not int or n < 1 or str(canvas['label']) != str(n)
            or canvas['@id'] != page['iiif_canvas_id'] or canvas['@id'] != f'{base}/canvas/{n}'
            or not page['line_regions']):
        raise ValueError('Image and OCR canvas differ or OCR coordinates are missing')
    painting, = canvas['images']
    resource = painting['resource']
    service = resource['service']['@id']
    if (painting['on'] != canvas['@id'] or painting['motivation'] != 'sc:painting'
            or resource['format'] != 'image/jpeg'
            or service != f'{base}/R{n:07d}'
            or resource['@id'] != service + '/full/full/0/default.jpg'
            or any(resource[k] != canvas[k] for k in ('width', 'height'))):
        raise ValueError('Unexpected NDL image identity')
    return safe_url(resource['@id'])


def acquire(page, canvas, folder, pinned, client):
    url = image_url(canvas, page)
    path = folder / f"{page['page']}.jpg"
    receipt = path.with_suffix('.iiif.json')
    identity = dict(canvas=canvas['@id'], url=url, batch_id=page['batch_id'],
                    ocr_sha256=page['input_sha256'])
    if receipt.exists():
        saved = json.loads(receipt.read_bytes())
        if any(saved[k] != v for k,v in identity.items()) or (pinned and pinned != saved['sha256']):
            raise ValueError('Image receipt conflicts with the source')
        pinned = saved['sha256']
    if path.exists():
        data = path.read_bytes()
        if not pinned:
            raise ValueError(f'Unverified existing image at {path}. Inspect it before reuse.')
    else:
        data, _ = client.get(url)
    checksum = digest(data)
    if (not data.startswith(b'\xff\xd8\xff') or not data.endswith(b'\xff\xd9')
            or (pinned and checksum != pinned)):
        raise ValueError(f'Invalid or changed scan for {url}')
    # Pin the response before linking the image. An interrupted run can retry.
    save_immutable(receipt, canonical(dict(**identity, sha256=checksum)))
    save_immutable(path, data)
    return path, checksum


def fetch(dictionary, numbers):
    profile = load_profile(dictionary)
    layout = json.loads(CONFIG.read_bytes())[profile['source_id']]
    pages = source_pages(profile, sorted(set(numbers)))
    batch_id, batch = batch_for(pages[0]['source'])
    manifest = json.loads(artifact(batch, 'manifest.json'))
    canvases = manifest['sequences'][0]['canvases']
    client = Downloader()
    client.opener = urllib.request.build_opener(ScanRedirect())
    for page in pages:
        if page['batch_id'] != batch_id:
            raise ValueError('Source changed during acquisition')
        canvas, = [c for c in canvases if c['@id'] == page['iiif_canvas_id']]
        pin = layout['images'].get(str(page['page']))
        print(*acquire(page, canvas, Path('data/processed')/layout['folder'], pin, client), flush=True)


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dictionary', choices=['genkai', 'jirin'])
    parser.add_argument('pages', type=int, nargs='+')
    args=parser.parse_args()
    fetch(args.dictionary, args.pages)
