import json
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from PIL import Image

from scripts.render_editorial_packets import index_packets, render, review_packets, write_sheets


class PacketTests(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.source = self.root / 'packets.jsonl'
        self.index = self.root / '索引 #1.sqlite'
        self.keys = [('a', 1), ('a', 2), ('b', 1)]
        packets = []
        for source, page in reversed(self.keys):
            task = dict(category='headword', reason='image_confirmation',
                        source_spans=[[page, 1, 2, [15, 5, 24, 32]]], headword='語\n義')
            tasks = [dict(task, id=str(n)) for n in reversed(range(5))]
            tasks.append(dict(task, id='bad', reason='source_mismatch'))
            packets.append(dict(source_id=source, page=page, canvas_id='canvas', url='url',
                                tasks=tasks if source == 'a' else []))
        self.source.write_text(''.join(json.dumps(r) + '\n' for r in packets))
        index_packets(self.source, self.index)

    def test_limits_order_and_empty_scan(self):
        for limit in (1, 5, 12):
            keys = self.keys + [('missing', 3)]
            actual = list(review_packets(self.index, keys, limit))
            self.assertEqual(actual, list(review_packets(self.source, keys, limit)))
            self.assertEqual(actual[0][-1], [])
            self.assertEqual(actual[1][-1][0]['id'], '0')

    def test_no_partial_or_overwritten_index(self):
        with self.assertRaises(FileExistsError):
            index_packets(self.source, self.index)
        self.source.write_text('bad JSON')
        other = self.root / 'other.sqlite'
        with self.assertRaises(ValueError):
            index_packets(self.source, other)
        self.assertFalse(other.exists())

    def test_serial_and_parallel_sheets(self):
        grouped, images = {}, {}
        for key, url, _, tasks in review_packets(self.index, self.keys, 5):
            if tasks:
                grouped[key] = dict(url=url, tasks=tasks, sha256='test')
                buf = BytesIO()
                Image.new('RGB' if key[1] == 1 else 'L', (70, 100), 'white').save(buf, 'JPEG')
                images[key] = buf.getvalue()
        serial = render(images, grouped, repeated=True, workers=1)
        parallel = render(images, grouped, workers=2)
        self.assertEqual(write_sheets(self.root, serial, 1), write_sheets(self.root, parallel, 2))
