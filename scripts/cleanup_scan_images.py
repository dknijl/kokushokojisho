"""Expire completed review intermediates, thumbnails and recoverable NDL scans."""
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
from urllib.error import URLError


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
            if pinned_folder(root, root / relative):
                return dict(files=0, bytes=0)
            for name in os.listdir(directory):
                if not TILE.fullmatch(name) or os.path.lexists(root / relative / (name + '.keep')):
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


def pinned_folder(root, path):
    return any(os.path.lexists(d / '.keep') for d in (path, *path.parents) if root in d.parents)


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
            if not os.path.lexists(root / scan.pin) and not pinned_folder(root, path.parent):
                yield scan


# Only derivatives from known workflow locations. Never infer publication
# from the age of a directory, a successful rehearsal or an applied write.
RENDER = re.compile(r'(?:(?:sheet|wide-sheet|board|group|overlay|fields|references|context|card|slot|native)(?:-\d+)+'
                    r'|1870(?:620|644|670|700|727)-\d+-\d+)\.(?:jpg|png)')
QUEUE = {'public-candidates.jsonl', 'scan-packets.jsonl', 'dain-live-all.jsonl'}
SHARED = re.compile(r'\.runtime/dictionary-editorial-\d+/codex-all-dictionary-review-\d+/scans/\d+/\d+\.jpg')


def record(path):
    try:
        if path.resolve() == path and path.is_file():
            doc = json.loads(path.read_bytes())
            if isinstance(doc, dict):
                return doc
    except (OSError, ValueError, RecursionError):
        pass
    return {}


def covered_by_final_review(folder, cards, cutoff):
    # A later batch can resolve older holds. Require the final anonymous
    # check, the original batch receipt, and an exact match for each heading.
    parent = folder.parent
    marker = parent / 'evidence.json'
    report = record(marker)
    if (report.get('status') != 'production_verified' or marker.stat().st_mtime >= cutoff
            or not published_review(marker)):
        return False
    check = record(Path(report['verified']['file']))
    entries = report['entries']
    verified = set(check['verified_ids'])
    receipt = folder / 'published.json'
    return (any(pin['file'] == str(receipt) and pin['sha256'] == sha256(receipt.read_bytes()).hexdigest()
                for pin in report['receipts'])
            and all(c['id'] in verified and entries[c['id']]['page'] == c['page']
                    and entries[c['id']]['headword'] == c['headword']
                    and entries[c['id']]['senses'] > 0 for c in cards))


def published_review(marker, cutoff=0):
    report = record(marker)
    if report.get('status') == 'published_exact':
        if not marker.parent.parent.name.startswith('jirin-recheck-'):
            return True
        manifest = marker.with_name('manifest.json')
        if not manifest.is_file() or manifest.is_symlink():
            return False
        try:
            cards = json.loads(manifest.read_bytes())
            ids = {row['id'] for row in cards}
            check = report['anonymous']
            if not ids or len(ids) != len(cards) or check['status'] != 'passed' or check['role'] != 'kokusho_anon':
                return False
            if set(check['verified_ids']) == ids and {str(n) for n in report['ids']} == ids:
                return True
            return covered_by_final_review(marker.parent, cards, cutoff)
        except (ValueError, KeyError, TypeError):
            return False
    if report.get('status') != 'production_verified':
        return False
    # Full-batch evidence pins the anonymous validation by file and hash.
    proof = report.get('verified')
    if not isinstance(proof, dict) or not isinstance(proof.get('file'), str):
        return False
    path = Path(proof['file'])
    if path.parent != marker.parent or path.is_symlink() or not path.is_file():
        return False
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != proof.get('sha256'):
        return False
    try:
        check = json.loads(raw)
    except ValueError:
        return False
    return (isinstance(check, dict) and type(report.get('exact_details')) is int
            and type(report.get('searches')) is int and check.get('status') == 'passed' and check.get('role') == 'kokusho_anon'
            and check.get('exact_details') == report.get('exact_details')
            and check.get('searches') == report.get('searches'))


