import json
from pathlib import Path
import unittest
from unittest.mock import patch

from scripts.genkai_overlap_review import audit_preview,publish_checked,reviewed_boxes
from scripts.genkai_preflight import is_published_carry, matches_numbered_carry


class PublishedCarryTests(unittest.TestCase):
    def test_fukuru_accounts_for_note_before_numbered_senses(self):
        ledger = json.loads(Path('docs/evidence/genkai-521-522-joined.json').read_bytes())
        fields = ledger['extraction']['fields']
        note, = fields['annotations']
        left, right = note['source_segments']
        self.assertEqual((left['raw_text'], right['raw_text']), ('〔噴クノ轉カ', 'ト云〕'))
        tail = ledger['joined']['parts'][1]
        row = dict(senses=[dict(citations=[dict(
            page=522, source_id='992954', source_url=tail['source_url'], canvas_id=tail['canvas'],
            span_start=a, span_end=b, quote=tail['text'][a:b])]) for a,b in [(6,26), (29,40)]])
        self.assertTrue(matches_numbered_carry(row, 522, ledger))
        for span, key, value in [(left, 'char_end', 20), (right, 'char_start', 1),
                                 (right, 'iiif_canvas_id', left['iiif_canvas_id']),
                                 (note, 'text', '〔噴クノ轉カ〕')]:
            with self.subTest(key=key), patch.dict(span, {key: value}):
                self.assertFalse(matches_numbered_carry(row, 522, ledger))
        with patch.dict(fields, annotations=[]):
            self.assertFalse(matches_numbered_carry(row, 522, ledger))
        with patch.dict(tail, text=tail['text'].replace('(一)', '(二)')):
            self.assertFalse(matches_numbered_carry(row, 522, ledger))

    def test_hinotameshi_retains_one_sense_without_consuming_hinote(self):
        ledger = json.loads(Path('docs/evidence/genkai-510-511-joined.json').read_bytes())
        audit = ledger['audit']
        tail = ledger['joined']['parts'][1]
        section = json.loads(Path('config/extraction/genkai-511-section.json').read_bytes())
        page = dict(page=511, lineage=dict(leading_fragment=section['leading_fragment'],
                    slots=[dict(index_id=audit['following_id'], ocr_boxes=[3,4,5,6])],
                    image_sha256=tail['image_sha256'], ocr_sha256=tail['ocr_sha256']))
        cite = dict(source_id='992954', page=511, quote=tail['text'], span_start=0,
                    span_end=len(tail['text']), source_url=tail['source_url'], canvas_id=tail['canvas'])
        row = dict(id=audit['previous_id'], headword_index=dict(entry_id=audit['index_id']),
                   machine_extraction=dict(ledger['publication'], record_sha256=audit['record_sha256']),
                   senses=[dict(citations=[cite])])
        self.assertNotEqual(tail['text'], tail['ocr'])
        self.assertTrue(is_published_carry(row, page))
        for change in (dict(span_start=1), dict(span_end=len(tail['text'])+1),
                       dict(quote=tail['ocr']), dict(source_url=''), dict(canvas_id='')):
            other = dict(row, senses=[dict(citations=[dict(cite, **change)])])
            self.assertFalse(is_published_carry(other, page))
        self.assertFalse(is_published_carry(dict(row, id=''), page))
        self.assertFalse(is_published_carry(dict(row, senses=row['senses']*2), page))
        page['lineage']['slots'][0]['ocr_boxes'].append(2)
        self.assertFalse(is_published_carry(row, page))

    def test_hiogi_keeps_existing_id_and_separate_definitions(self):
        ledger = json.loads(Path('docs/evidence/genkai-500-501-joined.json').read_bytes())
        audit = ledger['audit']
        tail = ledger['joined']['parts'][1]
        section = json.loads(Path('config/extraction/genkai-501-section.json').read_bytes())
        page = dict(page=501, lineage=dict(leading_fragment=section['leading_fragment'],
                    slots=[dict(index_id=audit['following_id'], ocr_boxes=[13,14])],
                    image_sha256=tail['image_sha256'], ocr_sha256=tail['ocr_sha256']))
        first, last = tail['text'].split('(二)')
        def sense(start, text):
            return dict(citations=[dict(source_id='992954', page=501, quote=text, span_start=start,
                        span_end=start+len(text), source_url=tail['source_url'], canvas_id=tail['canvas'])])
        row = dict(id=audit['previous_id'], headword_index=dict(entry_id=audit['index_id']),
                   machine_extraction=dict(ledger['publication'], record_sha256=audit['record_sha256']),
                   senses=[sense(0, first), sense(len(first)+3, last)])
        self.assertTrue(is_published_carry(row, page))
        self.assertFalse(is_published_carry(dict(row, id=''), page))
        self.assertFalse(is_published_carry(dict(row, senses=[sense(0, tail['text'])]), page))
        self.assertFalse(is_published_carry(dict(row, senses=row['senses'][::-1]), page))

    def test_extension_keeps_ocr_distinct_from_corrected_example(self):
        receipt = json.loads(Path('docs/evidence/genkai-318-extension.json').read_bytes())
        section = json.loads(Path('config/extraction/genkai-318-section.json').read_bytes())
        carry = section['leading_fragment']
        self.assertEqual(carry['text'], '「ーノオ」')
        self.assertEqual(receipt['citations'][-1]['quote'], '「ーノ才」')
        row = dict(id=receipt['entry_id'], headword_index=dict(entry_id=receipt['index_id']),
                   image_continuation={}, senses=[dict(citations=receipt['citations'])])
        page = dict(page=318, lineage=dict(leading_fragment=carry, slots=[dict(ocr_boxes=[1, 2, 143])],
                    image_sha256=section['profile']['image_sha256']))
        # Keep the test independent of local inference files and database contents.
        with patch('scripts.genkai_preflight.verify_extension'), patch(
                'scripts.genkai_preflight.digest', return_value=receipt['detail_sha256']):
            self.assertTrue(is_published_carry(row, page))
            page['lineage']['leading_fragment'] = dict(carry, text='「ーノ才」')
            self.assertFalse(is_published_carry(row, page))
            page['lineage']['leading_fragment'] = carry
            page['lineage']['image_sha256'] = ''
            self.assertFalse(is_published_carry(row, page))

    def test_numbered_carry_preserves_separate_citations(self):
        ledger = json.loads(Path('docs/evidence/genkai-266-267-joined.json').read_bytes())
        audit, pub = ledger['audit'], ledger['publication']
        tail = ledger['joined']['parts'][1]
        carry = dict(index_id=audit['index_id'], ocr_ranges=tail['ocr_ranges'], text=tail['ocr'])
        slot = dict(index_id=audit['following_id'], ocr_boxes=[3, 4, 5])
        page = dict(page=267, lineage=dict(leading_fragment=carry, slots=[slot],
                    image_sha256=tail['image_sha256'], ocr_sha256=tail['ocr_sha256']))
        def cite(start, end):
            return dict(source_id='992954', page=267, quote=tail['text'][start:end],
                        span_start=start, span_end=end, source_url=tail['source_url'], canvas_id=tail['canvas'])
        row = dict(id=pub['entry_ids'][0], headword_index=dict(entry_id=audit['index_id']),
                   machine_extraction=dict(pub, record_sha256=audit['record_sha256']),
                   senses=[dict(citations=[]), dict(citations=[cite(0, 10)]), dict(citations=[cite(13, 24)])])
        self.assertTrue(is_published_carry(row, page))
        for bad in ([], [cite(10, 24)], [dict(cite(13, 24), span_start=12)],
                    [dict(cite(13, 24), canvas_id='')], [dict(cite(13, 24), quote='剃毛。')]):
            row['senses'][-1]['citations'] = bad
            self.assertFalse(is_published_carry(row, page))

    def test_corrected_carry_checks_ocr_and_citation_separately(self):
        for n in (210, 255):
            with self.subTest(page=n):
                self.check_corrected_carry(n)

    def check_corrected_carry(self, n):
        ledger = json.loads(Path(f'docs/evidence/genkai-{n-1}-{n}-joined.json').read_bytes())
        audit, pub = ledger['audit'], ledger['publication']
        tail = ledger['joined']['parts'][1]
        self.assertNotEqual(tail['ocr'], tail['text'])
        carry = dict(index_id=audit['index_id'], ocr_ranges=tail['ocr_ranges'], text=tail['ocr'])
        slot = dict(index_id=audit['following_id'], ocr_boxes=audit.get('following_boxes', [3,4,5]))
        ref = dict(leading_fragment=carry, slots=[slot], image_sha256=tail['image_sha256'],
                   ocr_sha256=tail['ocr_sha256'])
        page = dict(page=n, lineage=ref)
        machine = dict(run_id=pub['run_id'], import_id=pub['import_id'], record_sha256=audit['record_sha256'])
        citation = dict(source_id='992954', page=n, quote=tail['text'])
        row = dict(id=pub['entry_ids'][0], headword_index=dict(entry_id=audit['index_id']),
                   senses=[dict(citations=[citation])], machine_extraction=machine)
        self.assertTrue(is_published_carry(row, page))
        for key in ('run_id', 'import_id'):
            self.assertFalse(is_published_carry(dict(row, machine_extraction={**machine,key:''}), page))
        citation['quote'] = tail['ocr']
        self.assertFalse(is_published_carry(row, page))
        citation['quote'] = carry['text'] = tail['text']
        self.assertFalse(is_published_carry(row, page))

    def test_redirected_carry_requires_its_publication_receipt(self):
        ledger = json.loads(Path('docs/evidence/genkai-206-207-joined.json').read_bytes())
        audit, pub = ledger['audit'], ledger['publication']
        tail = ledger['joined']['parts'][1]
        carry = dict(index_id=audit['index_id'], ocr_ranges=tail['ocr_ranges'], text='蔬菜ナド。')
        slot = dict(index_id=audit['following_id'], ocr_boxes=[1,2,3])
        page = dict(page=207, lineage=dict(leading_fragment=carry, slots=[slot],
                    image_sha256=tail['image_sha256'], ocr_sha256=tail['ocr_sha256']))
        machine = dict(run_id=pub['run_id'], import_id=pub['import_id'], record_sha256=audit['record_sha256'])
        citation = dict(source_id='992954', page=207, quote=tail['text'])
        row = dict(id=pub['entry_ids'][0], headword_index=dict(entry_id='GENKAI:009981'),
                   senses=[dict(citations=[citation])], machine_extraction=machine)
        self.assertTrue(is_published_carry(row, page))
        self.assertFalse(is_published_carry(dict(row, id=audit['previous_id']), page))
        for key in machine:
            self.assertFalse(is_published_carry(dict(row, machine_extraction={**machine,key:''}), page))
        slot['ocr_boxes'].append(0)
        self.assertFalse(is_published_carry(row, page))

    def test_only_exact_preceding_entry_can_be_omitted_from_legacy_review(self):
        evidence=json.loads(Path('docs/evidence/genkai-147-148-joined.json').read_bytes())
        audit=evidence['audit']
        first,tail=evidence['joined']['parts']
        self.assertTrue(first['text'].endswith('スグ') and tail['text'].startswith('スグ'))
        self.assertEqual(evidence['extraction']['raw_text'], first['text']+tail['text'])
        cite=dict(source_id='992954',page=148,quote=tail['text'])
        row=dict(id=audit['index_only_id'],headword_index=dict(entry_id=audit['index_id']),
                 senses=[dict(citations=[cite])],machine_extraction=evidence['publication'] |
                 dict(record_sha256=audit['record_sha256']))
        carry=dict(index_id=audit['index_id'],ocr_ranges=tail['ocr_ranges'],text=tail['text'])
        slot=dict(index_id=audit['following_id'],ocr_boxes=[2,3,4,5,6])
        page=dict(page=148,lineage=dict(leading_fragment=carry,slots=[slot],
                  image_sha256=tail['image_sha256'],ocr_sha256=tail['ocr_sha256']))
        self.assertTrue(is_published_carry(row,page))
        for change in (dict(id=''),dict(headword_index=dict(entry_id=slot['index_id'])),
                       dict(machine_extraction=dict(record_sha256='0'*64)),
                       dict(senses=[dict(citations=[dict(cite,quote=cite['quote'][2:])])]),
                       dict(senses=[dict(citations=[cite,cite])])):
            self.assertFalse(is_published_carry(dict(row,**change),page))
        slot['ocr_boxes'].append(1)
        self.assertFalse(is_published_carry(row,page))


