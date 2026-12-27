"""Area-filtered review previews using the project's existing OpenCV environment."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import sys
import tempfile

import cv2
import numpy as np


def thumbnail(image, rect):
    x, y, width, height = rect
    h, w = image.shape[:2]
    x0, y0, x1, y1 = max(0, x), max(0, y), min(w, x+width), min(h, y+height)
    if not (x0 < x1 and y0 < y1):
        raise ValueError('Review rectangle misses the image')
    region = image[y0:y1, x0:x1]
    if (x0, y0, x1, y1) != (x, y, x+width, y+height):
        region = cv2.copyMakeBorder(region, y0-y, y+height-y1, x0-x, x+width-x1,
                                    cv2.BORDER_CONSTANT, value=(237, 245, 246))
    return cv2.resize(region, (256, 352), interpolation=cv2.INTER_AREA)


def render_page(job):
    raw = Path(job['source']).read_bytes()
    if hashlib.sha256(raw).hexdigest() != job['sha']:
        raise ValueError('Scan changed during build')
    image = cv2.imdecode(np.frombuffer(raw, dtype=np.uint8), cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION)
    if image is None or image.shape[:2] != (job['h'], job['w']):
        raise ValueError('Unexpected source dimensions')
    for tile in job['tiles']:
        output = Path(tile['output'])
        view = thumbnail(image, tile['rect'])
        ok, encoded = cv2.imencode('.jpg', view, [cv2.IMWRITE_JPEG_QUALITY, 91,
                                    cv2.IMWRITE_JPEG_SAMPLING_FACTOR, cv2.IMWRITE_JPEG_SAMPLING_FACTOR_444])
        if not ok:
            raise ValueError('Preview encoding failed')
        with tempfile.NamedTemporaryFile(dir=output.parent, delete=False) as tmp:
            tmp.write(encoded)
        Path(tmp.name).replace(output)


if __name__ == '__main__':
    cv2.setNumThreads(1)
    jobs = json.load(sys.stdin)
    print(f'OpenCV {cv2.__version__}, pages={len(jobs)}', file=sys.stderr)
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(render_page, jobs))
