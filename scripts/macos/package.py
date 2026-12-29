"""Build an offline, user-local macOS app from the verified Lispect reader snapshot."""

import hashlib
import json
from pathlib import Path
import plistlib
import subprocess

BUILD = Path('.runtime/mac-app')
APP = BUILD / 'Lispect OCR.app'
RESOURCES = APP / 'Contents/Resources'
NATIVE = Path('.runtime/ocr-native')


def clone(files, destination):
    destination.mkdir(parents=True, exist_ok=True)
    subprocess.run(['/bin/cp', '-c', *files, destination], check=True)


def ranges(numbers):
    spans = []
    for n in numbers:
        if spans and spans[-1][1] + 1 == n:
            spans[-1][1] = n
        else:
            spans.append([n, n])
    return ', '.join(str(a) if a == b else f'{a}–{b}' for a, b in spans)


def package():
    if APP.exists():
        raise FileExistsError(f'Move the earlier staged app first: {APP}')
    bundle = NATIVE / 'bundle.json'
    data = bundle.read_bytes()
    if hashlib.sha256(data).hexdigest() not in (NATIVE / 'bundle.h').read_text():
        raise ValueError('Rebuild the Lispect layout bundle before packaging')
    books = json.loads(data)
    files = {bundle}
    sources, available = [], []
    for key, title, preview, initial in [('genkai', '言海 · Genkai', False, 401),
                                         ('genkai', '言海 · Genkai preview', True, 556),
                                         ('jirin', '辞林 · Jirin', False, 52)]:
        book = books[key]
        prefix = 'preview-' if preview else ''
        pages = sorted(int(k.removeprefix(prefix)) for k in book['pages']
                       if k.startswith(prefix) and k.removeprefix(prefix).isdigit())
        if initial not in pages:
            raise ValueError(f'Missing default scan {initial}')
        folder = Path(book['folder'])
        if folder.parent != Path('data/processed') or folder.name in ('..', '.'):
            raise ValueError('Unexpected image location')
        if not preview:
            pins = [*book['models'].values(), *book['pages'].values()]
            if 'domain' in book:
                pins.append(book['domain'])
            for pin in pins:
                file = NATIVE / pin['name']
                if file.parent != NATIVE or hashlib.sha256(file.read_bytes()).hexdigest() != pin['sha']:
                    raise ValueError(f'Invalid OCR input: {file}')
                files.add(file)
            images = {}
            for pin in book['pages'].values():
                layout = json.loads((NATIVE / pin['name']).read_bytes())
                image = folder / f"{int(layout['page'])}.jpg"
                if image not in images:
                    images[image] = hashlib.sha256(image.read_bytes()).hexdigest()
                if images[image] != layout['image_sha256']:
                    raise ValueError(f'Changed scan: {image}')
            clone(sorted(images), RESOURCES / folder)
        sources.append(dict(id=key + ('-preview' if preview else ''), title=title,
                            book=key, preview=preview, folder=str(folder), initial=initial, pages=pages))
        available.append(f'{key}{" --preview" if preview else ""}    {ranges(pages)}')

    clone(sorted(files), RESOURCES / NATIVE)
    clone([NATIVE / 'lib' / name for name in ('libmlx.dylib', 'libjaccl.dylib', 'mlx.metallib')],
          RESOURCES / NATIVE / 'lib')
    clone([Path('.runtime/lispect-ocr')], RESOURCES / '.runtime')
    clone([BUILD / 'LispectOCR'], APP / 'Contents/MacOS')
    (RESOURCES / 'sources.json').write_text(json.dumps(sources, ensure_ascii=False))
    (RESOURCES / 'scans.txt').write_text('\n'.join(available) + '\n')
    info = dict(CFBundleName='Lispect OCR', CFBundleDisplayName='Lispect OCR',
                CFBundleExecutable='LispectOCR', CFBundleIdentifier='local.kojimaru.LispectOCR',
                CFBundleShortVersionString='1.0', CFBundleVersion='1', CFBundlePackageType='APPL',
                LSMinimumSystemVersion='14.0', NSHighResolutionCapable=True)
    (APP / 'Contents/Info.plist').write_bytes(plistlib.dumps(info))
    subprocess.run(['codesign', '--force', '--sign', '-', APP], check=True)
    subprocess.run(['codesign', '--verify', '--strict', APP], check=True)
    print(APP)


if __name__ == '__main__':
    package()