def completed_reviews(root, cutoff):
    for base in root.glob('.runtime/dictionary-editorial-*/codex-all-dictionary-review-*'):
        if base.resolve() != base:
            continue
        folders = list(base.iterdir())
        for parent in list(folders):
            if parent.name.startswith('jirin-recheck-') and not parent.is_symlink():
                if not (parent / '.keep').exists():
                    folders.extend(parent.glob('batch-*'))
        for folder in folders:
            if (folder.is_symlink() or not folder.is_dir() or folder.name in ('latest', 'scans')
                    or folder.name.startswith('jirin-recheck-')):
                continue
            for name in ('final-evidence.json', 'evidence.json', 'published.json'):
                marker = folder / name
                if not marker.exists():
                    continue
                if (marker.stat().st_mtime < cutoff
                        and published_review(marker, cutoff)
                        and not (folder / '.keep').exists()
                        and all(p.name != '.keep' and (p.lstat().st_mtime < cutoff
                                or (not p.is_symlink() and p.is_dir())) for p in folder.rglob('*'))):
                    yield folder
                break


def intermediate_paths(root, completed, cutoff):
    for folder in completed:
        for path in folder.rglob('*'):
            if RENDER.fullmatch(path.name) or path.name in QUEUE:
                yield path
            elif (folder.parent.name.startswith('jirin-recheck-') and path.parent == folder
                  and re.fullmatch(r'(?:wide|extended|check)-\d+\.png', path.name)):
                yield path
    for result in (root / '.runtime/genkai-fast').rglob('full.json'):
        folder = result.parent
        if (result.stat().st_mtime < cutoff and record(result).get('stage') == 'preflight'
                and (folder / 'benchmark.jsonl').is_file()):
            yield from folder.glob('sheets/*/sheet-*.jpg')

    base = root / '.runtime/dictionary-editorial-20261220'
    versions = set()
    for marker in base.glob('codex-registration-applied-v*.json'):
        match = re.fullmatch(r'codex-registration-applied-v(\d+)\.json', marker.name)
        if match and marker.stat().st_mtime < cutoff and record(marker).get('status') == 'applied':
            versions.add(int(match[1]))
    latest = max(versions, default=0)
    for page in (root / REVIEW).glob('v*.html'):
        match = re.fullmatch(r'v(\d+)(?:-[a-z0-9-]+)?\.html', page.name)
        if match and int(match[1]) in versions and int(match[1]) < latest:
            if (base / f'codex-registration-plan-v{match[1]}.jsonl').is_file():
                yield page
    for folder in base.glob('codex-all-dictionary-review-*/after-*'):
        version = record(folder / 'summary.json').get('release')
        if (type(version) is int and version in versions and version < latest
                and not any(p.lstat().st_mtime >= cutoff for p in folder.iterdir())):
            for name in QUEUE:
                yield folder / name
    for folder in (root / REVIEW).glob('run-*'):
        version = record(folder / 'batch.json').get('version')
        if type(version) is not int or version + 1 not in versions:
            continue
        if record(folder / 'result.json').get('status') != 'applied':
            continue
        for name, kind, number in [('prior.jsonl', 'plan', version), ('receipt.json', 'replayed', version),
                                   ('plan.jsonl', 'plan', version + 1)]:
            copy = folder / name
            saved = base / f'codex-registration-{kind}-v{number}{copy.suffix}'
            if (copy.is_file() and saved.is_file() and copy.resolve() == copy and saved.resolve() == saved
                    and copy.stat().st_mtime < cutoff and copy.read_bytes() == saved.read_bytes()):
                yield copy


