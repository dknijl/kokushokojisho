"""Immutable artifact storage and content identities."""
import hashlib
import json
import os
import tempfile
from pathlib import Path


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical(value) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()


def save_immutable(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if path.exists():
        if path.read_bytes() != data:
            raise ValueError(f'Artifact conflict: {path}; retain the old version and use a new identity')
        return
    fd, temp = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as out:
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
        try:
            os.link(temp, path)  # Exclusive atomic publication, including concurrent writers.
        except FileExistsError:
            if path.read_bytes() != data:
                raise ValueError(f'Concurrent artifact conflict: {path}')
    finally:
        os.unlink(temp)


def load_json(path: Path):
    return json.loads(path.read_bytes())
