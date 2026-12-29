"""Batched PARSeq inference on Apple GPUs using the pinned NDLOCR-Lite weights."""

import json
from pathlib import Path

import cv2
import mlx.core as mx
from mlx.nn import gelu
import numpy as np
import onnx
import yaml

from kokusho_etl.storage import digest

if __package__:
    from .ocr_inference import encoder_schedule
else:
    from ocr_inference import encoder_schedule


def weights(path):
    """Recover the shared parameters from the first step of each unrolled graph."""
    graph = onnx.load(path, load_external_data=False).graph
    tensors = {v.name: v for v in graph.initializer}
    nodes = {node.name: node for node in graph.node}

    def tensor(name):
        return mx.array(onnx.numpy_helper.to_array(tensors[name])).astype(mx.float16)

    params = {k[6:]: tensor(k) for k in tensors if k.startswith('model.')}
    params['positions'] = tensor(nodes['/Expand'].input[0])
    # ONNX folded these transposed matrices into unnamed constants. Resolve
    # them by their consumers, independent of the numbering of initializers.
    for i in range(12):
        for part in ('attn/qkv', 'attn/proj', 'mlp/fc1', 'mlp/fc2'):
            node = nodes[f'/encoder/blocks/blocks.{i}/{part}/MatMul']
            params[f'encoder.blocks.{i}.{part.replace("/", ".")}.matrix'] = tensor(node.input[1])
    for layer in ('self_attn', 'cross_attn'):
        for projection, suffix in [('q', ''), ('kv', '_1')]:
            key = f'decoder.layers.0.{layer}.{projection}'
            prefix = f'/decoder/layers.0/{layer}/'
            params[key + '.matrix'] = tensor(nodes[prefix + 'MatMul' + suffix].input[1])
            params[key + '.bias'] = tensor(nodes[prefix + 'Add' + suffix].input[0])
    for layer in ('decoder/layers.0/linear1', 'decoder/layers.0/linear2', 'head'):
        params[layer.replace('/', '.') + '.matrix'] = tensor(nodes['/' + layer + '/MatMul'].input[1])
    return params, graph.input[0].type.tensor_type.shape.dim[3].dim_value


