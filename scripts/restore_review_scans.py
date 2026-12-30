"""Restore receipt-pinned NDL scans for editorial batches."""
from http.client import HTTPSConnection, HTTPException
from urllib.error import URLError
from urllib.request import HTTPSHandler, build_opener

from scripts.fetch_printed_scans import Downloader, ScanRedirect


class ScanConnections(HTTPSHandler):
    """Per-worker HTTPS connections. urllib still enforces ScanRedirect."""

    def __init__(self):
        super().__init__()
        self.connections = {}

    def close(self):
        for conn in self.connections.values():
            conn.close()
        self.connections.clear()

    def https_open(self, req):
        if (req.get_method() != 'GET' or req.has_proxy() or req.has_header('Proxy-Authorization')
                or req.host not in ('dl.ndl.go.jp', 'dss-r4-prod-contents-download.s3.amazonaws.com')):
            return super().https_open(req)
        conn = self.connections.get(req.host)
        if conn is None:
            conn = HTTPSConnection(req.host, timeout=req.timeout, context=self._context)
            self.connections[req.host] = conn
        try:
            conn.request('GET', req.selector, headers=dict(req.header_items()))
            response = conn.getresponse()
        except (HTTPException, OSError) as exc:
            conn.close()
            raise URLError(exc) from exc
        response.url = req.full_url
        response.msg = response.reason
        return response


class ScanDownloader(Downloader):
    def __init__(self):
        super().__init__()
        self.pool = ScanConnections()
        self.opener = build_opener(ScanRedirect(), self.pool)

    def close(self):
        self.pool.close()


def restore_scan(root, path, client):
    from scripts.cleanup_scan_images import cached_original, read_scan, download
    from kokusho_etl.storage import save_immutable
    from urllib.error import HTTPError

    scan = read_scan(root, path)
    destination = root / path
    if cached_original(destination, scan):
        return
    for attempt in range(2):
        try:
            raw = download(client, scan)
            break
        except (ConnectionError, TimeoutError, URLError, HTTPException) as exc:
            if isinstance(exc, HTTPError) or attempt:
                raise
            client.close()
    if read_scan(root, path) != scan:
        raise ValueError(f'Scan receipt changed: {path}')
    save_immutable(destination, raw)
    if not cached_original(destination, scan):
        raise ValueError(f'Scan disappeared after restore: {path}')


def select_originals(root, cache, inventory, excluded, limit, dot, *, own_batch=None):
    """Prefer unused local pages. Earlier assignments only affect priority."""
    from collections import Counter
    import json
    from scripts.review_history import last_selections
    from time import time
    from scripts.dain_direct_review import active_ids
    from scripts.index_dainihon_anchors import SOURCES

    now = time()
    active = set(active_ids(cache.parent, dot, now, own_batch=own_batch))
    prior = last_selections(cache.parent, dot)
    last_review = Counter()
    candidates = Counter()
    preferred = Counter()
    local = set()
    with inventory.open() as stream:
        for row in map(json.loads, stream):
            if 'definition' not in row['pending_fields']:
                continue
            identifier = int(row['id'])
            if identifier in active:
                continue
            frames = sorted({(c['source_id'],c['page']) for c in row['heading_citations']
                             if c.get('source_id') in SOURCES and type(c.get('page')) is int and c.get('bbox')})
            if not frames:
                continue
            source, page = frames[0]
            path = cache/source/f'{page}.jpg'
            rel = path.relative_to(root)
            if str(rel) in excluded or path.is_symlink() or not path.with_suffix('.iiif.json').is_file():
                continue
            candidates[rel] += 1
            if identifier not in prior:
                preferred[rel] += 1
            last_review[rel] = max(last_review[rel], prior.get(identifier,0))
            if path.is_file():
                local.add(rel)

    def order(path):
        # Once new work is exhausted, don't keep recycling the same 60 pages.
        age = 0 if preferred[path] else last_review[path]
        return (not preferred[path], age, path not in local, -preferred[path], -candidates[path], str(path))
    return {path:candidates[path] for path in sorted(candidates,key=order)[:limit]}
