"""Image-only Genkai decoder. Its inputs are line geometry and fresh PARSeq activations."""

from pathlib import Path
import json

import mlx.core as mx
import mlx.nn as nn
import numpy as np

from kokusho_etl.storage import digest

if __package__:
    from .ndlocr_fusion import letters
else:
    from ndlocr_fusion import letters


SPEC = Path('config/extraction/genkai-metal-v3.json')
WEIGHTS = SPEC.with_suffix('.safetensors')
PUNCTUATION = '%-―'


def character_classes(charset):
    return np.array(
        [
            [
                bool(letters(c)) or c in PUNCTUATION,
                'ぁ' <= c <= 'ゖ',
                'ァ' <= c <= 'ヿ',
                c.isascii(),
                c in '・.-、/',
            ]
            for c in charset
        ],
        np.float32,
    )


def neighbors(layout, ids, classes):
    """Build token features and clamp neighboring positions to the same crop."""
    lengths = layout[:, 1]
    ends = np.cumsum(lengths)
    line = np.repeat(np.arange(len(layout)), lengths)
    indices = np.arange(len(ids))
    pos = indices - (ends - lengths)[line]
    size, n, w, h = layout[line].T
    types = classes[ids]
    means = np.add.reduceat(types, ends - lengths, axis=0) / lengths[:, None]
    geometry = np.stack(
        [
            pos / 12,
            (n - pos) / 12,
            pos / (n + 1),
            pos == 0,
            pos + 1 == n,
            n / 12,
            (w - 40) / 10,
            (h - 250) / 300,
            (h / n - 35) / 15,
            n * 32 / h,
            size == 30,
            size == 50,
            size == 100,
            w < 34,
            h < 100,
            h / w / 6,
        ],
        axis=1,
    )
    features = np.concatenate([geometry, types, means[line]], axis=1).clip(-4, 4)
    left = indices - (pos > 0)
    right = indices + (pos + 1 < n)
    return features.astype(np.float16), left.astype(np.int32), right.astype(np.int32)


def model_inputs(arrays, indices):
    hidden, features, left, right = arrays
    return mx.concatenate(
        [
            hidden[indices].astype(mx.float32) * 0.25,
            hidden[left[indices]].astype(mx.float32) * 0.125,
            hidden[right[indices]].astype(mx.float32) * 0.125,
            features[indices].astype(mx.float32) * 4,
        ],
        axis=1,
    )


class TokenDecoder(nn.Module):
    def __init__(self):
        super().__init__()
        self.hidden = nn.Linear(192 * 3 + 26, 256)
        self.out = nn.Linear(256, 256)

    def __call__(self, x):
        return self.out(nn.gelu(self.hidden(x)))


def clean(text):
    for mark in '、。':
        text = text.replace(' ' + mark, mark).replace(mark + ' ', mark)
    return text


class GenkaiDecoder:
    def __init__(self, chars, bias_sha256):
        raw = SPEC.read_bytes()
        spec = json.loads(raw)
        if spec['bias_sha256'] != bias_sha256 or spec['weights_sha256'] != digest(WEIGHTS.read_bytes()):
            raise ValueError('Genkai decoder and base calibration do not match')
        self.identity = digest(raw)
        self.model = TokenDecoder()
        self.model.load_weights(str(WEIGHTS))
        self.model.eval()
        self.chars = '\0' + chars
        self.classes = character_classes(self.chars)
        self.actions = np.array(spec['actions'], np.int32)
        self.keep_offset = spec['keep_offset']

    def read(self, boxes, decoded):
        """Emit both the dictionary transcription and every pre-adaptation reading."""
        layout = []
        vectors = []
        codes = []
        for (_, _, w, h), (tokens, (size, hidden)) in zip(boxes, decoded, strict=True):
            if tokens:
                layout.append((size, len(tokens), w, h))
                vectors.append(hidden)
                codes.extend(tokens)
        if not codes:
            return [('', '')] * len(boxes)
        ids = np.asarray(codes)
        features = neighbors(np.asarray(layout), ids, self.classes)
        arrays = tuple(mx.array(v) for v in (np.concatenate(vectors), *features))
        logits = self.model(model_inputs(arrays, mx.arange(len(ids))))
        action = np.asarray(mx.argmax(logits.at[:, 0].add(self.keep_offset), axis=1))
        # Action 0 copies the original. Action 1 emits a blank. Other actions
        # select one of 254 learned character IDs. Preserve non-target punctuation.
        out = np.where((action == 0) | (self.classes[ids, 0] == 0), ids, self.actions[action])
        result = []
        start = 0
        for tokens, _ in decoded:
            end = start + len(tokens)
            text = ''.join(self.chars[k] for k in out[start:end] if k)
            raw = ''.join(self.chars[k] for k in tokens)
            result.append((clean(text), clean(raw)))
            start = end
        return result
