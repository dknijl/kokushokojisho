"""Bounded NDL acquisition; only official HTTPS endpoints are reachable."""
from copy import deepcopy
import datetime as dt
from functools import lru_cache
import email.utils
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
import yaml
from .storage import canonical, digest, load_json, save_immutable

ALLOWED_HOSTS = {'lab.ndl.go.jp', 'dl.ndl.go.jp', 'ndlsearch.ndl.go.jp', 'kokusho.nijl.ac.jp'}
MAX_BYTES = 128 * 1024 * 1024


def safe_url(url: str) -> str:
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != 'https' or parsed.hostname not in ALLOWED_HOSTS or parsed.username or parsed.password or parsed.port not in (None, 443):
        raise ValueError('Only approved source HTTPS URLs are allowed')
    return url


class SourceRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        safe_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class Downloader:
    def __init__(self, interval=1.0):
        self.interval = interval
        self.previous = 0.0
        self.opener = urllib.request.build_opener(SourceRedirect())

    def get(self, url: str, limit=MAX_BYTES):
        safe_url(url)
        for attempt in range(4):
            time.sleep(max(0, self.previous + self.interval - time.monotonic()))
            self.previous = time.monotonic()
            request = urllib.request.Request(url, headers={'User-Agent': 'KokushoResearchETL/0.1', 'Accept-Encoding': 'identity'})
            try:
                with self.opener.open(request, timeout=45) as response:
                    if int(response.headers.get('Content-Length', '0')) > limit:
                        raise ValueError('Source exceeds byte limit')
                    data = response.read(limit + 1)
                    if len(data) > limit:
                        raise ValueError('Source exceeds byte limit')
                    return data, {'url': url, 'status': response.status, 'sha256': digest(data),
                                  'bytes': len(data), 'etag': response.headers.get('ETag'),
                                  'last_modified': response.headers.get('Last-Modified'),
                                  'acquired_at': dt.datetime.now(dt.timezone.utc).isoformat()}
            except urllib.error.HTTPError as error:
                if error.code not in (429, 500, 502, 503, 504) or attempt == 3:
                    raise
                retry = error.headers.get('Retry-After', '')
                try:
                    delay = float(retry)
                except ValueError:
                    try:
                        delay = email.utils.parsedate_to_datetime(retry).timestamp() - time.time()
                    except (ValueError, TypeError):
                        delay = 2 ** attempt
                if delay > 60:
                    raise ValueError('Retry-After exceeds this run budget; retry later') from error
                time.sleep(max(0, delay))


@lru_cache(maxsize=1)
def _sources(text):
    return yaml.safe_load(text)['sources']


def source_config(provider: str, external_id: str, manifest=Path('data/sources.yml')):
    if provider not in ('ndl', 'kokusho') or not re.fullmatch(r'[0-9]+', external_id):
        raise ValueError('Invalid provider or source id')
    sources = _sources(manifest.read_text())
    matches = [s for s in sources if s['provider'] == provider and s['external_id'] == external_id]
    if len(matches) != 1:
        raise ValueError('Source must have exactly one configured edition')
    return deepcopy(matches[0])


def check_rights(source):
    review = source.get('rights_review', {})
    if (source.get('rights_status') != 'approved'
            or not all(review.get(k) for k in ('reviewer', 'checked_at', 'evidence_url'))
            or not all(review.get(k) is True for k in ('display', 'transform', 'redistribute'))):
        raise ValueError('Source rights are not approved for display, transformation and redistribution')
    safe_url(review['evidence_url'])


