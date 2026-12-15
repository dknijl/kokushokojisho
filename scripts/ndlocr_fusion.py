"""Choose between aligned Genkai OCR fragments using earlier, disjoint scans."""

from collections import Counter
from pathlib import Path
import unicodedata

from kokusho_etl.storage import load_json

RULES = Path('config/extraction/genkai-lite-confusions.json')
LEGACY_METAL_RULES = RULES.with_name('genkai-metal-confusions.json')
METAL_RULES = RULES.with_name('genkai-metal-v2-confusions.json')
METAL_BIAS = RULES.with_name('genkai-metal-v2-bias.json')


def character_bias(samples):
    """Estimate a bounded correction for systematically over- and under-read characters."""
    import math

    reference, predicted = Counter(), Counter()
    for quote, rows in samples:
        reference.update(quote)
        predicted.update(letters(''.join(row['ndlocr'] for row in rows)))
    result = {}
    for char in sorted(reference.keys() | predicted.keys()):
        if reference[char] != predicted[char]:
            ratio = (reference[char] + 2) / (predicted[char] + 2)
            result[char] = round(max(-6, min(3, 2.5 * math.log(ratio))), 5)
    return result


def letters(text):
    """Ignore transcription markup and punctuation, but count 〓 as a character."""
    return ''.join(c for c in text if c == '〓' or unicodedata.category(c)[0] in 'LN')


def script(text):
    if not text:
        return 'empty'
    if '〓' in text:
        return 'gap'
    if any(c.isascii() for c in text):
        return 'ascii'
    if all('ぁ' <= c <= 'ゖ' for c in text):
        return 'hira'
    if all('ァ' <= c <= 'ヿ' for c in text):
        return 'kata'
    return 'single' if len(text) == 1 else 'other'


def alternatives(original, lite, opcodes):
    """Each candidate replaces one disjoint Lite span with its provider counterpart."""
    for tag, i, j, k, end in opcodes(original, lite):
        if tag == 'equal':
            continue
        a, b = letters(original[i:j]), letters(lite[k:end])
        if a == b or '〓' in a:
            continue
        x, y = script(a), script(b)
        # A frequent exact confusion takes precedence over broader script patterns.
        keys = [f'{x}/{y}/{int(len(original) < 5)}{int(len(lite) < 5)}', f'{x}/{y}']
        if len(a) <= 1 and len(b) <= 1:
            keys = [f'{a}:{b}', f'{x}>{b}', f'{a}<{y}', *keys]
        yield k, end, original[i:j], keys


