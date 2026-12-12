"""Bounded retries must stop on a transport failure or an empty review queue."""
from contextlib import ExitStack
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock,patch

from kokusho_etl.langextract import recovery
from kokusho_etl.langextract.image_page import SECTIONS


class ImageBoxRevision(unittest.TestCase):
    @unittest.skipUnless(Path('data/processed/genkai-992954/126.jpg').is_file(), 'needs Genkai scan 126')
    def test_recheck_has_local_offsets_but_the_same_ocr_coordinates(self):
        from kokusho_etl.langextract.corpus import load_profile,source_pages
        from kokusho_etl.langextract.image_page import prepare_entry,prepare_section
        from kokusho_etl.langextract.image_report import genkai_ledger
        profile=load_profile('genkai')
        pages=source_pages(profile,[126])
        _,(whole,)=prepare_section(profile,pages)
        config,(single,)=prepare_entry(profile,pages,'GENKAI:004165')
        region=single['lineage']['parent_interval']
        slot,=single['lineage']['slots']
        old,=[s for s in whole['lineage']['slots'] if s['index_id']==slot['index_id']]
        self.assertEqual((slot['start'],slot['end']),(0,len(single['raw_text'])))
        self.assertEqual(region['sha256'],whole['input_sha256'])
        self.assertEqual(whole['raw_text'][region['start']:region['end']],single['raw_text'])
        self.assertEqual(slot['ocr_ranges'],old['ocr_ranges'])
        self.assertNotIn('leading_fragment',single['lineage'])
        self.assertNotEqual(genkai_ledger(single),genkai_ledger(whole))
        self.assertEqual(prepare_section(profile,pages,version=config['version']),(config,[single]))
        for invalid in ('GENKAI:004136','GENKAI:004209','GENKAI:００４１６５'):
            with self.assertRaises(ValueError):
                prepare_entry(profile,pages,invalid)

    def test_retry_preserves_completed_passages_and_targets_only_slots(self):
        original=dict(id='page')
        slot=dict(id='slot',scope='image_slot')
        completed=dict(reused=['page'],hashes={'chunks/page/raw.jsonl':'hash'})
        isolated=dict(**completed,isolated=[[0,8]],slot_prompt=recovery.SLOT_PROMPTS[0],image_examples=[])
        retry=dict(**completed,retry_slots=['slot'],prompt=recovery.SINGLE_RESULT_PROMPT)
        plan=dict(settings=dict(max_char_buffer=400,overlap=0),profile=dict(dictionary='genkai'),
                  pages=[{}],recovery=[isolated,retry])
        with patch.object(recovery,'windows',side_effect=lambda *_:[original]), \
             patch.object(recovery,'retry_examples',return_value=[]), \
             patch.object(recovery,'slot_windows',return_value=[slot]):
            self.assertEqual(recovery.expected_windows(plan),[original,slot])
            for change in [dict(hashes={}),dict(retry_slots=['page']),dict(prompt=''),
                           dict(reused=[]),dict(retry_slots=[])]:
                plan['recovery']=[isolated,{**retry,**change}]
                with self.assertRaisesRegex(ValueError,'interrupted slot'):
                    recovery.expected_windows(plan)

    def test_interrupted_passages_require_recorded_failures(self):
        plan=dict(windows=[dict(id=x) for x in ('complete','failed','pending')])
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/'chunks/complete').mkdir(parents=True)
            (root/'chunks/complete/raw.jsonl').write_text('{}')
            path=root/'chunks/failed/failures'
            path.mkdir(parents=True)
            with self.assertRaisesRegex(ValueError,'No recorded'):
                recovery.interrupted_windows(plan,root)
            data=recovery.canonical(dict(chunk_id='failed',error_class='ModelCallError',
                 status='failed; raw responses retained; not published'))
            checkpoint=path/(recovery.digest(data)+'.json')
            checkpoint.write_bytes(data)
            self.assertEqual(recovery.interrupted_windows(plan,root),{'failed','pending'})
            checkpoint.write_bytes(data.replace(b'ModelCallError',b'changed'))
            with self.assertRaisesRegex(ValueError,'No recorded'):
                recovery.interrupted_windows(plan,root)

    def test_unchanged_inference_windows_and_all_checkpoints_required(self):
        window={'id':'w'}
        revision=dict(rebind_boxes=True,parent='original',reused=['w'],
                      hashes={'chunks/w/raw.jsonl':'hash'})
        plan=dict(settings=dict(max_char_buffer=400,overlap=0),profile=dict(dictionary='genkai'),
                  pages=[],recovery=[revision])
        with patch.object(recovery,'windows',return_value=[window]):
            self.assertEqual(recovery.expected_windows(plan),[window])
            revision['reused']=[]
            with self.assertRaises(ValueError):
                recovery.expected_windows(plan)
            revision['reused']=['w']
            revision['hashes'].clear()
            with self.assertRaises(ValueError):
                recovery.expected_windows(plan)

    def test_unprinted_pos_is_not_inserted_in_llm_input(self):
        section=json.loads(SECTIONS['992954',109][0].read_bytes())
        slot,=[s for g in section['groups'] for s in g if s['fields']['headword']==['所謂']]
        self.assertTrue(slot['hold'])
        self.assertNotIn('part_of_speech',slot['fields'])
        self.assertTrue(slot['quote'].startswith('いは-ゆる【所謂】'))


