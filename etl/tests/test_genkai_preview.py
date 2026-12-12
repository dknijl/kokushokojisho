import unittest
from unittest.mock import patch

from scripts.genkai_overlap_review import audit_preview,publish_checked,reviewed_boxes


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
        check=patch('scripts.genkai_overlap_review.review_spec',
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
            with patch('scripts.genkai_overlap_review.review_spec',return_value=spec):
                with self.assertRaisesRegex(ValueError,'Incomplete adjacent pair'):
                    audit_preview(self.snapshot,self.old,preview)