def context_features(original, reading, start, end, text, keys, box):
    """Describe a disagreement using only OCR strings and the image crop."""
    from rapidfuzz.distance import Levenshtein

    _, _, w, h = box
    left, right = letters(text), letters(reading[start:end])
    kind = script(left) + '/' + script(right)
    a, b = len(letters(original)), len(letters(reading))
    width = 'S' if w <= 32 else 'M' if w < 40 else 'L'
    height = 's' if h < 130 else 'm' if h < 320 else 'l'
    sign = '=' if a == b else '>' if a > b else '<'
    distance = Levenshtein.distance(original, reading)
    bucket = str(min(4, 4 * distance // max(len(original), len(reading))))
    pos = '^' if start == 0 else '$' if end == len(reading) else '-'
    before, after = reading[start - 1 : start], reading[end : end + 1]
    sizes = str(min(4, a)) + str(min(4, b))
    return [
        'base',
        *keys,
        'width:' + width,
        'height:' + height,
        'length:' + sign,
        'bin:' + bucket,
        'pos:' + pos,
        'from:' + left,
        'to:' + right,
        'w:' + kind + width,
        'h:' + kind + height,
        'p:' + kind + pos,
        'l:' + kind + sign,
        'd:' + kind + bucket,
        'context:' + kind + script(before) + '_' + script(after),
        'prefix:' + before + ':' + left + ':' + right,
        'suffix:' + left + ':' + right + ':' + after,
        'short:' + sizes,
        'size:' + kind + sizes,
    ]


def combine(original, lite, rules, opcodes, box=None):
    if original == lite or not letters(lite):
        return original
    result = []
    cursor = 0
    for start, end, text, keys in alternatives(original, lite, opcodes):
        if 'weights' in rules:
            if box is None:
                raise ValueError('Metal v2 requires the verified input crop')
            features = context_features(original, lite, start, end, text, keys, box)
            prefer_original = sum(rules['weights'].get(k, 0) for k in features) > 0
        else:
            prefer_original = next((rules[key] for key in keys if key in rules), False)
        if prefer_original:
            result.extend((lite[cursor:start], text))
            cursor = end
    result.append(lite[cursor:])
    combined = ''.join(result)
    # Separate insertion and replacement decisions can leave only punctuation.
    if not letters(combined) and letters(original):
        return original
    return combined


def training_edits(samples, levenshtein):
    """Measure each single edit against the complete entry, keeping all other text fixed."""
    for reference, rows in samples:
        base = ''.join(r['ndlocr'] for r in rows)
        errors = levenshtein.distance(reference, letters(base))
        pos = 0
        for row in rows:
            lite = row['ndlocr']
            for start, end, text, keys in alternatives(row['original'], lite, levenshtein.opcodes):
                trial = base[: pos + start] + text + base[pos + end :]
                delta = errors - levenshtein.distance(reference, letters(trial))
                yield row, start, end, text, keys, delta
            pos += len(lite)


def fit(samples, levenshtein):
    support, saving = Counter(), Counter()
    for _, _, _, _, keys, delta in training_edits(samples, levenshtein):
        support.update(keys)
        for key in keys:
            saving[key] += delta
    return {k: saving[k] > 0 for k, n in support.items() if n >= 10}


def fit_context(samples, levenshtein):
    """Fit a regularized logistic classifier, weighting each edit by characters saved."""
    import numpy as np

    support = Counter()
    examples = []
    for row, start, end, text, keys, delta in training_edits(samples, levenshtein):
        if not delta:
            continue
        features = context_features(
            row['original'], row['ndlocr'], start, end, text, keys, row['input_xywh']
        )
        support.update(features)
        examples.append((features, delta))
    vocab = sorted(k for k, n in support.items() if n >= 10)
    if not vocab:
        raise ValueError('Too few training observations')
    index = {k: i for i, k in enumerate(vocab)}
    # Sparse binary design matrix. Every example contains the intercept.
    coords = [(i, index[k]) for i, (features, _) in enumerate(examples) for k in features if k in index]
    rows, cols = np.asarray(coords).T
    target = np.array([delta for _, delta in examples], dtype=float)
    weights = np.zeros(len(vocab))
    # Diagonal upper bound on logistic curvature plus L2 regularization.
    scale = 0.25 * np.bincount(cols, weights=np.abs(target[rows])) + 2
    for _ in range(240):
        logits = np.bincount(rows, weights=weights[cols])
        residual = target / (1 + np.exp(np.sign(target) * logits))
        gradient = np.bincount(cols, weights=residual[rows]) - 2 * weights
        weights += 0.08 * gradient / scale
    return {key: round(float(weights[i]), 4) for i, key in enumerate(vocab)}


def load_rules(settings):
    path = RULES
    if settings.get('recognizer') == 'PARSeq-MLX':
        path = METAL_RULES if settings.get('version') == 2 else LEGACY_METAL_RULES
    model = load_json(path)
    if any(settings.get(k) != v for k, v in model['engine'].items()):
        raise ValueError('Genkai fusion rules require the fitted engine and weights')
    if 'weights' in model:
        return {'weights': model['weights']}
    return {
        key: choice
        for choice, keys in [(True, model['provider']), (False, model['lite'])]
        for key in keys
    }
