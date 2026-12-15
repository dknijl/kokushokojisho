from copy import deepcopy
import json
from pathlib import Path
import unittest

from scripts.compare_image_samples import exact_ocr_coverage, first_pass, summarize, variant_agreement


class ImageSummaryTests(unittest.TestCase):
    def test_missing_comparison_is_generated_once_and_corruption_is_rejected(self):
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from kokusho_etl.storage import digest
        from scripts import genkai_spread_report as spread

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / 'rebound'
            payload = b'{"run_id":"rebound"}'
            snapshot = folder / f'comparison-{digest(payload)}.json'

            def render(run):
                (root / run).mkdir()
                snapshot.write_bytes(payload)

            with patch.object(spread, 'Path', return_value=root), \
                    patch.object(spread, 'image_report', side_effect=render) as generate:
                self.assertEqual(spread.load_comparison('rebound'), {'run_id': 'rebound'})
                self.assertEqual(spread.load_comparison('rebound'), {'run_id': 'rebound'})
                snapshot.write_bytes(payload + b' ')
                with self.assertRaisesRegex(ValueError, 'Invalid image comparison'):
                    spread.load_comparison('rebound')
                generate.assert_called_once_with('rebound')

    def test_ocr_coverage_requires_the_whole_entry_and_no_other_text(self):
        first = dict(start=0, end=4, page=188)
        last = dict(start=7, end=18, page=188)
        rows = [dict(boxes=[first, last])]
        def score(*citations):
            return exact_ocr_coverage(rows, [[dict(citations=citations)]], 188)['matches']
        self.assertEqual(score(first), 0)
        self.assertEqual(score(first, dict(last, end=19)), 0)
        self.assertEqual(score(first, dict(last, page=189)), 0)
        self.assertEqual(score(dict(first, end=18)), 0)
        self.assertEqual(score(last, dict(first, end=2), dict(first, start=2)), 1)
        duplicate = dict(citations=[first, last])
        result = exact_ocr_coverage(rows, [[duplicate, duplicate]], 188)
        self.assertEqual((result['matches'], result['predictions']), (1, 2))

    def test_interrupted_trial_is_not_reused_or_counted_twice(self):
        from scripts.genkai_spread_report import interrupted_trial,read_run,ROOT
        first='ae9eb24c3f6790d3656052e80569b735a69a361ad3200aa33c84e6486e04dde0'
        second='e8c85ecb183211526921e7a5fa5ac31d409d843c794b0de9269188aff7eb8f49'
        if not all((ROOT/i/'plan.json').exists() for i in [first,second]):
            self.skipTest('requires local Genkai 125 inference records')
        plan=read_run(second)['plan']
        trial=interrupted_trial(first,plan)
        self.assertEqual((trial['completed'],trial['unfinished'],trial['reused']),(39,9,0))
        self.assertEqual([e['status_code'] for e in trial['errors']],[404])
        for overrides in [dict(pages=[]),dict(profile={}),dict(windows=plan['windows'][1:]),
                          dict(recovery=[dict(parent=first)])]:
            with self.assertRaises(ValueError):
                interrupted_trial(first,{**plan,**overrides})

    def test_reference_trials_share_ocr_transcription_and_field_assessments(self):
        from scripts.iroha_revision_report import same_transcription
        page=dict(raw_text='飛泉 同',lineage=dict(ocr='飛泉',image_sha256='image',
                  slots=[dict(headword='飛泉',reading=[],annotations='同')],status='before'))
        other=deepcopy(page)
        other['lineage'].update(status='after',isolate_references=True)
        self.assertTrue(same_transcription(page,other))
        for changed in [dict(ocr='泉'),dict(image_sha256='other'),dict(slots=[])]:
            self.assertFalse(same_transcription(page,dict(other,lineage={**other['lineage'],**changed})))
        self.assertFalse(same_transcription(page,dict(other,raw_text='飛泉')))

    def test_reference_trial_counts_attempts_once_and_scores_the_same_page_once(self):
        path=Path('docs/evidence/image-sample-comparison.json')
        sample=json.loads(path.read_bytes())['samples']['iroha-middle-3-v21']
        row=summarize([sample])['iroha']
        self.assertEqual((row['samples'],row['runs'],row['published']),(1,2,20))
        self.assertEqual(row['usage']['successful_requests'],21)
        self.assertEqual((row['first_pass']['spurious_readings'],row['spurious_readings']),(2,0))
        self.assertEqual(row['first_pass']['eligible'],18)
        earlier=json.loads(Path('docs/evidence/iroha-middle-3-v20.json').read_bytes())
        self.assertEqual(sample['first_pass']['run_id'],earlier['run_id'])
        self.assertEqual(sample['stages'][0],earlier['usage'])

    def setUp(self):
        path=Path('docs/evidence/image-sample-comparison.json')
        data=json.loads(path.read_bytes())['samples']
        self.pages=[data['genkai-101-section'],data['genkai-102-section']]

    def test_ordered_variants_count_missing_or_conflicting_predictions_as_errors(self):
        fields=dict(headword='言',variants=['云','曰'])
        row=dict(headword='言',expected_fields=fields,predictions=[])
        self.assertEqual(variant_agreement([row,{}]),[0,1])
        row['predictions'].append(dict(attributes=fields))
        self.assertEqual(variant_agreement([row]),[1,1])
        row['predictions'].append(dict(attributes=dict(headword='言',variants=['曰','云'])))
        self.assertEqual(variant_agreement([row]),[0,1])
        row['predictions'].pop(0)
        self.assertEqual(variant_agreement([row]),[0,1])

    def test_micro_average_and_lineage(self):
        a,b=self.pages
        totals=summarize(self.pages)['genkai']
        self.assertEqual(totals['clear_headwords']['recall'],(42+49)/(44+50))
        self.assertEqual(totals['usage']['successful_requests'],
                         a['usage']['successful_requests']+b['usage']['successful_requests'])
        self.assertIsNone(totals['usage']['estimated_usd'])
        b['stages'].append(deepcopy(a['stages'][0]))
        self.assertEqual(summarize(self.pages)['genkai'],totals)
        b['stages'][-1]['successful_requests']+=1
        with self.assertRaises(ValueError):
            summarize(self.pages)

    def test_missing_first_run_does_not_borrow_assisted_results(self):
        a,b=self.pages
        self.assertEqual(a['first_pass']['run_id'],a['stages'][0]['run_id'])
        self.assertNotEqual(a['first_pass']['run_id'],a['run_id'])
        b['first_pass']=first_pass(dict(parents=[dict(metrics=None)],metrics={'aligned':1}))
        first=summarize(self.pages)['genkai']['first_pass']
        self.assertEqual((first['samples'],first['unavailable']),(1,1))
        self.assertEqual(first['intervals_exact'],[67,74])

    def test_recheck_adds_cost_and_publication_but_not_another_reference(self):
        data=json.loads(Path('docs/evidence/image-sample-comparison.json').read_bytes())['samples']
        page=data['genkai-126-section']
        retry=data['genkai-126-entry-004165']
        before=summarize([page])['genkai']
        after=summarize([page,retry])['genkai']
        for field in ('samples','first_pass','clear_headwords','reading_exact','intervals_exact'):
            self.assertEqual(before[field],after[field])
        self.assertEqual(after['published'],before['published']+1)
        self.assertEqual(after['usage']['successful_requests'],before['usage']['successful_requests']+1)
        with self.assertRaisesRegex(ValueError,'no page assessment'):
            summarize([retry])
        with self.assertRaisesRegex(ValueError,'Duplicate entry recheck'):
            summarize([page,retry,retry])

    def test_duplicate_page_or_unknown_usage(self):
        a,b=self.pages
        with self.assertRaises(ValueError):
            summarize([a,a])
        for r in self.pages:
            for stage in r['stages']:
                stage['estimated_usd']=1
        self.assertIsNotNone(summarize(self.pages)['genkai']['usage']['estimated_usd'])
        b['stages'][0]['usage_unavailable_requests']=1
        self.assertIsNone(summarize(self.pages)['genkai']['usage']['estimated_usd'])
