"""Read exact source regions with OpenCV and the pinned PARSeq Metal recognizer."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import sys

import cv2
import numpy as np

from scripts.ndlocr import cascade, lite_files
from scripts.ndlocr_metal import MetalReader


def prepare(job):
    raw = Path(job['path']).read_bytes()
    if hashlib.sha256(raw).hexdigest() != job['sha']:
        raise ValueError('Scan changed during OCR')
    image = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_GRAYSCALE | cv2.IMREAD_IGNORE_ORIENTATION)
    if image is None or image.shape != (job['h'], job['w']):
        raise ValueError('Unexpected scan dimensions')
    result = []
    for key, (l, t, r, b) in job['regions']:
        if not 0 <= l < r <= job['w'] or not 0 <= t < b <= job['h']:
            raise ValueError('Region outside scan')
        crop = image[t:b, l:r]
        _, ink = cv2.threshold(crop, 0, 255, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)
        ratio = cv2.countNonZero(ink) / ink.size
        contrast = int(crop.max()) - int(crop.min())
        if min(crop.shape) < 10 or contrast < 45 or not 0.012 < ratio < 0.68:
            result.append((key, 'quality', None))
            continue
        # Keep one original view, and vary both the margins and the threshold.
        vertical = (b-t) > .8*(r-l)
        inset = round(.07 * min(crop.shape))
        binary = cv2.bitwise_not(ink)
        binary = binary[:, inset:-inset] if vertical else binary[inset:-inset]
        views = [crop, binary]
        if vertical:
            views = [cv2.rotate(v, cv2.ROTATE_90_COUNTERCLOCKWISE) for v in views]
        result.append((key, 'read', [v.copy() for v in views]))
    return result


def recognize(reader, crops):
    def predict(length, indices):
        # Keep the full original strip for the 50- and 100-character retries.
        width = reader.models[length].width
        batch = np.empty((24 * len(indices), width), np.uint8)
        boxes = []
        for j, i in enumerate(indices):
            cv2.resize(crops[i], (width, 24), dst=batch[24*j:24*j+24], interpolation=cv2.INTER_LINEAR)
            boxes.append((0, 24*j, width, 24))
        return reader.read(batch, boxes, length)
    return cascade(len(crops), predict)


def main():
    cv2.setNumThreads(1)
    jobs = json.load(sys.stdin)
    args, paths, hashes = lite_files()
    reader = MetalReader(paths, hashes, args.rec_classes, 'printed', False)
    print(json.dumps(dict(weights=hashes, opencv=cv2.__version__)), flush=True)
    with ThreadPoolExecutor(max_workers=2) as pool:
        for start in range(0, len(jobs), 8):
            batch = [row for page in pool.map(prepare, jobs[start:start+8]) for row in page]
            crops = [view for _, _, views in batch if views for view in views]
            readings = iter(recognize(reader, crops))
            for key, status, views in batch:
                pair = [next(readings), next(readings)] if views else []
                print(json.dumps([key, status, *pair], ensure_ascii=False))
            sys.stdout.flush()


if __name__ == '__main__':
    main()