class BoxReviewTests(unittest.TestCase):
    def setUp(self):
        self.ref=dict(ocr='語學ノ語ニ、動詞ノ動作うちけ',
                      ocr_regions=[[0,4,1,2,3,4],[4,11,5,6,7,8],[11,14,9,10,11,12]],
                      excluded=[2])
        self.extra=dict(box=1,xyxy=[5,6,7,8],quote='ニ、動詞ノ動作',note='次段の冒頭')
        self.margin=dict(box=2,xyxy=[9,10,11,12],quote='うちけ',note='柱')
        self.old={(0,4)}
        self.current={(0,4),(4,11)}

    def test_restores_only_inspected_full_boxes(self):
        check=reviewed_boxes(self.old,self.current,self.ref,dict(boxes=[self.extra]))
        self.assertEqual(check['additional_ocr_fragments'],[[4,11,self.extra['quote']]])
        check=reviewed_boxes(self.old|{(11,14)},self.current,self.ref,dict(boxes=[self.extra,self.margin]))
        self.assertEqual(check['margin'],[self.margin])
        self.assertEqual(check['additional_boxes'],[self.extra])

    def test_no_guessing_or_body_text_removal(self):
        for boxes in ([],[self.margin],[self.extra,self.extra],[dict(self.extra,quote='語')],
                      [dict(self.extra,xyxy=[5,6,8,9])],[dict(self.extra,note='')]):
            with self.assertRaises(ValueError):
                reviewed_boxes(self.old,self.current,self.ref,dict(boxes=boxes))
        with self.assertRaises(ValueError):
            reviewed_boxes(self.current,self.old,self.ref,dict(boxes=[self.extra]))


