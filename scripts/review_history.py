"""Compact selection history for ranking. Never use it to certify publication."""
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from kokusho_etl.providers import file_version


def _records(root, dot):
    for folder, dirs, files in os.walk(root):
        if 'packet.json' in files:
            yield Path(folder)/'packet.json', 'id'
    for path in dot.glob('dain-anchor-recovery-*/body-review-manifest.json'):
        yield path, 'lexeme_id'


def _load(path):
    try:
        raw = json.loads(path.read_bytes())
        return raw if isinstance(raw,dict) else {}
    except (ValueError,OSError):
        return {}


def last_selections(root, dot):
    """Index top-level card IDs, invalidating replaced, moved or removed files."""
    cache = root / '.review-selection-v1.json'
    prior = _load(cache)
    current = {}
    latest = {}
    for path, field in _records(root, dot):
        name = str(path.absolute())
        old = prior.get(name)
        try:
            version = list(file_version(path.stat()))
            if isinstance(old,list) and len(old)==2 and old[0]==version and isinstance(old[1],list):
                ids = old[1]
            else:
                rows = json.loads(path.read_bytes())
                ids = [int(r[field]) for r in rows if isinstance(r,dict)
                       and field in r and str(r[field]).isascii() and str(r[field]).isdigit()]
                if list(file_version(path.stat())) != version:
                    continue
        except (FileNotFoundError,json.JSONDecodeError):
            # Another review may be finishing its manifest. Retry on the next pass.
            continue
        current[name] = [version, ids]
        for identifier in ids:
            latest[identifier] = max(latest.get(identifier,0),version[3])
    if current != prior:
        tmp = None
        try:
            with NamedTemporaryFile(dir=root,mode='w',delete=False) as out:
                tmp = Path(out.name)
                json.dump(current,out,separators=(',',':'))
            tmp.replace(cache)
        except OSError:
            if tmp is not None:
                tmp.unlink(missing_ok=True)
    return latest
