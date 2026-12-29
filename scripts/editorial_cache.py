"""Bounded in-memory cache for a single editorial rendering worker."""
import os
import select
from collections import OrderedDict
from contextlib import ExitStack, closing
from threading import Lock
from pathlib import Path

from kokusho_etl.storage import digest


class ByteCache:
    def __init__(self, capacity):
        self.capacity = capacity
        self.size = 0
        self.entries = OrderedDict()
        self.lock = Lock()

    def get(self, key):
        with self.lock:
            if key in self.entries:
                self.entries.move_to_end(key)
                return self.entries[key][0]

    def put(self, key, value, size):
        with self.lock:
            if key in self.entries:
                self.size -= self.entries.pop(key)[1]
            if size > self.capacity:
                return
            while self.size + size > self.capacity:
                self.size -= self.entries.popitem(last=False)[1][1]
            self.entries[key] = (value, size)
            self.size += size


class LocalWatch:
    """Keep descriptors for verified local files and invalidate on any vnode event."""
    def __init__(self, files):
        self.handles = []
        with ExitStack() as stack:
            self.queue = stack.enter_context(closing(select.kqueue()))
            mask = (select.KQ_NOTE_WRITE | select.KQ_NOTE_DELETE | select.KQ_NOTE_EXTEND |
                    select.KQ_NOTE_ATTRIB | select.KQ_NOTE_LINK | select.KQ_NOTE_RENAME |
                    select.KQ_NOTE_REVOKE)
            events = []
            for path, checksum in files:
                stream = stack.enter_context(path.open('rb'))
                fd = stream.fileno()
                self.handles.append((path, stream, checksum, self.signature(os.fstat(fd))))
                events.append(select.kevent(fd, filter=select.KQ_FILTER_VNODE,
                                           flags=select.KQ_EV_ADD | select.KQ_EV_CLEAR, fflags=mask))
            self.queue.control(events, 0, 0)
            self.resources = stack.pop_all()

    @staticmethod
    def signature(stat):
        return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns

    def intact(self):
        return (all(self.signature(path.stat()) == stamp for path, _, _, stamp in self.handles)
                and not self.queue.control(None, 1, 0))

    def verify(self, executor):
        def check(item):
            _, stream, checksum, _ = item
            return digest(stream.read()) == checksum
        return all(list(executor.map(check, self.handles))) and self.intact()


class RenderCache:
    def __init__(self, watch=False):
        self.watch = watch
        self.watcher = None
        self.sheets = ByteCache(64 << 20)
        self.crops = ByteCache(96 << 20)
        self.last = None
        self.selection = None

    def close(self):
        self.close_proof_watch()
        if self.selection:
            self.selection[1].resources.close()
            self.selection = None

    def close_proof_watch(self):
        if self.watcher:
            self.watcher.resources.close()
            self.watcher = None

    def select(self, paths, limit, load):
        if not self.watch:
            return load()
        key = paths, limit
        if self.selection:
            previous, watcher, value = self.selection
            try:
                if key == previous and watcher.intact():
                    return value
            except OSError:
                pass
            watcher.resources.close()
            self.selection = None

        try:
            watcher = LocalWatch([(path, None) for path in paths])
        except OSError:
            return load()
        try:
            value = load()
            if not watcher.intact():
                raise ValueError('Review inputs changed during selection')
            self.selection = key, watcher, value
            return value
        finally:
            if self.selection is None:
                watcher.resources.close()

    def remember(self, report, keys, selected, output):
        self.close_proof_watch()
        files = [(Path(keys[k]['path']), keys[k]['sha256']) for k, *_ in selected]
        files.extend((output / name, sha) for name, sha in report['sheet_sha256'].items())
        files.append((output / 'proof.json', report['proof_sha256']))
        self.last = report, keys, selected, files

    def verify(self, pin, keys, selected, executor):
        if not self.last:
            return None
        report, manifest, previous, files = self.last
        if pin != report['proof_sha256'] or manifest != keys or previous != selected:
            return None

        if self.watch and len(files) <= 128:
            try:
                if self.watcher:
                    if self.watcher.intact():
                        return dict(report, verification='local_watch')
                    self.close_proof_watch()
                self.watcher = LocalWatch(files)
                if self.watcher.verify(executor):
                    return dict(report, verification='sha256')
                self.close_proof_watch()
                return None
            except OSError:
                self.close_proof_watch()

        def unchanged(item):
            path, checksum = item
            try:
                return digest(path.read_bytes()) == checksum
            except FileNotFoundError:
                return False

        if all(executor.map(unchanged, files)):
            return dict(report, verification='sha256')
        return None
