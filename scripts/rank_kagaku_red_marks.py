"""Order Kagakushu red marks for facsimile review using known print sizes."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
from time import perf_counter

import numpy as np

from kokusho_etl.storage import digest, save_immutable


def page_samples(page):
    path = Path(page['image'])
    if digest(path.read_bytes()) != page['image_sha256']:
        raise ValueError(f'Original image changed: {path}')
    raw = subprocess.check_output(['djpeg', '-scale', '1/4', '-rgb', str(path)])
    header, size, depth, pixels = raw.split(b'\n', 3)
    if (header, size, depth) != (b'P6', b'1779 1484', b'255'):
        raise ValueError(f'Unexpected Kagakushu scan size or color encoding: {path}')
    rgb = np.frombuffer(pixels, dtype=np.uint8).reshape(1484, 1779, 3)
    result = []
    for row in page['points']:
        point = row['point']
        mark_id = f'kagakushu:2538644_{page["page"]}:red:{point["x"]}:{point["y"]}'
        status = row['status']
        if status == '既存原画見出し付近' and any(h['id'] == mark_id for h in row['known']):
            label = 1
        elif status == '原画確認済みの小字注':
            label = 0
        elif status == '付近にOCR見出し枠なし':
            label = None
        else:
            continue
        x, y = ((point[axis] + 2) // 4 for axis in ('x', 'y'))
        if not (0 <= x < rgb.shape[1] and 0 <= y < rgb.shape[0]):
            raise ValueError(f'Red mark is outside the scan: {mark_id}')
        crop = np.full((74, 74, 3), 255, dtype=np.uint8)
        left, right = max(x - 37, 0), min(x + 37, rgb.shape[1])
        bottom = min(y + 74, rgb.shape[0])
        crop[:bottom-y, left-(x-37):right-(x-37)] = rgb[y:bottom, left:right]
        ink = (crop[:, :, 1] < 139) & (crop[:, :, 0] < 179)
        features = [point['area']]
        for top, bottom in ((5, 30), (9, 44), (9, 65), (26, 51)):
            for radius in (12, 20, 28, 37):
                features.append(np.mean(ink[top:bottom, 37-radius:37+radius]))
            strip = ink[top:bottom, 9:65]
            features.append(np.mean(np.count_nonzero(strip, axis=1) >= 19))
            features.append(np.mean(np.count_nonzero(strip, axis=0) >= 5))
        record = dict(id=mark_id, page=page['page'], xy=[point['x'], point['y']], area=point['area'],
                      image_sha256=page['image_sha256'], status='unreviewed')
        result.append((record, label, features))
    return result


def score(x, y, new):
    center = np.mean(x, axis=0)
    spread = np.maximum(np.std(x, axis=0), 1e-6)
    features = (x - center) / spread
    baseline = np.mean(y)
    weights = np.linalg.solve(features.T @ features + 3 * np.eye(x.shape[1]), features.T @ (y - baseline))
    return (new - center) / spread @ weights + baseline


def comparison(scores, labels):
    heads, notes = scores[labels == 1], scores[labels == 0]
    if not len(heads) or not len(notes):
        return None
    differences = heads[:, None] - notes[None, :]
    first_quarter = np.argsort(-scores)[:len(scores)//4]
    return dict(pairwise_auc=float(np.mean((differences > 0) + 0.5 * (differences == 0))),
                heads_in_first_quarter=int(np.sum(labels[first_quarter])), first_quarter=len(first_quarter))


def reviewed_locations(packets):
    locations, receipts = set(), []
    for path in packets:
        raw = path.read_bytes()
        cards = json.loads(raw)
        for card in cards:
            x, y = card['point']
            locations.add((card['page'], card['image_sha256'], x, y))
        receipts.append(dict(file=str(path.resolve()), sha256=digest(raw), cards=len(cards)))
    return locations, receipts


def rank(triage, output, reviewed_packets=()):
    start = perf_counter()
    raw = triage.read_bytes()
    pages = [json.loads(line) for line in raw.splitlines() if line.strip()]
    if len({page['page'] for page in pages}) != len(pages):
        raise ValueError('Duplicate Kagakushu source scan')
    with ThreadPoolExecutor(max_workers=6) as pool:
        samples = [row for page in pool.map(page_samples, pages) for row in page]
    if len({r['id'] for r, _, _ in samples}) != len(samples):
        raise ValueError('Duplicate Kagakushu red mark')
    known = [(r, label, values) for r, label, values in samples if label is not None]
    unknown = [(r, values) for r, label, values in samples if label is None]
    reviewed, receipts = reviewed_locations(reviewed_packets)
    prior = len(unknown)
    unknown = [(r, values) for r, values in unknown
               if (r['page'], r['image_sha256'], *r['xy']) not in reviewed]
    x = np.asarray([values for _, _, values in known])
    labels = np.asarray([label for _, label, _ in known])
    folds = np.asarray([r['page'] % 5 for r, _, _ in known])
    predictions = np.zeros(labels.shape)
    for k in np.unique(folds):
        test = folds == k
        if len(set(labels[~test])) != 2:
            raise ValueError('Need both confirmed headings and small print outside each held-out scan fold')
        predictions[test] = score(x[~test], labels[~test], x[test])
    if not known:
        raise ValueError('Need confirmed headings and small print to rank the pending marks')
    marks = []
    if unknown:
        priority = score(x, labels, np.asarray([values for _, values in unknown]))
        ordered = sorted(zip(priority, unknown, strict=True), key=lambda pair: (-pair[0], pair[1][0]['id']))
        marks = [dict(id=r['id'], page=r['page'], xy=r['xy'], score=round(float(value), 6), area=r['area'],
                      image_sha256=r['image_sha256'], status=r['status']) for value, (r, _) in ordered]
    data = ''.join(json.dumps(row, ensure_ascii=False) + '\n' for row in marks).encode()
    small = x[:, 0] <= 100
    evidence = dict(unreviewed=len(marks), labelled_heads=int(np.sum(labels == 1)),
                    labelled_small_print=int(np.sum(labels == 0)), held_out_page_folds=len(np.unique(folds)),
                    area=comparison(x[:, 0], labels), grouped_ink_score=comparison(predictions, labels),
                    small_mark_validation=dict(max_area=100, heads=int(np.sum((labels == 1) & small)),
                                               small_print=int(np.sum((labels == 0) & small)),
                                               area=comparison(x[small, 0], labels[small]),
                                               ink=comparison(predictions[small], labels[small])),
                    results_sha256=digest(data), triage_sha256=digest(raw), seconds=perf_counter()-start)
    if receipts:
        evidence.update(previously_inspected=prior-len(unknown), reviewed_packets=receipts)
    output.mkdir(parents=True, exist_ok=True)
    save_immutable(output/'prioritized.jsonl', data)
    with (output/'summary.json').open('x') as stream:
        stream.write(json.dumps(evidence, indent=2) + '\n')
    return evidence


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('triage', type=Path)
    cli.add_argument('output', type=Path)
    cli.add_argument('--reviewed-packet', type=Path, action='append', default=[],
                     help='Skip already inspected positions when the original image matches')
    args = cli.parse_args()
    print(json.dumps(rank(args.triage, args.output, args.reviewed_packet), indent=2))
