"""Expire regenerable thumbnails and unreferenced NDL scan downloads."""
import argparse
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from datetime import datetime
from functools import lru_cache
from hashlib import sha256
import json
import os
from pathlib import Path
import plistlib
import re
import shutil
import stat
import subprocess
import sys
from tempfile import NamedTemporaryFile
import time
from urllib import request


ROOT = Path(__file__).resolve().parent.parent
REVIEW = Path('.runtime/scan-review')
CACHES = (REVIEW / 'previews', *(REVIEW / 'speed' / mode / 'previews'
                                 for mode in ('cpu', 'metal', 'opencv')))
TILE = re.compile(r'[0-9a-f]{64}\.jpg')
SHA = re.compile(r'[0-9a-f]{64}')
CANVAS = re.compile(r'https://dl\.ndl\.go\.jp/api/iiif/([1-9][0-9]*)/canvas/([1-9][0-9]{0,6})')
LABEL = 'org.kojimaru.scan-image-cleanup'


@contextmanager
def open_directory(root, relative):
    # Open each component without following symlinks and unlink within the
    # opened directory even if a cache directory is renamed during cleanup.
    directory_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    with ExitStack() as opened:
        directory = os.open(root, directory_flags)
        opened.callback(os.close, directory)
        for part in relative.parts:
            directory = os.open(part, directory_flags, dir_fd=directory)
            opened.callback(os.close, directory)
        yield directory


def expired(info, cutoff):
    return stat.S_ISREG(info.st_mode) and max(info.st_atime, info.st_mtime) < cutoff


def clean_cache(root, relative, cutoff, apply):
    files = size = 0
    try:
        with open_directory(root, relative) as directory:
            for name in os.listdir(directory):
                if not TILE.fullmatch(name):
                    continue
                try:
                    info = os.stat(name, dir_fd=directory, follow_symlinks=False)
                    if not expired(info, cutoff):
                        continue
                    if apply:
                        os.unlink(name, dir_fd=directory)
                except FileNotFoundError:
                    continue
                files += 1
                size += info.st_size
    except FileNotFoundError:
        pass
    return dict(files=files, bytes=size)


@dataclass(frozen=True)
class Scan:
    path: Path
    url: str
    sha: str
    size: int

    @property
    def receipt(self):
        return self.path.with_suffix('.iiif.json')

    @property
    def pin(self):
        return self.path.with_suffix('.jpg.keep')


@lru_cache(maxsize=64)
def public_domain_source(root, batch_id):
    data = (root / 'data/raw/batches' / f'{batch_id}.json').read_bytes()
    source = json.loads(data)['source']
    if sha256(data).hexdigest() != batch_id or source['provider'] != 'ndl' or source['rights'] != 'PDM':
        raise ValueError('Expected an intact NDL public-domain batch')
    return source['external_id']


def read_scan(root, path, size=0):
    receipt = root / path.with_suffix('.iiif.json')
    if receipt.resolve() != receipt:
        raise ValueError('Scan receipt is a symlink')
    doc = json.loads(receipt.read_bytes())
    canvas = CANVAS.fullmatch(doc['canvas'])
    if not canvas:
        raise ValueError('Expected an NDL IIIF canvas')
    pid, page = canvas.groups()
    url = f'https://dl.ndl.go.jp/api/iiif/{pid}/R{int(page):07d}/full/full/0/default.jpg'
    if (path.suffix != '.jpg' or path.stem not in (page, f'{pid}_{page}') or doc['url'] != url
            or not all(SHA.fullmatch(doc[k]) for k in ('sha256', 'batch_id', 'ocr_sha256'))
            or public_domain_source(root, doc['batch_id']) != pid):
        raise ValueError('Scan receipt does not match the NDL source')
    return Scan(path, url, doc['sha256'], size)


def original_candidates(root, cutoff):
    folders = [root / 'data/processed', *root.glob('.runtime/dictionary-editorial-*')]
    for folder in folders:
        for receipt in folder.rglob('*.iiif.json'):
            path = receipt.with_suffix('').with_suffix('.jpg')
            try:
                info = path.lstat()
                if not expired(info, cutoff) or info.st_nlink != 1:
                    continue
                scan = read_scan(root, path.relative_to(root), info.st_size)
            except (FileNotFoundError, ValueError, KeyError, TypeError):
                continue
            if not os.path.lexists(root / scan.pin):
                yield scan


def unreferenced(root, scans):
    if not scans:
        return scans
    rg = shutil.which('rg', path=os.pathsep.join([*os.get_exec_path(), '/opt/homebrew/bin', '/usr/local/bin']))
    if not rg:
        raise RuntimeError('ripgrep is required to check editorial evidence')
    paths = ['config', 'docs', 'scripts', 'etl', 'data/editorial', 'data/reviews', 'data/processed', '.runtime']
    paths = [path for path in paths if (root / path).is_dir()]
    if not paths:
        raise RuntimeError('Editorial evidence directories are missing')
    patterns = {scan: {scan.sha, scan.path.as_posix(), scan.receipt.as_posix()} for scan in scans}
    needles = set().union(*patterns.values())
    formats = '*.{json,jsonl,json.gz,jsonl.gz,md,html,txt,tsv,py,sql,yml,yaml}'
    # Include local editorial records ignored by Git. Acquisition receipts only
    # prove the download and must not be counted as editorial references.
    found = subprocess.run([rg, '--no-config', '--hidden', '--no-ignore', '--search-zip',
                            '--text', '--fixed-strings', '--only-matching', '--no-filename', '--no-line-number',
                            '--color=never', '-g', formats, '-g', '!*.iiif.json',
                            '-g', '!{.git,node_modules,lib,site-packages,*.app}/', '-f', '-', '--', *paths],
                           cwd=root, input='\n'.join(sorted(needles)) + '\n',
                           capture_output=True, text=True)
    if found.returncode not in (0, 1) or found.stderr:
        raise RuntimeError(f'Editorial evidence search failed: {found.stderr.strip()}')
    references = set(found.stdout.splitlines())
    return [scan for scan in scans if not patterns[scan] & references]