def fetch_source(source, root=Path('data/raw'), pages=(), refresh=False):
    check_rights(source)
    if source['provider'] != 'ndl':
        raise ValueError('No unverified Kokusho acquisition endpoint is assumed; use its source link')
    pid = source['external_id']
    client = Downloader()
    endpoints = {'metadata.json': f'https://lab.ndl.go.jp/dl/api/book/{pid}',
                 'fulltext.json': f'https://lab.ndl.go.jp/dl/api/book/fulltext-json/{pid}',
                 'manifest.json': source['iiif_manifest_url'], 'terms.html': source['rights_url']}
    for page in pages:
        endpoints[f'page-{page}.xml'] = f'https://lab.ndl.go.jp/dl/api/page/layout/{pid}_{page}'
    records = {}
    for name, url in endpoints.items():
        request_key = digest(url.encode())
        cache = root / 'requests' / f'{request_key}.json'
        events = list((root / 'request_history' / request_key).glob('*.json'))
        if events:
            cache = max(events, key=lambda path: load_json(path)['acquired_at'])
        if cache.exists() and not refresh:
            record = load_json(cache)
            data = (root / 'objects' / record['sha256']).read_bytes()
            if digest(data) != record['sha256']:
                raise ValueError('Cached source hash mismatch')
        else:
            try:
                data, record = client.get(url)
                if name.endswith('.json'):
                    json.loads(data)
                if name.endswith('.xml') and b'<PAGE' not in data:
                    raise ValueError('Unexpected layout response')
                save_immutable(root / 'objects' / record['sha256'], data)
                event = root / 'request_history' / request_key / f'{digest(canonical(record))}.json'
                save_immutable(event, canonical(record))
            except (ValueError, OSError, urllib.error.URLError) as error:
                failure = {'url': url, 'error': str(error), 'at': dt.datetime.now(dt.timezone.utc).isoformat()}
                save_immutable(root / 'failures' / f'{time.time_ns()}.json', canonical(failure))
                raise
        records[name] = record
    metadata = json.loads((root / 'objects' / records['metadata.json']['sha256']).read_bytes())
    if metadata.get('id') != pid:
        raise ValueError('NDL returned a different source identity')
    iiif = json.loads((root / 'objects' / records['manifest.json']['sha256']).read_bytes())
    if iiif.get('@id') != source['iiif_manifest_url']:
        raise ValueError('IIIF manifest source identity mismatch')
    restrictions = [m.get('value') for m in iiif.get('metadata', []) if m.get('label') == 'Access Restrictions']
    if source['rights'] == 'PDM' and restrictions != ['PDM']:
        raise ValueError('Current IIIF rights no longer confirm the approved PDM source')
    batch = {'source': source, 'files': records}
    batch_id = digest(canonical(batch))
    save_immutable(root / 'batches' / f'{batch_id}.json', canonical(batch))
    return batch_id


def file_version(stat):
    """Identity of an immutable local file, including replacements with restored mtime."""
    return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns


@lru_cache(maxsize=128)
def _batch_info(path, version):
    batch = load_json(Path(path))
    return _edition(batch['source']), len(batch['files'])


def _edition(source):
    return source['provider'], source['external_id'], source['edition_label']


def batch_for(source, root=Path('data/raw')):
    # Re-scan so new batches participate immediately. Re-read the winning receipt
    # each time, caching only selection metadata for the other editions.
    matches = []
    edition = _edition(source)
    folder = root / 'batches'
    if not folder.is_dir():
        raise ValueError('Fetch this source first')
    with os.scandir(folder) as files:
        for entry in files:
            if entry.name.endswith('.json'):
                stat = entry.stat()
                key, count = _batch_info(entry.path, file_version(stat))
                if key == edition:
                    matches.append((count, stat.st_mtime_ns, Path(entry.path)))
    if not matches:
        raise ValueError('Fetch this source first')
    _, _, path = max(matches, key=lambda item: item[:2])
    batch = load_json(path)
    if _edition(batch['source']) != edition:
        raise ValueError('Source batch changed during selection')
    return path.stem, batch


def artifact(batch, name, root=Path('data/raw')):
    record = batch['files'].get(name)
    if not record:
        raise ValueError(f'Missing {name}; fetch the requested page range first')
    data = (root / 'objects' / record['sha256']).read_bytes()
    if digest(data) != record['sha256']:
        raise ValueError(f'Corrupt artifact: {name}')
    return data
