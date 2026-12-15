"""Train the Genkai image decoder from fresh earlier scans. Never read evaluation spreads."""

import argparse
from collections import Counter
import json
from pathlib import Path

import mlx.core as mx
import mlx.nn as nn
import mlx.optimizers as optim
import numpy as np
from rapidfuzz.distance import Levenshtein

from kokusho_etl.langextract.corpus import load_profile, source_pages
from kokusho_etl.langextract.printed_layout import CONFIG, prepare
from kokusho_etl.storage import digest, load_json
from ndlocr import lite_files, planned_rows, scan_inputs
from ndlocr_domain import PUNCTUATION, TokenDecoder, character_classes, model_inputs, neighbors
from ndlocr_metal import MetalReader
from ndlocr_review import letters, reference_groups, samples

DEVELOPMENT = [123, 134, 159, 185, 202, 219, 222, 231, 242, 264, 277, 299, 315, 322, 340]
TRAIN = [n for n in range(98, 353) if n not in (152, 287) and n not in DEVELOPMENT]
EPOCHS = 9


def align(reference, tokens, charset, lookup):
    """Align complete entries, preserving punctuation except unambiguous glyph errors."""
    positions = [i for i, k in enumerate(tokens) if letters(charset[k])]
    hypothesis = ''.join(charset[tokens[i]] for i in positions)
    labels = tokens.copy()
    for op, i, j, k, end in Levenshtein.opcodes(hypothesis, reference):
        if op == 'delete':
            for position in positions[i:j]:
                labels[position] = 0
        elif op == 'replace':
            for position, c in zip(positions[i:j], reference[k:end], strict=True):
                labels[position] = lookup.get(c, tokens[position])
        elif op == 'insert' and end - k == 1 and reference[k] in lookup:
            lo = positions[i - 1] + 1 if i else 0
            hi = positions[i] if i < len(positions) else len(tokens)
            candidates = [z for z in range(lo, hi) if charset[tokens[z]] in PUNCTUATION]
            if len(candidates) == 1:
                labels[candidates[0]] = lookup[reference[k]]
    return labels


def training_lines(reader, image, rows):
    # Use full-length decoding when generating labels. Each crop keeps its
    # original index even if a long reading advances to the next model.
    pending = list(range(len(rows)))
    for length, limit in ((30, 25), (50, 45), (100, 102)):
        boxes = [rows[i]['input_xywh'] for i in pending]
        retry = []
        for i, (_, tokens, (_, hidden)) in zip(
            pending, reader.project(image, boxes, length + 1), strict=True
        ):
            if len(tokens) >= limit:
                retry.append(i)
            else:
                rows[i].update(tokens=tokens, hidden=hidden, length=length)
        pending = retry


def examples(reader, charset):
    profile = load_profile('genkai')
    folder = Path('data/processed') / load_json(CONFIG)['992954']['folder']
    _, pages = prepare(profile, source_pages(profile, TRAIN))
    if [p['page'] for p in pages] != TRAIN:
        raise ValueError('Incomplete Genkai training split')
    lookup = {c: i for i, c in enumerate(charset) if i}
    features = []
    labels = []
    layout = []
    pages.sort(key=lambda p: str(p['page']))
    for page, image in scan_inputs(pages, folder, True):
        rows = list(
            planned_rows(
                page,
                lite=True,
                inset_ratio=reader.settings['inset_ratio'],
                narrow_ratio=reader.settings['narrow_ratio'],
            )
        )
        training_lines(reader, image, rows)
        groups = reference_groups(
            dict(page=page['page'], source_id='992954', **page['printed_layout']), 'genkai'
        )
        if not groups:
            raise ValueError(f'Missing reference on training scan {page["page"]}')
        for text, selected in samples(rows, groups, Counter()):
            tokens = [t for row in selected for t in row['tokens']]
            targets = align(text, tokens, charset, lookup)
            labels.extend(zip(tokens, targets, strict=True))
            for row in selected:
                if row['tokens']:
                    features.append(row['hidden'])
                    layout.append([row['length'], len(row['tokens']), *row['input_xywh'][2:]])
    ids, targets = np.asarray(labels, dtype=np.int32).T
    classes = character_classes(charset)
    arrays = (np.concatenate(features), *neighbors(np.asarray(layout), ids, classes))
    return tuple(mx.array(v) for v in arrays), ids, targets, classes


def train(reader):
    arrays, ids, targets, classes = examples(reader, '\0' + reader.chars)
    counts = Counter(targets[(ids != targets) & (targets > 0)].tolist())
    actions = [0, 0] + [k for k, _ in counts.most_common(254)]
    if len(actions) != 256:
        raise ValueError('Insufficient coverage of character substitutions')
    lookup = np.zeros(len(classes), np.int32)
    lookup[actions] = np.arange(256)
    lookup[0] = 1
    labels = mx.array(np.where(ids == targets, 0, lookup[targets]))
    weights = mx.array(np.where(classes[ids, 0], 1.0, 0.15).astype(np.float32))
    mx.random.seed(45)
    random = np.random.default_rng(45)
    model = TokenDecoder()
    optimizer = optim.AdamW(learning_rate=0.0015, weight_decay=0.01)

    def loss(network, x, y, w):
        return (nn.losses.cross_entropy(network(x), y) * w).mean()

    gradient = nn.value_and_grad(model, loss)
    for epoch in range(EPOCHS):
        if epoch == 7:
            optimizer.learning_rate = 0.0004
        order = random.permutation(len(ids)).astype(np.int32)
        for step in range(0, len(ids), 4096):
            indices = mx.array(order[step : step + 4096])
            value, grads = gradient(
                model, model_inputs(arrays, indices), labels[indices], weights[indices]
            )
            optimizer.update(model, grads)
            mx.eval(model.parameters(), optimizer.state, value)
        print(f'Epoch {epoch + 1}/{EPOCHS}, {len(ids)} training tokens', flush=True)
    return model, actions


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path, help='New output directory for both decoder files')
    args = parser.parse_args()
    args.directory.mkdir(parents=True, exist_ok=False)
    charset, paths, hashes = lite_files()
    reader = MetalReader(paths, hashes, charset.rec_classes, 'genkai', True)
    model, actions = train(reader)
    weights = args.directory / 'genkai-metal-v3.safetensors'
    model.save_weights(str(weights))
    spec = dict(
        training_pages=TRAIN,
        development_pages=DEVELOPMENT,
        epochs=EPOCHS,
        keep_offset=-0.5,
        weights_sha256=digest(weights.read_bytes()),
        bias_sha256=reader.settings['bias_sha256'],
        actions=actions,
    )
    weights.with_suffix('.json').write_text(json.dumps(spec, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