def attention(q, k, v, count, mask=None):
    def split(x):
        return x.reshape(x.shape[0], x.shape[1], count, -1).transpose(0, 2, 1, 3)

    x = mx.fast.scaled_dot_product_attention(
        split(q), split(k), split(v), scale=(q.shape[-1] // count) ** -0.5, mask=mask
    )
    return x.transpose(0, 2, 1, 3).reshape(q.shape)


class PARSeq:
    def __init__(self, path, schedule=None):
        self.w, self.width = weights(path)
        self.schedule = schedule
        self.positions = self.w['positions']
        self.embedding = self.w['text_embed.embedding.weight'] * 192**0.5
        length = self.positions.shape[1]
        self.mask = ~mx.eye(length + 1, dtype=mx.bool_)[1:, :-1]
        self.queries = self.linear(
            self.norm(self.positions, 'decoder.layers.0.norm_q'), 'decoder.layers.0.self_attn.q'
        )
        mx.eval(self.w, self.embedding, self.queries, self.mask)

    def norm(self, x, key):
        return mx.fast.layer_norm(
            x,
            self.w[key + '.weight'],
            self.w[key + '.bias'],
            1e-6 if key.startswith('encoder') else 1e-5,
        )

    def linear(self, x, key):
        return mx.addmm(self.w[key + '.bias'], x, self.w[key + '.matrix'])

    def encode(self, images):
        if self.schedule is None:
            return self._encode(images)
        cuts = self.schedule(len(images), self.width)
        if len(cuts) == 1:
            return self._encode(images)
        # Submit each small working set before building the next MLX graph.
        # Preserve the decoder's original batch shape, crop order and retries.
        pieces = []
        for cut in cuts:
            memory = self._encode(images[cut])
            mx.async_eval(memory)
            pieces.append(memory)
        return mx.concatenate(pieces, axis=0)

    def _encode(self, images):
        kernel = self.w['encoder.patch_embed.proj.weight'].transpose(0, 2, 3, 1)
        x = mx.conv2d(images, kernel, stride=(4, 8)).reshape(images.shape[0], -1, 192)
        x = x + self.w['encoder.patch_embed.proj.bias'] + self.w['encoder.pos_embed']
        for i in range(12):
            p = f'encoder.blocks.{i}.'
            qkv = self.linear(self.norm(x, p + 'norm1'), p + 'attn.qkv')
            y = attention(*mx.split(qkv, 3, axis=-1), 3)
            x = x + self.linear(y, p + 'attn.proj')
            y = self.linear(self.norm(x, p + 'norm2'), p + 'mlp.fc1')
            x = x + self.linear(gelu(y), p + 'mlp.fc2')
        return self.norm(x, 'encoder.norm')

    def decode(self, memory, size=None):
        p = 'decoder.layers.0.'
        batch = memory.shape[0]
        pos = mx.broadcast_to(self.positions, (batch, *self.positions.shape[1:]))
        queries = mx.broadcast_to(self.queries, pos.shape)
        if size is None:
            size = pos.shape[1]
        pos, queries = pos[:, :size], queries[:, :size]
        k, v = mx.split(self.linear(memory, p + 'cross_attn.kv'), 2, axis=-1)

        def project(x, key):
            layer = p + key + '.out_proj'
            return mx.addmm(self.w[layer + '.bias'], x, self.w[layer + '.weight'].T)

        def project_token(x):
            return self.linear(self.norm(x, p + 'norm_c'), p + 'self_attn.kv')

        def step(kv, sl, mask=None):
            y = attention(queries[:, sl], *mx.split(kv, 2, axis=-1), 6, mask)
            x = pos[:, sl] + project(y, 'self_attn')
            q = self.linear(self.norm(x, p + 'norm1'), p + 'cross_attn.q')
            x = x + project(attention(q, k, v, 6), 'cross_attn')
            y = self.linear(self.norm(x, p + 'norm2'), p + 'linear1')
            x = x + self.linear(gelu(y), p + 'linear2')
            hidden = self.norm(x, 'decoder.norm')
            if mask is not None:
                return hidden
            return mx.argmax(self.linear(hidden, 'head'), axis=-1)

        bos = mx.broadcast_to(self.embedding[-2], (batch, 1, 192))
        # Layer norm and projection operate independently on each token.
        # Extend the current sequence once per step instead of reprojecting
        # every earlier position. All activations die with this batch.
        kv = project_token(bos)
        tokens = []
        # Only the first N-1 labels enter the refinement context.
        for i in range(pos.shape[1] - 1):
            token = step(kv, slice(i, i + 1))
            tokens.append(token)
            projected = project_token(self.embedding[token] + pos[:, i : i + 1])
            kv = mx.concatenate([kv, projected], axis=1)
        # Mask the query's own label and every position starting at EOS.
        prefix = mx.concatenate(tokens, axis=1)
        valid = mx.concatenate(
            [mx.ones((batch, 1), dtype=mx.bool_), mx.cumsum(prefix == 0, axis=1) == 0], axis=1
        )
        hidden = step(kv, slice(None), self.mask[:size, :size] & valid[:, None, None, :])
        ids = mx.argmax(self.linear(hidden, 'head'), axis=-1)
        return ids, hidden, prefix


def inputs(image, boxes, width):
    if image.ndim != 2:
        raise ValueError('Expected a grayscale scan')
    planes = np.empty((len(boxes), 24, width), dtype=np.uint8)
    for i, (x, y, w, h) in enumerate(boxes):
        crop = image[y : y + h, x : x + w]
        if h > 0.8 * w:
            crop = cv2.rotate(crop, cv2.ROTATE_90_COUNTERCLOCKWISE)
        cv2.resize(crop, (width, 24), dst=planes[i], interpolation=cv2.INTER_LINEAR)
    gray = (mx.array(planes).astype(mx.float16) / 127.5) - 1
    return mx.broadcast_to(gray[..., None], (*gray.shape, 3))


# These exports have different graphs from arbitrary PARSeq checkpoints.
DIGESTS = (
    '063ec5b3201bce79d56c3ad73b5726cf76ec6a82f42e11a89466ae683755296c',
    'd3dd9e7733aeff5c9f50687c7da6e8d01915a0bf07cfbefe1d9ac58241c61471',
    '06462b0dbd5b0b8508545c8c3d485cf20dbf4ffa652fe145e69c9e7457080602',
)


class MetalReader:
    # The training script constructs a reader directly. Only inference opts into scheduling.
    def __init__(self, paths, hashes, charset, dictionary, calibrated, *, lispect=False):
        if not mx.metal.is_available() or mx.default_device() != mx.gpu:
            raise RuntimeError('Metal GPU unavailable. Run from a GPU-enabled session.')
        # MLX otherwise retains freed buffers for every new batch shape.
        # Bound allocator retention and request earlier GPU synchronization.
        mx.set_cache_limit(384 << 20)
        mx.set_memory_limit(1536 << 20)
        if tuple(hashes[Path(path).name] for path in paths) != DIGESTS:
            raise ValueError('Unexpected NDLOCR-Lite export')
        self.chars = yaml.safe_load(charset.read_bytes())['model']['charset_train']
        if len(self.chars) != 7141:
            raise ValueError('Unexpected Lite vocabulary')
        self.settings = dict(
            version=2, inset_ratio=0.10, grayscale=True, decoder='greedy-refine1-fp16-v2'
        )
        if dictionary == 'genkai':
            self.settings.update(narrow_ratio=0.05, narrow_below_px=49, eos_bias=2)
        bias = {}
        if dictionary == 'genkai' and calibrated:
            raw = Path('config/extraction/genkai-metal-v2-bias.json').read_bytes()
            self.settings['bias_sha256'] = digest(raw)
            bias = json.loads(raw)['bias']
        # Index zero is EOS. Native character IDs start at one.
        adjustment = mx.array(
            [self.settings.get('eos_bias', 0)] + [bias.get(c, 0) for c in self.chars], dtype=mx.float16
        )
        self.models = {}
        schedule = encoder_schedule(lispect)
        for size, path in zip((30, 50, 100), paths, strict=True):
            model = PARSeq(path, schedule)
            model.w['head.bias'] = model.w['head.bias'] + adjustment
            self.models[size] = model

    @staticmethod
    def _queued_prediction(model, image, boxes, group, size):
        batch = inputs(image, [boxes[i] for i in group], model.width)
        ids, _, prefix = model.decode(model.encode(batch), size)
        complete = None if size is None else mx.any(prefix == 0, axis=1)
        if complete is None:
            mx.async_eval(ids)
        else:
            mx.async_eval(ids, complete)
        return group, ids, complete

    @classmethod
    def _pipeline(cls, model, image, boxes, indices, limit, size=None):
        """While reading one batch back, keep at most one additional batch queued."""
        pending = None
        for start in range(0, len(indices), limit):
            active = cls._queued_prediction(model, image, boxes, indices[start : start + limit], size)
            if pending is not None:
                group, ids, complete = pending
                yield group, ids.tolist(), complete.tolist() if complete is not None else None
            pending = active
        if pending is not None:
            group, ids, complete = pending
            yield group, ids.tolist(), complete.tolist() if complete is not None else None

    def _rows(self, image, boxes, length, short_prefix):
        model = self.models[length]
        # Bound the attention working set even for unusually dense pages.
        limit = {30: 192, 50: 96, 100: 32}[length]
        if not short_prefix:
            for start in range(0, len(boxes), limit):
                batch = inputs(image, boxes[start : start + limit], model.width)
                ids, _, _ = model.decode(model.encode(batch))
                yield from ids.tolist()
            return
        short = [i for i, (_, _, w, h) in enumerate(boxes) if length == 30 and h < 5 * w]
        rows = [None] * len(boxes)
        for group, ids, complete in self._pipeline(model, image, boxes, short, limit, 10):
            for i, row, ended in zip(group, ids, complete, strict=True):
                # Greedy EOS masks subsequent context; refined EOS proves that
                # the shorter output is complete too. Otherwise rerun in full.
                if ended and 0 in row:
                    rows[i] = row
        remaining = [i for i, row in enumerate(rows) if row is None]
        for group, ids, _ in self._pipeline(model, image, boxes, remaining, limit):
            for i, row in zip(group, ids, strict=True):
                rows[i] = row
        yield from rows

    def read(self, image, boxes, length, *, short_prefix=False):
        for row in self._rows(image, boxes, length, short_prefix):
            end = row.index(0) if 0 in row else len(row)
            text = ''.join(self.chars[i - 1] for i in row[:end])
            for mark in '、。':
                text = text.replace(' ' + mark, mark).replace(mark + ' ', mark)
            yield text

    def project(self, image, boxes, size):
        """Expose the current batch's refined image features for domain decoding."""
        length = max(30, size - 1)
        model = self.models[length]
        limit = {30: 192, 50: 96, 100: 32}[length]
        for start in range(0, len(boxes), limit):
            batch = inputs(image, boxes[start : start + limit], model.width)
            ids, hidden, prefix = model.decode(model.encode(batch), size)
            mx.eval(ids, hidden)
            complete = mx.any(prefix == 0, axis=1).tolist() if size == 10 else [True] * len(ids)
            for ended, tokens, vec in zip(complete, ids.tolist(), np.asarray(hidden), strict=True):
                end = tokens.index(0) if 0 in tokens else len(tokens)
                # Copy only valid positions, releasing the batch immediately.
                yield not ended or end == size, tokens[:end], (length, vec[:end].copy())