def clean_intermediates(root, cutoff, apply, completed):
    files = size = 0
    for path in intermediate_paths(root, completed, cutoff):
        try:
            if path.resolve() != path or pinned_folder(root, path.parent):
                continue
            with open_directory(root, path.parent.relative_to(root)) as directory:
                info = os.stat(path.name, dir_fd=directory, follow_symlinks=False)
                # Evidence searches themselves update atime on text files.
                if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_mtime >= cutoff
                        or os.path.lexists(str(path) + '.keep')):
                    continue
                if path.suffix in ('.jpg', '.png') and not expired(info, cutoff):
                    continue
                if apply:
                    os.unlink(path.name, dir_fd=directory)
                files += 1
                size += info.st_size
        except FileNotFoundError:
            continue
    return dict(files=files, bytes=size)


def unreferenced(root, scans, completed=()):
    if completed:
        # Historic references in finished runs need not pin the shared download
        # cache. Keep full evidence checks for all other original images.
        # Scan the large archive once, then check just the excluded folders
        # for non-cache images that did not match the first pass.
        remaining = search_references(root, scans, completed)
        shared = [s for s in remaining if SHARED.fullmatch(s.path.as_posix())]
        others = [s for s in remaining if not SHARED.fullmatch(s.path.as_posix())]
        return shared + search_references(root, others, (), only=completed)
    return search_references(root, scans, ())


