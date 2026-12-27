"""Predict annotation vs. independent heading from the original red mark and surrounding ink."""
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import sys
import tempfile

import cv2
import numpy as np


def features(scan, marker):
    x, y, w, h = marker
    left, top = x + w//2 - 160, y + h - 60
    crop = scan[top+240:top+720, left+240:left+560]
    b, g, r = cv2.split(crop)
    red = ((cv2.subtract(r, g) > 32) & (cv2.subtract(r, b) > 32)).astype('uint8')
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    ink = cv2.adaptiveThreshold(gray, 1, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 61, 21)
    ink[red == 1] = 0
    values = [w, h, int(red[25:66, 118:202].sum())]
    for plane in (ink, red):
        values.extend(cv2.resize(plane.astype('float32'), (10, 15), interpolation=cv2.INTER_AREA).ravel())
    for a, b in [(50, 120), (60, 190), (60, 270), (60, 380), (0, 480)]:
        for width in (30, 55, 90):
            cells = ink[a:b, 160-width:160+width]
            cols, rows = cells.sum(0), cells.sum(1)
            values.extend([cells.mean(), (cols > 2).sum(), (rows > 2).sum(), cols.max(), rows.max()])
    return np.asarray(values, dtype='float32')


def vectors(jobs, directory):
    directory.mkdir(parents=True, exist_ok=True)
    for job in jobs:
        target = directory / (job['sha'] + '.json')
        stored = json.loads(target.read_bytes()) if target.exists() else {}
        scan = None
        for key, marker, label in job['markers']:
            name = ','.join(map(str, marker))
            if name not in stored:
                if scan is None:
                    raw = Path(job['path']).read_bytes()
                    if hashlib.sha256(raw).hexdigest() != job['sha']:
                        raise ValueError('Changed Setsuyo frame')
                    img = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION)
                    scan = cv2.copyMakeBorder(img, 240, 480, 240, 240, cv2.BORDER_CONSTANT, value=(255, 255, 255))
                stored[name] = features(scan, marker).tolist()
            yield key, job['page'], label, stored[name]
        if scan is not None:
            with tempfile.NamedTemporaryFile(dir=directory, delete=False) as tmp:
                tmp.write(json.dumps(stored).encode())
            Path(tmp.name).replace(target)


def classify(jobs, directory):
    cv2.setNumThreads(1)
    cv2.setRNGSeed(104)
    keys, pages, labels, rows = zip(*vectors(jobs, directory))
    x = np.array(rows, dtype='float32')
    y, p = np.array(labels, dtype='int32'), np.array(pages)
    scores = np.zeros(len(keys))
    # Entire scans stay together. A mark's neighbours cannot enter its training fold.
    for fold in range(6):
        train = (y >= 0) & (p % 5 != fold)
        test = (y >= 0) & (p % 5 == fold) if fold < 5 else y < 0
        if not test.any():
            continue
        if len(set(y[train])) != 2:
            raise ValueError('Missing marker class')
        model = cv2.ml.RTrees_create()
        model.setMaxDepth(18)
        model.setMinSampleCount(3)
        model.setTermCriteria((cv2.TERM_CRITERIA_MAX_ITER, 240, 0))
        model.train(x[train], cv2.ml.ROW_SAMPLE, y[train])
        votes = model.getVotes(x[test], 0)
        if list(votes[0]) != [0, 1]:
            raise ValueError('Unexpected marker classes')
        scores[test] = votes[1:, 1] / 240
    selected = (y >= 0) & (scores <= .05)
    return dict(labels=int((y >= 0).sum()), selected=int(selected.sum()), errors=int((y[selected] == 1).sum()),
                scores={k: float(scores[i]) for i, k in enumerate(keys) if y[i] < 0})


if __name__ == '__main__':
    print(json.dumps(classify(json.load(sys.stdin), Path(sys.argv[1]))))
