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

    def test_partial_jpeg_matches_full_decode_at_edges(self):
        import random
        from unittest.mock import patch
        from scripts.render_editorial_packets import render_scan

        size = (511, 387)
        image = Image.frombytes('RGB', size, random.Random(0).randbytes(511*387*3))
        for subsampling in (0, 1, 2):
            buf = BytesIO()
            image.save(buf, 'JPEG', subsampling=subsampling)
            for bounds in ([0, 0, 14, 31], [155, 96, 191, 171], [457, 333, 511, 387]):
                spec = dict(tasks=[dict(bounds=bounds)], url='url', sha256='test')
                args = buf.getvalue(), ('a', 1), spec
                expected, pixels = render_scan(*args, partial=False)[0]
                self.assertEqual(render_scan(*args)[0][1].tobytes(), pixels.tobytes())
                self.assertEqual(render_scan(*args)[0][0], expected)
                with patch('scripts.editorial_jpeg._library', return_value=None):
                    self.assertEqual(render_scan(*args)[0][0], expected)

    def test_verified_reuse_and_partial_repair(self):
        from kokusho_etl.storage import digest
        from scripts.render_editorial_packets import load_scans, render_sheets, reusable_sheets

        path = self.root / 'source.jpg'
        Image.new('RGB', (80, 100), 'white').save(path)
        spec = dict(path=str(path), canvas='canvas', sha256=digest(path.read_bytes()))
        keys = dict.fromkeys(self.keys, spec)
        images, grouped = load_scans(self.index, keys, 5, 2)
        cards, hashes, _ = render_sheets(self.root, images, grouped, 2)
        proof = json.dumps(dict(cards=cards, sheet_sha256=hashes)).encode()
        (self.root / 'proof.json').write_bytes(proof)
        pin = digest(proof)
        with self.assertRaises(ValueError):
            reusable_sheets(self.root, 'wrong', grouped, 2)
        self.assertEqual(set(reusable_sheets(self.root, pin, grouped, 2)), {0, 1, 2})
        (self.root / 'review-02.png').write_bytes(b'bad')
        (self.root / 'review-03.png').unlink()
        reused = reusable_sheets(self.root, pin, grouped, 2)
        self.assertEqual(set(reused), {0})
        repaired, sums, _ = render_sheets(self.root, images, grouped, 2, reused)
        self.assertEqual(json.dumps(repaired), json.dumps(cards))
        self.assertEqual(sums, hashes)
        grouped['a', 1]['tasks'][0]['headword'] = '変更'
        self.assertEqual(set(reusable_sheets(self.root, pin, grouped, 2)), {0, 2})
        path.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'Changed source image'):
            load_scans(self.index, keys, 5, 2)

    def test_resident_validation(self):
        self.exercise_worker(False)

    def test_local_watch_validation(self):
        import select
        if not hasattr(select, 'kqueue'):
            self.skipTest('Requires kqueue')
        self.exercise_worker(True)

    def test_uncached_validation(self):
        self.exercise_worker(False, no_cache=True)

    def exercise_worker(self, watch, no_cache=False):
        import os
        import subprocess
        import sys
        from kokusho_etl.storage import digest

        source = self.root / 'image.jpg'
        Image.new('RGB', (128, 128), 'white').save(source)
        raw = source.read_bytes()
        images = [dict(source_id=s, page=p, path=str(source), sha256=digest(raw), canvas='canvas')
                  for s, p in self.keys]
        manifest = self.root / 'manifest.json'
        manifest.write_text(json.dumps(dict(images=images)))
        output = self.root / 'cards'
        command = [sys.executable, '-m', 'scripts.render_editorial_packets',
                   self.index, manifest, '--output', output, '--serve']
        if watch:
            command.append('--watch-local')
        if no_cache:
            command.append('--no-cache')
        with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as worker:
            def send(**request):
                worker.stdin.write(json.dumps(request) + '\n')
                worker.stdin.flush()
                return json.loads(worker.stdout.readline())

            self.assertIn('error', send(per_scan=-1))
            original = send()
            pin = original['proof_sha256']
            self.assertIn('error', send(reuse_proof_sha256='0'*64))
            self.assertEqual(send(reuse_proof_sha256=pin)['verification'], 'sha256')
            mode = 'local_watch' if watch else 'sha256'
            self.assertEqual(send(reuse_proof_sha256=pin)['verification'], mode)
            self.assertEqual(digest((output / 'proof.json').read_bytes()), pin)
            sheet = output / 'review-02.png'
            old = sheet.stat()
            sheet.write_bytes(b'!' * old.st_size)
            os.utime(sheet, ns=(old.st_atime_ns, old.st_mtime_ns))
            repaired = send(reuse_proof_sha256=pin)
            self.assertEqual(repaired['reused_sheets'], 2)
            self.assertEqual(digest(sheet.read_bytes()), original['sheet_sha256'][sheet.name])
            pin = repaired['proof_sha256']
            self.assertEqual(send(reuse_proof_sha256=pin)['verification'], 'sha256')
            replacement = self.root / 'replacement.jpg'
            replacement.write_bytes(b'x' * len(raw))
            replacement.replace(source)
            self.assertIn('Changed source image', send(reuse_proof_sha256=pin)['error'])
            source.write_bytes(raw)
            changed = send(per_scan=2, reuse_proof_sha256=pin)
            self.assertEqual(changed['crops'], 4)
            self.assertEqual(send()['sheet_sha256'], original['sheet_sha256'])
            pin = digest((output / 'proof.json').read_bytes())
            send(reuse_proof_sha256=pin)
            if watch:
                manifest_data = manifest.read_text()
                images[0]['canvas'] = 'changed'
                manifest.write_text(json.dumps(dict(images=images)))
                self.assertIn('Changed source image', send(reuse_proof_sha256=pin)['error'])
                manifest.write_text(manifest_data)
                self.assertEqual(send(reuse_proof_sha256=pin)['crops'], 10)
                packets = [json.loads(line) for line in self.source.read_text().splitlines()]
                packets[-1]['tasks'].pop(0)
                self.source.write_text(''.join(json.dumps(row) + '\n' for row in packets))
                replacement_index = self.root / 'replacement.sqlite'
                index_packets(self.source, replacement_index)
                replacement_index.replace(self.index)
                changed = send(reuse_proof_sha256=pin)
                self.assertEqual(changed['crops'], 9)
                self.assertNotEqual(changed['sheet_sha256'], original['sheet_sha256'])
                pin = changed['proof_sha256']
            (output / 'proof.json').write_text('{}')
            self.assertIn('error', send(reuse_proof_sha256=pin))
            worker.stdin.close()
            self.assertEqual(worker.wait(timeout=5), 0)

    def test_cache_budget_and_eviction(self):
        from scripts.editorial_cache import ByteCache
        cache = ByteCache(10)
        cache.put('a', 'first', 5)
        cache.put('b', 'second', 4)
        self.assertEqual(cache.get('a'), 'first')
        cache.put('c', 'third', 5)
        self.assertIsNone(cache.get('b'))
        cache.put('a', 'large', 11)
        self.assertIsNone(cache.get('a'))
        self.assertEqual(cache.size, 5)

    def test_jsonl_selection_matches_python_for_numeric_keys(self):
        from unittest.mock import patch
        from scripts import editorial_native
        packet = json.loads(self.source.read_text().splitlines()[0])
        keys = [('123', 1), ('123', 2)]
        records = [dict(packet, source_id='123', page=n) for n in (2, 3, 1)]
        records[1]['body'] = '語' * 800000
        self.source.write_text('\n'.join(json.dumps(v, ensure_ascii=False) for v in records))
        if editorial_native.library():
            self.assertEqual(list(editorial_native.selected_rows(self.source, keys, 4)),
                             [records[0], records[2]])
        selected = list(review_packets(self.source, keys, 4))
        with patch('scripts.editorial_native.library', return_value=None):
            self.assertEqual(selected, list(review_packets(self.source, keys, 4)))
        with self.source.open('a') as out:
            out.write('\n{bad}')
        with self.assertRaises(json.JSONDecodeError):
            list(review_packets(self.source, keys, 4))

    def test_native_png_and_sha256_match_references(self):
        import random
        from scripts import editorial_native
        from kokusho_etl.storage import digest
        if not editorial_native.library():
            self.skipTest('Optional macOS library not installed')
        files = []
        for n, size in enumerate(((1, 1), (217, 111), (641, 480))):
            raw = random.Random(n).randbytes(size[0]*size[1]*3)
            sheet = Image.frombytes('RGB', size, raw)
            png = self.root / f'試験-{n}.png'
            sheet.save(png, compress_level=2)
            files.append((png, digest(png.read_bytes())))
            if editorial_native._encoder():
                self.assertEqual(editorial_native.encode_sheet(sheet), png.read_bytes())
        self.assertIs(editorial_native.verify_hashes(files, 2), True)
        png.write_bytes(b'corrupt')
        self.assertIs(editorial_native.verify_hashes(files, 2), False)
        png.unlink()
        self.assertIsNone(editorial_native.verify_hashes(files, 2))
