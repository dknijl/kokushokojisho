import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import time
from unittest import TestCase
from unittest.mock import Mock, patch

from scripts import cleanup_scan_images as cleanup
from scripts import scan_transaction as tx


class MaintenanceTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.base = self.root / '.runtime/dictionary-editorial-20261220'
        self.work = self.base / 'codex-all-dictionary-review-20261227'
        self.cutoff = time.time() - 86400

    def write(self, path, data=''):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(data if isinstance(data, str) else json.dumps(data))
        os.utime(path, (self.cutoff-100, self.cutoff-100))
        return path

    def clean(self, apply=True):
        completed = list(cleanup.completed_reviews(self.root, self.cutoff))
        return cleanup.clean_intermediates(self.root, self.cutoff, apply, completed)

    def test_completed_only_and_preserve_evidence(self):
        for name, status in [('done','published_exact'), ('busy','published_exact'), ('staged','applied')]:
            d = self.work / name
            self.write(d/'evidence.json', {'status':status})
            self.write(d/'sheet-1.jpg')
            self.write(d/'plan.jsonl')
        (self.work/'busy/notes').touch()
        done = self.work/'done'
        self.write(done/'sheet-2.jpg.keep')
        self.write(done/'sheet-2.jpg')
        target = self.write(self.root/'important')
        (done/'sheet-3.jpg').symlink_to(target)
        self.assertEqual(self.clean(False)['files'], 0)  # newly added symlink
        (done/'sheet-3.jpg').unlink()
        self.assertEqual(self.clean(False)['files'], 1)
        self.assertTrue((done/'sheet-1.jpg').exists())
        self.assertEqual(self.clean()['files'], 1)
        self.assertFalse((done/'sheet-1.jpg').exists())
        self.assertTrue((done/'plan.jsonl').exists())
        self.assertTrue((done/'sheet-2.jpg').exists())
        self.assertTrue(target.exists())
        self.assertEqual(self.clean()['files'], 0)

    def test_archived_versions_and_identical_copies_only(self):
        review = self.root / cleanup.REVIEW
        for v in (1,2):
            self.write(self.base/f'codex-registration-applied-v{v}.json', {'status':'applied'})
            self.write(self.base/f'codex-registration-plan-v{v}.jsonl', str(v))
            self.write(review/f'v{v}.html')
        run = review/'run-example'
        self.write(run/'batch.json', {'version':1})
        self.write(run/'result.json', {'status':'applied'})
        self.write(run/'prior.jsonl','1')
        self.write(run/'plan.jsonl','different')
        self.write(self.work/'after-1/summary.json', {'release':1})
        self.write(self.work/'after-1/scan-packets.jsonl')
        self.assertEqual(self.clean()['files'], 3)
        self.assertTrue((review/'v2.html').exists())
        self.assertTrue((run/'plan.jsonl').exists())
        self.assertFalse((run/'prior.jsonl').exists())

    def test_shared_download_still_protected_by_another_run(self):
        done = self.work/'done'
        scan = cleanup.Scan((self.work/'scans/123/1.jpg').relative_to(self.root), 'url', 'a'*64, 5)
        self.write(done/'evidence.json', {'status':'published_exact','image':scan.sha})
        self.assertEqual(cleanup.unreferenced(self.root,[scan],[done]), [scan])
        self.write(self.work/'active/manifest.json', {'file':str(scan.path)})
        self.assertEqual(cleanup.unreferenced(self.root,[scan],[done]), [])


class DeltaChecks(TestCase):
    def test_reuse_verified_detail_only_for_registered_id(self):
        conn = Mock()
        conn.execute.return_value.fetchone.return_value = {'entry':None}
        def replay(db, entries, capture):
            capture(db, {'1':{'id':'1'}})
        def check(call, raw, release, workers):
            self.assertEqual(call('get_entry',entry_id='1'), {'id':'1'})
            self.assertIsNone(call('get_entry',entry_id='2'))
            return dict(failures=[],found_entries=1)
        with patch.object(tx.stage,'verify_replayed_search',replay), patch.object(tx,'check',check):
            tx.verify_delta(conn,b'delta',[{'id':'1'}])
        conn.execute.assert_called_once_with('SELECT api.get_entry(%s) AS entry', ('2',))


