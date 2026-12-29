"""Content-addressed contact sheet images for offline facsimile review."""
from collections import defaultdict
import json
from pathlib import Path
from stat import S_ISREG
import subprocess
import tempfile
import sys

from kokusho_etl.storage import canonical, digest

SOURCE = Path(__file__).with_name('scan_native') / 'tiles.mm'
OPENCV = SOURCE.with_name('opencv_tiles.py')
SIZE = (256, 352)


def crop(item):
    left, top, right, bottom = item['focus']
    w, h = (410, 560) if 'marker' in item else (max(340, right - left + 170), max(960, bottom - top + 100))
    scale = max(w / SIZE[0], h / SIZE[1])
    w, h = [round(length * scale) for length in SIZE]
    return [(left + right - w) // 2, top - round(0.075 * h), w, h]


def compile_renderer(root, revision):
    exe = root / ('scan-tiles-' + revision)
    if not exe.exists():
        prefix = Path(subprocess.check_output(['brew', '--prefix', 'jpeg-turbo'], text=True).strip())
        with tempfile.TemporaryDirectory(dir=root) as work:
            binary = Path(work) / 'tiles'
            subprocess.run(['xcrun', 'clang++', '-std=c++17', '-O3', '-Wall', '-fobjc-arc',
                            '-framework', 'Foundation', '-framework', 'Metal', '-I', prefix / 'include',
                            SOURCE, prefix / 'lib/libturbojpeg.a', '-o', binary], check=True)
            binary.replace(exe)
    return exe


def render(items, images, root, mode):
    revision = digest((OPENCV if mode == 'opencv' else SOURCE).read_bytes())
    directory = root / 'previews'
    directory.mkdir(parents=True, exist_ok=True)
    grouped = defaultdict(dict)
    for item in items:
        source = f"{item['pid']}/{item['page']}"
        image = images[source]
        rect = crop(item)
        name = digest(canonical([revision, image['sha'], rect])) + '.jpg'
        target = directory / name
        item['tile'] = ['previews/' + name, *rect]
        if mode != 'compare':
            try:
                cached = target.stat()
            except FileNotFoundError:
                pass
            else:
                if S_ISREG(cached.st_mode) and cached.st_size:
                    continue
        grouped[source][name] = dict(rect=rect, output=str(target.absolute()))
    jobs = []
    for source, tiles in grouped.items():
        image = images[source]
        values = list(tiles.values())
        for i in range(0, len(values), 240):
            jobs.append(dict(source=image['path'], w=image['w'], h=image['h'], sha=image['sha'],
                             tiles=values[i:i + 240]))
    if jobs:
        if mode == 'opencv':
            ocr = Path('.runtime/ndl-env/bin/python')
            command = [ocr if ocr.is_file() else sys.executable, OPENCV]
        else:
            command = [compile_renderer(root, revision), mode]
        subprocess.run(command, input=json.dumps(jobs).encode(), check=True)
    return sum(len(job['tiles']) for job in jobs)