def scan_client():
    from scripts.fetch_printed_scans import Downloader, ScanRedirect

    client = Downloader()
    client.opener = request.build_opener(ScanRedirect())
    return client


def download(client, scan):
    data, _ = client.get(scan.url)
    if not data.startswith(b'\xff\xd8\xff') or not data.endswith(b'\xff\xd9') or sha256(data).hexdigest() != scan.sha:
        raise ValueError('NDL did not return the original JPEG')
    return data


def remove_scan(root, scan, cutoff):
    try:
        if read_scan(root, scan.path, scan.size) != scan or os.path.lexists(root / scan.pin):
            return False
        with open_directory(root, scan.path.parent) as directory:
            fd = os.open(scan.path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
            with os.fdopen(fd, 'rb') as image:
                before = os.fstat(image.fileno())
                if not expired(before, cutoff) or before.st_size != scan.size or before.st_nlink != 1:
                    return False
                if sha256(image.read(scan.size + 1)).hexdigest() != scan.sha:
                    return False
                after = os.stat(scan.path.name, dir_fd=directory, follow_symlinks=False)
                if (before.st_dev, before.st_ino, before.st_mtime_ns, before.st_ctime_ns) != (
                        after.st_dev, after.st_ino, after.st_mtime_ns, after.st_ctime_ns):
                    return False
                os.unlink(scan.path.name, dir_fd=directory)
    except (FileNotFoundError, ValueError, KeyError, TypeError):
        return False
    return True


def clean_originals(root, cutoff, apply):
    candidates = list(original_candidates(root, cutoff))
    scans = unreferenced(root, candidates)
    result = dict(files=0, bytes=0, referenced=len(candidates) - len(scans), unavailable=0)
    if apply and scans:
        client = scan_client()
        verified = []
        for scan in scans:
            try:
                if len(download(client, scan)) != scan.size:
                    continue
            except (OSError, ValueError):
                result['unavailable'] += 1
            else:
                verified.append(scan)
        scans = unreferenced(root, verified)
        result['referenced'] += len(verified) - len(scans)
        scans = [scan for scan in scans if remove_scan(root, scan, cutoff)]
    result.update(files=len(scans), bytes=sum(scan.size for scan in scans))
    return result


def restore_originals(paths):
    from kokusho_etl.storage import save_immutable

    client = scan_client()
    for path in paths:
        relative = path.absolute().relative_to(ROOT)
        scan = read_scan(ROOT, relative)
        save_immutable(ROOT / scan.path, download(client, scan))
        print(scan.path)


def install(days):
    if sys.platform != 'darwin':
        raise SystemExit('--install requires macOS')

    runtime = ROOT / '.runtime'
    runtime.mkdir(exist_ok=True)
    log = str(runtime / 'scan-image-cleanup.log')
    folder = Path.home() / 'Library/LaunchAgents'
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f'{LABEL}.plist'
    python = ROOT / '.venv/bin/python'
    if not python.is_file():
        raise SystemExit('Set up the repository ETL virtual environment before installing')
    job = dict(Label=LABEL, StartCalendarInterval=dict(Hour=4, Minute=0),
               EnvironmentVariables={'PYTHONPATH': f'{ROOT}{os.pathsep}{ROOT / "etl"}'},
               ProgramArguments=[str(python), str(Path(__file__).resolve()),
                                 '--apply', '--days', str(days)],
               StandardOutPath=log, StandardErrorPath=log)
    with NamedTemporaryFile(dir=folder, delete=False) as temp:
        staged = Path(temp.name)
        try:
            plistlib.dump(job, temp)
            temp.flush()
            staged.replace(path)
        finally:
            staged.unlink(missing_ok=True)

    domain = f'gui/{os.getuid()}'
    service = f'{domain}/{LABEL}'
    launchctl = '/bin/launchctl'
    if subprocess.run([launchctl, 'print', service], capture_output=True).returncode == 0:
        subprocess.run([launchctl, 'bootout', service], check=True)
    subprocess.run([launchctl, 'bootstrap', domain, path], check=True)
    print(f'Installed {path}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument('--apply', action='store_true', help='Delete expired scan cache images')
    action.add_argument('--install', action='store_true', help='Schedule daily cleanup on this Mac')
    action.add_argument('--restore', type=Path, nargs='+', metavar='JPEG', help='Download scans using retained receipts')
    parser.add_argument('--days', type=int, default=7, help='Days to retain images (default: 7)')
    args = parser.parse_args()
    if args.days < 1:
        parser.error('--days must be at least 1')
    if args.install:
        install(args.days)
        return
    if args.restore:
        restore_originals(args.restore)
        return

    cutoff = time.time() - args.days * 86400
    caches = {str(path): clean_cache(ROOT, path, cutoff, args.apply) for path in CACHES}
    originals = clean_originals(ROOT, cutoff, args.apply)
    print(json.dumps(dict(time=datetime.now().astimezone().isoformat(timespec='seconds'),
                          mode='apply' if args.apply else 'dry-run', days=args.days,
                          caches=caches, originals=originals)))


if __name__ == '__main__':
    main()