class ReviewInputTests(TestCase):
    def test_parallel_jirin_verification_rejects_changed_crop_or_decision(self):
        from scripts import jirin_bulk_register as jirin
        from kokusho_etl.storage import digest
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            decisions = {str(i): dict(action='register', headword=str(i), reading='あ',
                                      definition='義', next='次') for i in range(5)}
            decision = folder/'priority-decisions.json'
            decision.write_text(json.dumps(decisions))
            checksum = digest(decision.read_bytes())
            (folder/'shared.jpg').write_bytes(b'scan')
            entries = []
            for key in decisions:
                crop = folder/f'{key}.png'
                crop.write_bytes(key.encode())
                entries.append(dict(key=key, image='shared.jpg', image_sha256=digest(b'scan'),
                                    crop=crop.name, crop_sha256=digest(key.encode()), arm='priority',
                                    receipt=checksum, note='確認', reading='あ', part_of_speech='名',
                                    headword=key, heading=dict(image_region=[0,0,1,1]),
                                    definition=[dict(raw_text='義',image_region=[0,1,1,1])],
                                    next_heading=dict(raw_text='次'), crop_bounds=[0,0,2,2]))
            path = folder/'approved.json'
            path.write_text(json.dumps(dict(source=jirin.SOURCE_ID, entries=entries)))
            self.assertEqual(jirin.receipt(path)[1], entries)
            crop.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'crop changed'):
                jirin.receipt(path)
            crop.write_bytes(b'4')
            decision.write_text('{}')
            with self.assertRaisesRegex(ValueError, 'original-image decision'):
                jirin.receipt(path)

    def test_genkai_reads_image_once_and_rejects_changed_scan(self):
        from scripts import genkai_review_sheets as sheets
        from kokusho_etl.storage import digest
        from PIL import Image
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            image = folder/'1.jpg'
            Image.new('RGB',(600,600),'white').save(image)
            body = image.read_bytes()
            image.with_suffix('.iiif.json').write_text(json.dumps(
                dict(sha256=digest(body),canvas='canvas',ocr_sha256='ocr')))
            page = dict(page=1,raw_text='文',input_sha256='ocr',iiif_canvas_id='canvas',
                        line_regions=[[0,1,30,30,50,50]])
            cite = dict(page=1,canvas_id='canvas',start=0,end=1,quote='文',xyxy=[30,30,50,50])
            rank = folder/'rank'
            rank.write_text(json.dumps(dict(page=1,items=[dict(citations=[cite])])))
            out = folder/'out'
            with (patch.object(sheets, 'source_pages',return_value=[page]),
                  patch.object(sheets, 'load_profile',return_value={}),
                  patch.object(sheets, 'SCAN_DIR', folder),
                  patch.object(sheets, 'read_scan', wraps=sheets.read_scan) as read):
                sheets.make_batch(rank, out, True, 1, resume=True)
                read.assert_called_once_with(1)
                self.assertTrue(sheets.make_batch(rank, out, True, 1, resume=True)[0]['reused'])
                image.write_bytes(body + b'changed')
                with self.assertRaisesRegex(ValueError, 'Original image'):
                    sheets.make_batch(rank, out, True, 1, resume=True)