class PreviewTests(unittest.TestCase):
    def test_locked_publication_fingerprint(self):
        from kokusho_etl.langextract.publication import publication_fingerprint
        from kokusho_etl.langextract.importer import import_run
        item=dict(detail=dict(id='new',senses=['炙リ燒ク。炙']),redirect=dict(previous_id='prior'))
        expected=publication_fingerprint(self.preview,[item])
        live=dict(self.preview,database_written=True,status='published')
        self.assertEqual(expected,publication_fingerprint(live,[item]))
        for change in [dict(import_id='other'),dict(entry_ids=['next','new']),
                       dict(redirects={}),dict(errors=[{'source_entry_key':'other'}])]:
            self.assertNotEqual(expected,publication_fingerprint(dict(live,**change),[item]))
        for change in [dict(detail=dict(id='new',senses=[])),dict(redirect=None)]:
            self.assertNotEqual(expected,publication_fingerprint(live,[dict(item,**change)]))
        with self.assertRaisesRegex(ValueError,'requires --publish'):
            import_run('run',expect_preview=expected)

    def setUp(self):
        self.snapshot=dict(id='import',parameters=dict(run_id='run'),
            pages=[dict(page=1,lineage=dict(slots=[
                dict(start=i,end=i+1,index_id=str(i),hold='') for i in range(2)]))],
            records=[dict(source_entry_key=str(i),source_segments=[dict(char_start=i,char_end=i+1)])
                     for i in range(2)])
        self.old=[dict(id='prior')]
        self.preview=dict(run_id='run',import_id='import',database_written=False,
            status='publication_planned_only',new_entries=0,review_status='provisional',
            errors=[],entries=2,entry_ids=['new','next'],redirects={'prior':'new'})
        check=patch('scripts.genkai_overlap_review.interval_review',
                    return_value={'checks':{'0':{'previous_id':'prior'}}})
        check.start()
        self.addCleanup(check.stop)

    @patch('scripts.genkai_overlap_review.reviewed_overlap',return_value={'checked':True})
    def test_preview_requires_both_original_identity_and_target(self,review):
        def verify(**updates):
            return audit_preview(self.snapshot,self.old,dict(self.preview,**updates))
        self.assertEqual(verify()['redirects'],1)
        for change in [dict(redirects={}),dict(redirects={'prior':'next'}),dict(run_id='other'),
                       dict(entry_ids=['new','new']),dict(database_written=True),
                       dict(errors=[{'source_entry_key':'foreign'}])]:
            with self.assertRaises(ValueError):
                verify(**change)
        review.return_value=None
        with self.assertRaises(ValueError):
            verify()

    def test_cannot_invent_an_old_record(self):
        with self.assertRaises(ValueError):
            audit_preview(self.snapshot,[],self.preview)
        with self.assertRaises(ValueError):
            audit_preview(self.snapshot,self.old*2,self.preview)

    @patch('kokusho_etl.langextract.importer.import_run')
    @patch('scripts.genkai_overlap_review.reviewed_overlap',return_value={'checked':True})
    def test_automatic_release_requires_a_verified_preview(self,review,import_run):
        import_run.return_value={**self.preview,'preview_sha256':'fingerprint'}
        review.return_value=None
        with self.assertRaisesRegex(ValueError,'Previous OCR source'):
            publish_checked(self.snapshot,self.old)
        import_run.assert_called_once_with('run',publish=True,dry_run=True)
        review.return_value={'checked':True}
        publish_checked(self.snapshot,self.old)
        import_run.assert_called_with('run',publish=True,expect_preview='fingerprint')

    def test_reject_one_sided_homonym_or_annotation_change(self):
        preview=dict(self.preview,entries=1,entry_ids=['new'],errors=[dict(source_entry_key='1')])
        for spec in [dict(ordered_pairs={'0':dict(parts=[dict(index_id=k) for k in ('0','1')])}),
                     dict(transfers=[dict(keys=['0','1'])])]:
            with patch('scripts.genkai_overlap_review.interval_review',return_value=spec):
                with self.assertRaisesRegex(ValueError,'Incomplete adjacent pair'):
                    audit_preview(self.snapshot,self.old,preview)