def search_references(root, scans, excluded, *, only=()):
    if not scans:
        return scans
    rg = shutil.which('rg', path=os.pathsep.join([*os.get_exec_path(), '/opt/homebrew/bin', '/usr/local/bin']))
    if not rg:
        raise RuntimeError('ripgrep is required to check editorial evidence')
    paths = ['config', 'docs', 'scripts', 'etl', 'data/editorial', 'data/reviews', 'data/processed', '.runtime']
    paths = ([str(p.relative_to(root)) for p in only] if only
             else [path for path in paths if (root / path).is_dir()])
    if not paths:
        raise RuntimeError('Editorial evidence directories are missing')
    patterns = {scan: {scan.sha, scan.path.as_posix(), scan.receipt.as_posix()} for scan in scans}
    needles = set().union(*patterns.values())
    formats = '*.{json,jsonl,json.gz,jsonl.gz,md,html,txt,tsv,py,sql,yml,yaml}'
    # Include local editorial records ignored by Git. Acquisition receipts only
    # prove the download and must not be counted as editorial references.
    skip = []
    for directory in excluded:
        relative = directory.relative_to(root).as_posix()
        if re.fullmatch(r'[a-zA-Z0-9_./-]+', relative):
            skip.extend(['-g', f'!{relative}/**'])
    found = subprocess.run([rg, '--no-config', '--hidden', '--no-ignore', '--search-zip',
                            '--text', '--fixed-strings', '--only-matching', '--no-filename', '--no-line-number',
                            '--color=never', '-g', formats, *skip, '-g', '!*.iiif.json',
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


def matches_original(data, scan):
    return (data.startswith(b'\xff\xd8\xff') and data.endswith(b'\xff\xd9')
            and sha256(data).hexdigest() == scan.sha)


def download(client, scan):
    data, _ = client.get(scan.url)
    if not matches_original(data, scan):
        raise ValueError('NDL did not return the original JPEG')
    return data


def remove_scan(root, scan, cutoff):
    try:
        if (read_scan(root, scan.path, scan.size) != scan or os.path.lexists(root / scan.pin)
                or pinned_folder(root, root / scan.path.parent)):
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


def clean_originals(root, cutoff, apply, completed=()):
    candidates = list(original_candidates(root, cutoff))
    scans = unreferenced(root, candidates, completed)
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
        scans = unreferenced(root, verified, list(completed_reviews(root, cutoff)) if completed else ())
        result['referenced'] += len(verified) - len(scans)
        scans = [scan for scan in scans if remove_scan(root, scan, cutoff)]
    result.update(files=len(scans), bytes=sum(scan.size for scan in scans))
    return result


def review_originals(reviews):
    originals = {}
    for review in set(reviews):
        root = review.parent.resolve()
        for image in json.loads(review.read_bytes()).get('images', []):
            path = (root / image['file']).resolve()
            if path.is_relative_to(root):
                originals.setdefault(image['sha256'], set()).add(path)
    return originals


def cached_original(destination, scan):
    if destination.is_symlink():
        raise ValueError(f'Scan is a symlink: {scan.path}')
    try:
        data = destination.read_bytes()
    except FileNotFoundError:
        return False
    if not matches_original(data, scan):
        raise ValueError(f'Cached scan differs from its receipt: {scan.path}')
    return True


def restore_originals(paths, reviews=(), blob_stores=()):
    from kokusho_etl.storage import save_immutable

    alternatives = review_originals(reviews)
    downloads = []
    for path in dict.fromkeys(path.absolute().relative_to(ROOT) for path in paths):
        scan = read_scan(ROOT, path)
        destination = ROOT / scan.path
        if not cached_original(destination, scan):
            archived = (folder / scan.sha[:2] / scan.sha for folder in blob_stores)
            for alternate in dict.fromkeys((*sorted(alternatives.get(scan.sha, ())), *archived)):
                try:
                    cached = alternate.read_bytes()
                except FileNotFoundError:
                    continue
                if matches_original(cached, scan):
                    save_immutable(destination, cached)
                    break
            else:
                downloads.append(scan)
                continue
        print(scan.path, flush=True)

    # Make every verified local copy available before a request can stall or fail.
    if not downloads:
        return
    client = None
    for scan in downloads:
        destination = ROOT / scan.path
        if read_scan(ROOT, scan.path) != scan:
            raise ValueError(f'Scan receipt changed: {scan.path}')
        if cached_original(destination, scan):
            print(scan.path, flush=True)
            continue
        if client is None:
            client = scan_client()
        try:
            original = download(client, scan)
        except (URLError, ConnectionError, TimeoutError) as error:
            reason = error.reason if isinstance(error, URLError) else error
            if not isinstance(reason, (ConnectionError, TimeoutError)):
                raise
            original = download(client, scan)
        save_immutable(destination, original)
        print(scan.path, flush=True)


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
    action.add_argument('--apply', action='store_true', help='Delete expired images and review intermediates')
    action.add_argument('--install', action='store_true', help='Schedule daily cleanup on this Mac')
    action.add_argument('--restore', type=Path, nargs='+', metavar='JPEG', help='Download scans using retained receipts')
    parser.add_argument('--reuse-review', type=Path, action='append', default=[], metavar='JSON',
                        help='Check originals from an approved review before downloading')
    parser.add_argument('--reuse-blobs', type=Path, action='append', default=[], metavar='FOLDER',
                        help='Check SHA-256-addressed original images before downloading')
    parser.add_argument('--days', type=int, default=7, help='Days to retain images (default: 7)')
    args = parser.parse_args()
    if args.days < 1:
        parser.error('--days must be at least 1')
    if args.install:
        install(args.days)
        return
    if (args.reuse_review or args.reuse_blobs) and not args.restore:
        parser.error('--reuse-review and --reuse-blobs require --restore')
    if args.restore:
        restore_originals(args.restore, args.reuse_review, args.reuse_blobs)
        return

    cutoff = time.time() - args.days * 86400
    caches = {str(path): clean_cache(ROOT, path, cutoff, args.apply) for path in CACHES}
    completed = list(completed_reviews(ROOT, cutoff))
    intermediates = clean_intermediates(ROOT, cutoff, args.apply, completed)
    originals = clean_originals(ROOT, cutoff, args.apply, completed)
    print(json.dumps(dict(time=datetime.now().astimezone().isoformat(timespec='seconds'),
                          mode='apply' if args.apply else 'dry-run', days=args.days,
                          caches=caches, intermediates=intermediates, originals=originals)))


if __name__ == '__main__':
    main()