class SharedReviewTests(TestCase):
    def test_loads_each_volume_only_once(self):
        from scripts.review_sources import decision_fragments
        packet = [dict(source_id=s, page=p, slot=i) for i,(s,p) in
                  enumerate([('a',5),('b',3),('a',2),('a',5),('c',1)])]
        calls = []
        def pages(profile, numbers):
            calls.append((profile['source_id'], numbers))
            return [dict(page=n, raw_text='語', line_regions=[[0,1,2,3,4,5]]) for n in numbers]
        with patch('scripts.review_sources.source_pages', pages):
            fragments = decision_fragments(packet, {0,1,2,3})
        self.assertEqual(calls, [('a',[2,5]),('b',[3])])
        self.assertEqual(fragments['a',5,0]['text'], '語')

    def test_loads_the_union_of_selected_lines_on_a_page(self):
        from scripts.review_sources import decision_fragments
        packet = [dict(source_id='a', page=1, slot=i) for i in range(1, 4)]
        page = dict(page=1, raw_text='甲乙丙丁',
                    line_regions=[[i,i+1,2,3,4,5] for i in range(4)])
        with patch('scripts.review_sources.source_pages', return_value=[page]):
            fragments = decision_fragments(packet, {1,3}, line_indices={1:{3,1}, 3:{3}})
        self.assertEqual(set(fragments), {('a',1,1), ('a',1,3)})
        self.assertEqual(fragments['a',1,3], dict(i=3,start=3,end=4,text='丁',bbox=[2,3,4,5]))

    def test_seen_is_not_published_and_crops_are_verified(self):
        from scripts import jirin_recheck as jr
        from PIL import Image
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            image = root/'scans/863016/1.jpg'
            image.parent.mkdir(parents=True)
            Image.new('RGB',(1400,1300),'white').save(image)
            image.with_suffix('.iiif.json').write_text(json.dumps(dict(
                canvas='c', ocr_sha256='ocr', sha256=jr.digest(image.read_bytes()))))
            text = '語 意味。ご[語](名)'
            page = dict(page=1, raw_text=text, input_sha256='ocr', source_url='url', iiif_canvas_id='c',
                        line_regions=[[0,1,700,100,720,150],[2,5,700,150,720,280],
                                      [5,len(text),700,290,720,360]])
            heading = dict(source_id='863016', page=1, span_start=0, span_end=1,
                           quote='語', bbox=[700,100,20,50],canvas_id='c',source_url='url')
            row = dict(id='1',key='key',headword='語',reading='ご',fields=[],heading=heading,page=1)
            rows = [row,dict(row,id='2',fields=[dict(name='definition')])]
            out = root/'jirin-recheck-unit'
            with patch.object(jr,'review_pages',return_value=[(('863016',1),page)]):
                status = jr.prepare(rows, root, out, {'1','2','3'}, 24)
                self.assertEqual(status['queued'],1)
                folder = out/'batch-01'
                cards = json.loads((folder/'manifest.json').read_bytes())
                self.assertEqual(cards[0]['body'],'意味。')
                self.assertEqual(jr.proposals_for(folder,{1:[[(0,)]]},{})[0][0][1]
                                 ['fields']['definition'][0]['text'],'意味。')
                report = folder/'published.json'
                report.write_text(json.dumps(dict(status='published_exact', ids=[1],
                    anonymous=dict(status='passed', role='kokusho_anon',verified_ids=[]))))
                self.assertFalse(cleanup.published_review(report))
                report.write_text(json.dumps(dict(status='published_exact', ids=[1],
                    anonymous=dict(status='passed', role='kokusho_anon',verified_ids=['1']))))
                self.assertTrue(cleanup.published_review(report))
                cards[0]['crop_sha']='wrong'
                with self.assertRaisesRegex(ValueError,'Crop changed'):
                    jr.verify_crops(folder,cards)
                image.write_bytes(b'changed')
                with self.assertRaisesRegex(ValueError,'Scan differs'):
                    jr.verify_crops(folder,cards)


class LaterReviewTests(TestCase):
    def test_followup_must_cover_every_held_id_and_match_receipts(self):
        from hashlib import sha256
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve() / 'jirin-recheck-example'
            batch = root / 'batch-01'
            batch.mkdir(parents=True)
            marker = batch / 'published.json'
            check = dict(status='passed', role='kokusho_anon', verified_ids=['1'])
            marker.write_text(json.dumps(dict(status='published_exact', ids=[1], anonymous=check)))
            cards = [dict(id='1', headword='春', page=1), dict(id='2', headword='夏', page=2)]
            (batch/'manifest.json').write_text(json.dumps(cards))
            proof = root/'verified.json'
            proof.write_text(json.dumps(dict(check, verified_ids=['1','2'], exact_details=2, searches=5)))
            def pin(path):
                return dict(file=str(path), sha256=sha256(path.read_bytes()).hexdigest())
            report = dict(status='production_verified', exact_details=2, searches=5, verified=pin(proof),
                          receipts=[pin(marker)], entries={c['id']:dict(c,senses=1) for c in cards})
            evidence = root/'evidence.json'
            evidence.write_text(json.dumps(report))
            self.assertFalse(cleanup.published_review(marker, time.time()-86400))
            self.assertTrue(cleanup.published_review(marker, time.time()+1))
            report['entries']['2']['page'] = 3
            evidence.write_text(json.dumps(report))
            self.assertFalse(cleanup.published_review(marker, time.time()+1))
            report['entries']['2']['page'] = 2
            evidence.write_text(json.dumps(report))
            proof.write_text('{}')
            self.assertFalse(cleanup.published_review(marker, time.time()+1))
