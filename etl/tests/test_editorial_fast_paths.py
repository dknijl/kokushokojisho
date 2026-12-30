import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

from scripts.dain_direct_review import active_ids, candidate
from scripts.jirin_candidate_filter import candidates, locked_collection


class EditorialFastPaths(unittest.TestCase):
    def test_previous_selection_is_not_a_permanent_claim(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            dot = root / 'dot'
            scope = root / 'batch' / 'dain' / 'active-scope.json'
            manifest = dot / 'dain-anchor-recovery-1' / 'body-review-manifest.json'
            for path, key in [(scope, 'id'), (manifest, 'lexeme_id')]:
                path.parent.mkdir(parents=True)
                path.write_text(json.dumps([{key:'123'}]))
                os.utime(path, (1000, 1000))
            self.assertEqual(list(active_ids(root, dot, 1100)), [123, 123])
            self.assertEqual(list(active_ids(root, dot, 5000)), [])
            (root/'1870620').mkdir()
            for suffix in ['jpg','iiif.json']:
                (root/'1870620'/f'3.{suffix}').touch()
            cite = dict(source_id='1870620', page=3, bbox=[200,300,50,60])
            machine = dict(citations=[cite],fields=[dict(name='headword',values=[dict(citations=[cite])])])
            status, row = candidate(dict(lexeme_id=123, detail=dict(machine_extraction=machine)), root)
            self.assertEqual(status, 'candidate')
            self.assertEqual(row['anchor'], [200,300,250,360])

    def test_anchor_filter_only_requests_bodies_for_unique_anchors(self):
        conn = Mock()
        connection = conn.execute
        ref = dict(page=3,start=7,end=8,quote='文')
        results = Mock()
        results.fetchall.return_value = [{'extraction_id':'unique'}]
        connection.side_effect = [[dict(extraction_id='unique',first_ref=ref),
                                   dict(extraction_id='empty',first_ref=None),
                                   dict(extraction_id='ambiguous',first_ref=dict(ref,page=4))], results]
        rows, state, total = candidates(conn, {(3,7,8,'文'):[1],(4,7,8,'文'):[1,2]})
        self.assertEqual(total, 3)
        self.assertEqual(state, {'empty':1, 'no_unique_headword_anchor':1})
        self.assertEqual(rows, [{'extraction_id':'unique'}])
        self.assertEqual(connection.call_args.args[1][1], ['unique'])

    def test_drift_during_classification_rechecks_after_lock(self):
        for changed in [False, True]:
            with self.subTest(changed=changed):
                events = []
                conn = Mock()
                stamps = iter(['a', 'b' if changed else 'a'])

                def query(sql):
                    if 'pg_current_snapshot' in sql:
                        result = Mock()
                        result.fetchone.return_value = dict(stamp=next(stamps))
                        return result
                    if 'pg_advisory_xact_lock' in sql:
                        events.append('lock')

                def collect(_):
                    events.append('collect')
                    return len(events)

                conn.execute.side_effect = query
                self.assertEqual(locked_collection(conn, collect), 3 if changed else 1)
                self.assertEqual(events, ['collect','lock'] + (['collect'] if changed else []))

    def test_staged_spans_precede_publication_lock(self):
        from scripts import supplement_facsimile_fields as supplements
        from unittest.mock import patch

        events = []
        conn = Mock()
        conn.info.host = '127.0.0.1'
        conn.info.dbname = 'kokusho'

        def query(sql, *args):
            if 'pg_advisory_xact_lock' in sql:
                events.append('lock')
            if 'FOR UPDATE' in sql:
                events.append('row lock')
                return []

        conn.execute.side_effect = query
        with patch.object(supplements, 'stage_review_spans', side_effect=lambda *_: events.append('stage')):
            with self.assertRaisesRegex(ValueError, 'Missing existing'):
                supplements.publish(conn, [{'key':'one'}], [{'detail':{'id':'1'}}], 'proof', Path('.'))
        self.assertEqual(events, ['stage','lock','row lock'])

    def test_compare_versions_restores_memory_and_rejects_mismatch(self):
        from scripts.publication_version_check import check_versions

        conn = Mock()
        conn.execute.return_value.fetchone.side_effect = [{'memory':'4MB'}, {'count':1}]
        with self.assertRaisesRegex(ValueError, 'Unrelated'):
            check_versions(conn, 'versions', [3], [4])
        self.assertEqual(conn.execute.call_args.args[1], ('4MB',))
        self.assertEqual(conn.execute.call_args_list[2].args[1], ([3],[4]))

    def test_setsuyo_verification_uses_scoped_plan(self):
        from scripts.verify_published_search import verification_query
        detail = dict(id='1',headword='黃',reading='キ',senses=[],forms=[])
        for sources, enabled in [(['3439535'],True), (['2538644'],True), (['3438233','3438235'],True),
                                 (['3439535','1870620'],False)]:
            sql, probes = verification_query([(pid,detail) for pid in sources])
            self.assertEqual('SET LOCAL plan_cache_mode = force_generic_plan' in sql, enabled)
            self.assertEqual(len(probes), 2*len(sources))

    def test_dainihon_verification_uses_generic_plan_for_short_lookup_only(self):
        from scripts.verify_published_search import verification_query

        entry = dict(id='1', headword='遠島', reading='とほじま', forms=[],
                     senses=[dict(id='1', definition_original='島')])
        variants = [
            (entry, False),
            (dict(entry, headword='勺'), True),
            (dict(entry, reading='し'), True),
            (dict(entry, forms=[dict(type='variant', text='島')]), True),
        ]
        for detail, expected in variants:
            with self.subTest(detail=detail):
                sql, _ = verification_query([('1870620', detail)])
                self.assertEqual('SET LOCAL plan_cache_mode = force_generic_plan' in sql, expected)

    def test_no_repeated_search_page_or_lost_lookahead(self):
        from scripts.register_facsimile_review import search_hit
        conn = Mock()
        offsets = []
        def query(_, params):
            _, size, offset, _ = params
            offsets.append(offset)
            result = Mock()
            result.fetchall.return_value = [dict(id=str(n)) for n in range(offset, offset+size+1)]
            return result
        conn.execute.side_effect = query
        self.assertTrue(search_hit(conn, 'query', '語', '1', '114'))
        self.assertEqual(offsets, [13,114])
        offsets.clear()
        self.assertFalse(search_hit(conn, 'query', '語', '1', 'not found'))
        self.assertEqual(offsets[-1], 5000)

    def test_parallel_image_verification_fails_closed(self):
        from scripts.register_facsimile_review import checked_review
        from kokusho_etl.storage import digest
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            images = []
            for n in range(5):
                p = root / f'{n}.jpg'
                p.write_bytes(str(n).encode())
                images.append(dict(source_id='1870620',page=n,file=p.name,sha256=digest(p.read_bytes())))
            p.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'Image differs'):
                checked_review(root/'r.json', b'', dict(images=images,entries=[]))

    def test_index_changes_are_atomic_and_batched(self):
        from scripts.genkai_registration_batch import promote_index
        conn = Mock()
        batch = [('A','1',2,None,None),('B','2',3,'旧','新')]
        conn.execute.return_value.rowcount = 2
        promote_index(conn,batch)
        self.assertEqual(conn.execute.call_count,1)
        conn.execute.return_value.rowcount = 0
        with self.assertRaisesRegex(ValueError,'changed'):
            promote_index(conn,batch)
        with self.assertRaisesRegex(ValueError,'Invalid'):
            promote_index(conn,batch*2)

    def test_genkai_form_comparison_requires_exact_history(self):
        from scripts.genkai_registration_batch import verify_forms
        conn = Mock()
        conn.execute.side_effect = [
            [dict(previous_id=1,previous_forms=[dict(surface='甲'),dict(surface='乙')])],
            [dict(lexeme_id=2,form_type='headword',surface='甲')]]
        item = dict(detail=dict(id='2',headword='甲'),redirect=dict(
            previous_id='1',retained_surfaces=['甲'],archive_ocr_surfaces=[]))
        with self.assertRaisesRegex(ValueError,'retained forms'):
            verify_forms(conn,[item])

    def test_shared_verification_tracks_each_receipt_and_every_term(self):
        import json
        from unittest.mock import patch
        from scripts.verify_published_search import verify
        entries = [dict(id=str(i), headword='語', reading=None, forms=[], senses=[]) for i in [1,2]]
        with TemporaryDirectory() as tmp:
            paths = [Path(tmp)/f'{n}.json' for n in [1,2]]
            for n, path in enumerate(paths, 1):
                path.write_text(json.dumps(dict(status='passed', anonymous=True, entries=n,
                    details=[dict(source_id='3438233', entry=e) for e in entries[:n]])))
            result = dict(role='kokusho_anon',details=[dict(id=e['id'],entry=e) for e in entries],
                          searches=[dict(serial=i,found=True,last_offset=13*(i-1)) for i in [1,2]])
            with patch('scripts.verify_published_search.subprocess.run') as run:
                run.return_value.stdout = json.dumps(result).encode()
                checks = verify(paths, per_receipt=True)
                run.assert_called_once()
                for n, path in enumerate(paths, 1):
                    check = checks[str(path)]
                    self.assertEqual(check['exact_details'], n)
                    self.assertEqual(check['searches'], n)
                    self.assertEqual(check['paged_searches'], n-1)
                    self.assertEqual(list(check['receipt_sha256']), [str(path)])
                result['searches'][1]['found'] = False
                run.return_value.stdout = json.dumps(result).encode()
                with self.assertRaisesRegex(ValueError, 'search differs'):
                    verify(paths, per_receipt=True)

    def test_root_scope_defers_other_teams_without_hiding_own_batch(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            work = root/'batch'
            work.mkdir()
            scope = work/'active-scope.json'
            scope.write_text('[{"id":"73"}]')
            stamp = scope.stat().st_mtime
            self.assertEqual(list(active_ids(root,root,stamp)),[73])
            self.assertEqual(list(active_ids(root,root,stamp,own_batch=work)),[])

    def test_receipt_resolution_prefers_verified_content_over_name(self):
        from scripts.review_sources import resolve_receipts
        from kokusho_etl.storage import digest
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root/'saved').mkdir()
            first = root/'review.json'
            second = root/'saved/review.json'
            first.write_bytes(b'one')
            second.write_bytes(b'two')
            known = {}
            refs = [dict(receipt=p.name,receipt_sha256=digest(p.read_bytes())) for p in [first,second]]
            resolve_receipts(root,refs,known)
            self.assertEqual(known,{digest(b'one'):str(first),digest(b'two'):str(second)})
            with self.assertRaises(ValueError):
                resolve_receipts(root,[dict(receipt='review.json',receipt_sha256=digest(b'unknown'))],known)

    def test_cached_unassigned_scan_first_and_history_is_not_a_veto(self):
        from scripts.restore_review_scans import select_originals
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            cache = root/'review/scans'
            dot = root/'dot'
            source = cache/'1870620'
            source.mkdir(parents=True)
            rows = []
            for n in range(1, 6):
                rows.append(dict(id=str(n), pending_fields={'definition':'review'},
                                 heading_citations=[dict(source_id='1870620',page=n,bbox=[1,2,3,4])]))
                (source/f'{n}.iiif.json').touch()
                if n!=2:
                    (source/f'{n}.jpg').touch()
            inventory = root/'inventory.jsonl'
            inventory.write_text(''.join(json.dumps(r)+'\n' for r in rows))
            (cache.parent/'packet.json').write_text('[{"id":"1"}]')
            batch = cache.parent/'batch'
            batch.mkdir()
            (batch/'active-scope.json').write_text('[{"id":"3"}]')
            excluded = {str((source/'4.jpg').relative_to(root))}
            selected = select_originals(root,cache,inventory,excluded,5,dot)
            self.assertEqual([p.name for p in selected],['5.jpg','2.jpg','1.jpg'])

    def test_scan_connections_reuse_only_the_requested_host(self):
        from unittest.mock import patch
        from urllib.request import Request
        from scripts.restore_review_scans import ScanConnections
        with patch('scripts.restore_review_scans.HTTPSConnection') as factory:
            handler = ScanConnections()
            for page in (1,2):
                req = Request(f'https://dl.ndl.go.jp/{page}')
                req.timeout = 45
                handler.https_open(req)
            self.assertEqual(factory.call_count,1)
            self.assertEqual(factory.return_value.request.call_count,2)
            handler.close()
            factory.return_value.close.assert_called_once()

    def test_corrupt_cached_image_cannot_pass_restoration(self):
        from unittest.mock import patch
        from scripts.restore_review_scans import restore_scan
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = Path('scan.jpg')
            (root/path).write_bytes(b'truncated')
            client = Mock()
            with patch('scripts.cleanup_scan_images.read_scan', return_value=Mock(path=path)):
                with self.assertRaisesRegex(ValueError,'differs'):
                    restore_scan(root,path,client)
            client.get.assert_not_called()

    def test_ready_sheets_detect_changed_inputs_and_outputs(self):
        from scripts.dain_review_sheets import ready
        from kokusho_etl.storage import digest
        with TemporaryDirectory() as tmp:
            work = Path(tmp)
            scan = work/'scan.jpg'
            scan.write_bytes(b'scan')
            sha = digest(scan.read_bytes())
            scan.with_suffix('.iiif.json').write_text(json.dumps(dict(sha256=sha,canvas='canvas',ocr_sha256='ocr')))
            card = dict(scan=str(scan),original_sha256=sha,source={'canvas_id':'canvas'},ocr_sha256='ocr')
            (work/'packet.json').write_text(json.dumps([card]))
            for name in ('scope.json','live.sql','sheet-1.jpg','lines-1.txt'):
                (work/name).touch()
            hashes = {p.name:digest(p.read_bytes()) for p in work.iterdir()}
            (work/'summary.json').write_text(json.dumps(dict(review_sha256=hashes)))
            self.assertTrue(ready(work))
            scan.write_bytes(b'other')
            self.assertFalse(ready(work))
            scan.write_bytes(b'scan')
            (work/'lines-1.txt').unlink()
            self.assertFalse(ready(work))

    def test_held_entries_rechecked_with_fallback_on_concurrent_change(self):
        from unittest.mock import patch
        from scripts import supplement_facsimile_fields as sup
        for snapshots, expected in [(['start','start'],'subset'),(['new'],'full'),(['start','new'],'full')]:
            with self.subTest(snapshots=snapshots), \
                 patch.object(sup,'publication_snapshot',side_effect=snapshots), \
                 patch.object(sup,'stage_review_spans'), \
                 patch.object(sup,'staged_conflicts',return_value='subset') as check, \
                 patch.object(sup,'find_conflicts',return_value='full') as full:
                result = sup.recheck_selected(Mock(), [], [], ['11','13'], [11,12,13], 'start')
                self.assertEqual(result,expected)
                if check.called:
                    self.assertEqual(check.call_args.kwargs['recheck_ids'], [12])
                self.assertEqual(full.called,expected=='full')

    def test_review_history_ignores_nested_ids_and_invalidates_replacements(self):
        from scripts.review_history import last_selections
        from unittest.mock import patch
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root/'packet.json'
            path.write_text('[{"id":"12","source":{"id":"87"}}]')
            self.assertEqual(set(last_selections(root,root)),{12})
            original = Path.read_bytes
            def read(file):
                self.assertNotEqual(file,path)
                return original(file)
            with patch.object(Path,'read_bytes',read):
                self.assertEqual(set(last_selections(root,root)),{12})
            stamp = path.stat().st_mtime_ns
            new = root/'new.json'
            new.write_text('[{"id":"23","source":{"id":"87"}}]')
            os.utime(new,ns=(stamp,stamp))
            new.replace(path)
            self.assertEqual(set(last_selections(root,root)),{23})
            path.unlink()
            self.assertFalse(last_selections(root,root))

    def test_review_history_retries_oldest_when_only_held_entries_remain(self):
        from scripts.restore_review_scans import select_originals
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            scans = root/'scans'
            source = scans/'1870620'
            source.mkdir(parents=True)
            rows = []
            for n, stamp in [(1,2000),(2,1000)]:
                rows.append(dict(id=str(n),pending_fields={'definition':'pending'},
                                 heading_citations=[dict(source_id='1870620',page=n,bbox=[0,0,1,1])]))
                (source/f'{n}.jpg').touch()
                (source/f'{n}.iiif.json').touch()
                p=root/str(n)/'packet.json'
                p.parent.mkdir()
                p.write_text(json.dumps([rows[-1]]))
                os.utime(p,(stamp,stamp))
            inventory = root/'inventory.jsonl'
            inventory.write_text(''.join(json.dumps(row)+'\n' for row in rows))
            selected = select_originals(root,scans,inventory,set(),1,root/'dot')
            self.assertEqual([p.name for p in selected],['2.jpg'])

    def test_unindexed_edition_falls_back_without_using_outdated_offsets(self):
        from unittest.mock import patch
        from scripts import review_page_index as idx
        profile = dict(source_id='1',dictionary='coordinate',examples=[],volume='')
        with patch.object(idx,'index',return_value={'1':dict(batch='old',offsets=[0,3])}), \
             patch.object(idx,'source_config'), patch.object(idx,'checked_batch',return_value=('new',{})), \
             patch.object(idx,'artifact') as raw:
            self.assertIsNone(idx.indexed_pages(profile,[1]))
            raw.assert_not_called()

    def test_page_offset_cannot_select_another_page(self):
        from unittest.mock import patch
        from scripts import review_page_index as idx
        profile = dict(source_id='1',dictionary='coordinate',examples=[],volume='')
        manifest = {'sequences':[{'canvases':[{'label':'1','@id':'https://dl.ndl.go.jp/api/iiif/1/canvas/1'}]}]}
        raw = b'{"page":2,"book":"1","id":"1_2"}'
        with patch.object(idx,'index',return_value={'1':dict(batch='b',offsets=[0,len(raw)+2])}), \
             patch.object(idx,'source_config'), patch.object(idx,'checked_batch',return_value=('b',{})), \
             patch.object(idx,'artifact',side_effect=[json.dumps(manifest),raw]):
            with self.assertRaisesRegex(ValueError,'another page'):
                idx.indexed_pages(profile,[1])

    def test_kagaku_heading_bands_keep_edges_and_original_order(self):
        from scripts.reconcile_kagaku_headings import HeadingLayout, index_headings, placed_below
        rows = []
        for i, y in enumerate((0,134,135,199,200,335,401)):
            rows.append(dict(id=str(i),head='文',engine='legacy',
                             headword_citations=[dict(source_id='2538644',page=1,canvas_id='c',
                                                      evidence_kind='ndl_ocr',bbox=[100,y,50,100])]))
        layout = HeadingLayout()
        data = b'\n'.join(json.dumps(r).encode() for r in rows)
        self.assertEqual(index_headings(data),index_headings(data,layout=layout))
        for x in (74,75,175,176):
            for y in (0,65,66,199,200,201,400,466,467):
                point = dict(x=x,y=y)
                self.assertEqual(list(layout.nearby(1,'c',point)),
                    [r['id'] for r in rows if placed_below(point,r['headword_citations'][0]['bbox'])])
        self.assertEqual(layout.nearby(2,'c',dict(x=100,y=200)),{})

    def test_dictionary_counts_keep_missing_senses_separate(self):
        from scripts.editorial_counts import sense_counts_sql
        sql = sense_counts_sql('dain',hourly=True)
        self.assertIn("detail->'senses'='[]'::jsonb AS blank",sql)
        self.assertIn("WHERE blank AND NOT coalesce(pending,false)",sql)
        self.assertNotIn('WHERE blank AND',sense_counts_sql('jirin',hourly=True))
        with self.assertRaises(KeyError):
            sense_counts_sql('unknown')

    def test_citation_index_keeps_exact_source_page_and_interval_checks(self):
        from scripts.register_facsimile_review import citation_overlaps
        conn = Mock()
        for indexed in (True,False):
            citation_overlaps(conn, [42], indexed=indexed)
            query, args = conn.execute.call_args.args
            self.assertEqual('editorial_citation_keys' in query, indexed)
            self.assertIn("c->>'source_id'=old.source_id", query)
            self.assertIn("(c->>'page')::int=old.page",query)
            self.assertIn("t.a<(s->>'char_end')::int",query)
            self.assertIn("t.a IS NULL OR c->'ocr_ranges'='[]'::jsonb",query)
            self.assertEqual(args[0],[42])
        citation_overlaps(conn,[42],indexed=True,recheck_ids=[17])
        self.assertEqual(conn.execute.call_args.args[1],([17],))

    def test_no_ocr_intervals_still_check_red_marks(self):
        from unittest.mock import MagicMock, patch
        from scripts import stage_editorial_registration as stage
        conn = MagicMock()
        conn.execute.return_value.fetchall.return_value = []
        item = dict(dictionary='setsuyo',key='test',page=23,marker_bbox=[0,0,8,8],
                    headword_citation=dict(page=23,source_id='3439535',ocr_ranges=[]))
        with patch.object(stage,'setsuyo_marker_conflicts',return_value=[dict(key='test',other='prior')]):
            self.assertEqual(stage.conflicts(conn,[(item,1)]),{'test':['prior']})
        self.assertTrue(any('AND FALSE' in call.args[0] for call in conn.execute.call_args_list))

    def test_reassign_owners_requires_both_updates_and_exact_identity(self):
        from scripts.reassign_publication import write_reassigned_owners
        conn = Mock()
        owners = {str(i):dict(detail=dict(id=str(i)),document=dict(lexeme_id=i,summary='要約',
                      search_text='本文')) for i in [1,2]}
        conn.execute.return_value.fetchone.return_value = dict(details=2,documents=2)
        write_reassigned_owners(conn,owners)
        conn.execute.assert_called_once()
        conn.execute.return_value.fetchone.return_value = dict(details=2,documents=1)
        with self.assertRaisesRegex(ValueError,'Incomplete'):
            write_reassigned_owners(conn,owners)
        owners['1']['document']['lexeme_id']=2
        with self.assertRaisesRegex(ValueError,'differs'):
            write_reassigned_owners(conn,owners)

    def test_mixed_dictionary_assignments_dont_block_dain_queue(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            batch=root/'batch'
            (batch/'kagaku').mkdir(parents=True)
            (batch/'active-scope.json').write_text('[{"id":"42"}]')
            scope=batch/'kagaku/active-scope.json'
            scope.write_text('[{"entry":{"id":"73"}},{"key":"marker"}]')
            self.assertEqual(set(active_ids(root,root,scope.stat().st_mtime)),{42,73})

    def test_external_scan_requires_matching_image_and_receipt(self):
        from scripts.review_sources import bind_review_scan
        from kokusho_etl.storage import digest
        with TemporaryDirectory() as tmp:
            parent=Path(tmp)
            root=parent/'review'
            work=root/'cards'
            work.mkdir(parents=True)
            source=parent/'14.jpg'
            source.write_bytes(b'original')
            sha=digest(source.read_bytes())
            source.with_suffix('.iiif.json').write_text(json.dumps({'sha256':sha}))
            name=bind_review_scan(root,work,source,14,sha)
            self.assertTrue((root/name).samefile(source))
            self.assertEqual(bind_review_scan(root,work,source,14,sha),name)
            with self.assertRaises(ValueError):
                bind_review_scan(root,work,source,14,'wrong')
            (root/name).unlink()
            (root/name).write_bytes(b'changed')
            with self.assertRaises(ValueError):
                bind_review_scan(root,work,source,14,sha)

    def test_rejected_approval_does_not_leave_immutable_output(self):
        from scripts.supplement_facsimile_fields import save_approved_fields
        with TemporaryDirectory() as tmp:
            dest=Path(tmp)/'approval.json'
            with self.assertRaises(ValueError):
                save_approved_fields(dest,[],[],1)
            self.assertFalse(dest.exists())