class ImageResolution(unittest.TestCase):
    def setUp(self):
        self.stack=ExitStack()
        self.addCleanup(self.stack.close)
        self.root=Path(self.stack.enter_context(TemporaryDirectory()))
        (self.root/'first').mkdir()
        (self.root/'first/complete.json').write_text('{}')
        config=json.loads(SECTIONS['992954',105][0].read_bytes())
        self.profile=config['profile']
        self.pages=[dict(lineage=dict(slots=[s for g in config['groups'] for s in g]))]
        self.settings=Mock()
        self.settings.public.return_value={}
        self.plan=dict(profile=self.profile,pages=self.pages,windows=[],settings={})
        for name,result in [('read_run',dict(plan=self.plan)),('expected_windows',[]),('same_image_input',True)]:
            self.stack.enter_context(patch.object(recovery,name,return_value=result))
        self.retry=self.stack.enter_context(patch.object(recovery,'retry_image'))
        self.report=self.stack.enter_context(patch('kokusho_etl.langextract.image_report.report',
                                                   return_value=dict(report='comparison',eligible=1)))
        self.stack.enter_context(patch('kokusho_etl.langextract.runtime.statistics',return_value=dict(successful_requests=1)))
        self.stack.enter_context(patch('kokusho_etl.langextract.runtime.validate_run',side_effect=lambda i,r:dict(run_id=i)))

    def resolve(self,**options):
        return recovery.resolve_image('first',self.profile,self.pages,self.settings,root=self.root,**options)

    def test_no_calls_or_reports_in_dry_run(self):
        result=self.resolve(dry_run=True)
        self.assertEqual(result['max_additional_windows'],4*66)
        self.assertFalse(result['model_called'])
        self.retry.assert_not_called()
        self.report.assert_not_called()

    def test_bounded_retries(self):
        self.retry.side_effect=[dict(run_id=i) for i in ['second','third','fourth','fifth']]
        result=self.resolve(resume=True)
        self.assertEqual(result['run_id'],'fifth')
        self.assertEqual([s['run_id'] for s in result['stages']],['first','second','third','fourth','fifth'])
        self.assertEqual([call.args[0] for call in self.retry.call_args_list],['first','second','third','fourth'])
        self.assertTrue(all(c.kwargs['resume'] and c.kwargs['isolate'] for c in self.retry.call_args_list))
        self.assertFalse(result['database_written'])

    def test_no_retry_after_no_eligible_slots(self):
        self.retry.side_effect=recovery.NoRetryIntervals()
        self.assertEqual(self.resolve()['run_id'],'first')
        self.assertEqual(self.retry.call_count,1)

    def test_separate_prompts_for_three_senses_and_two_senses_with_notes(self):
        section=json.loads(SECTIONS['992954',109][0].read_bytes())
        rows={s['fields']['headword'][0]:s['quote'] for g in section['groups'] for s in g}
        for head in ('飯','巖','石木','岩根','祝茸'):
            text=rows[head]
            slot=dict(start=0,end=len(text),hold='')
            page=dict(id='109',raw_text=text,lineage=dict(slots=[slot]))
            if head=='石木':
                w,=recovery.slot_windows(page,[[0,len(text)]],paired=True)
                self.assertEqual(w['three_sense_retry'],'numbered')
                self.assertNotIn('two_sense_retry',w)
                self.assertIn('3つ',recovery.window_profile(self.plan,w)['prompt'])
            elif head in ('飯','巖'):
                w,=recovery.slot_windows(page,[[0,len(text)]],paired=True)
                profile=recovery.window_profile(self.plan,w)
                self.assertEqual(profile['prompt'],recovery.TWO_SENSE_PROMPT)
                self.assertTrue(all(e['page']==97 for e in profile['examples']))
            else:
                with self.assertRaises(ValueError):
                    recovery.slot_windows(page,[[0,len(text)]],paired=True)

    def test_errors_are_not_an_empty_queue(self):
        for exc in (ConnectionError,ValueError):
            self.retry.side_effect=exc
            with self.assertRaises(exc):
                self.resolve()
        self.assertEqual(self.retry.call_count,2)

    def test_changed_model_refused(self):
        self.settings.public.return_value={'model':'changed'}
        with self.assertRaises(ValueError):
            self.resolve()
        self.retry.assert_not_called()

    def test_kana_example_choice_does_not_use_reference_fields(self):
        text='いつち(副)〔一ノ音便〕第一ニ。最モ。「ー好イ」'
        slot=dict(start=0,end=len(text),hold='')
        page=dict(id='105',raw_text=text,lineage=dict(slots=[slot]))
        window,=recovery.slot_windows(page,[[0,len(text)]],framed=True)
        self.assertEqual(window['text'],text)
        self.assertTrue(window['kana_retry'])
        prompt=recovery.window_profile(self.plan,window)
        self.assertEqual(prompt['prompt'],recovery.KANA_PROMPT)
        self.assertTrue(prompt['examples'])
        for example in prompt['examples']:
            self.assertEqual(example['page'],97)
            self.assertNotIn('【',example['text'])
        with self.assertRaises(ValueError):
            recovery.window_profile(dict(profile=dict(examples=[])),window)
        final,=recovery.slot_windows(page,[[0,len(text)]],framed=True,notes=True)
        self.assertNotEqual(window['id'],final['id'])
        policy=recovery.window_profile(self.plan,final)
        self.assertEqual(policy['prompt'],recovery.KANA_NOTES_PROMPT)
        self.assertEqual(policy['examples'],prompt['examples'])
        numbered=dict(final,text='いと-な-し(形・一)(一)暇無シ。イソガハシ。忙(二)少シバカリナリ。僅ナリ。')
        examples=recovery.window_profile(self.plan,numbered)['examples']
        self.assertEqual(examples[1:],prompt['examples'])
        self.assertEqual(examples[0]['page'],97)
        self.assertIn('(二)',examples[0]['text'])
