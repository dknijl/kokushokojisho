"""Real image continuation: the last gloss crosses to a new scan."""
from copy import deepcopy
import json
from pathlib import Path
import unittest

from kokusho_etl.langextract.corpus import load_profile, source_pages, source_spans, windows
from kokusho_etl.langextract.genkai_continuation import prepare_joined, check_joined, verify_legacy
from kokusho_etl.storage import canonical, digest


ARCHIVE=Path('data/processed/genkai-992954/116-before.json')


class SenseBoundary(unittest.TestCase):
    def test_published_okoshigome_requires_the_same_opening_and_tail(self):
        from kokusho_etl.langextract.genkai_continuation import READINGS, check_published_prefix
        review=json.loads(READINGS.read_bytes())['140']
        pin=review['opening_publication']
        row=json.loads(Path('docs/evidence/genkai-139-section.json').read_bytes())['rows'][-1]
        text=row['transcription']
        slot=dict(index_id=row['index_id'],start=0,end=len(text),ocr_boxes=row['boxes'])
        prev=dict(page=139,raw_text=text,lineage=dict(slots=[slot]))
        carry=dict(text=pin['next_ocr'],ocr_ranges=[dict(box=1),dict(box=2)])
        page=dict(lineage=dict(image_sha256=pin['next_image_sha256'],leading_fragment=carry))
        check_published_prefix(prev,page,pin)
        for change in (dict(next_boxes=[1,2,3]),dict(next_ocr=review['transcription']),
                       dict(next_image_sha256='0'*64),dict(record_sha256='0'*64)):
            with self.assertRaises(ValueError):
                check_published_prefix(prev,page,{**pin,**change})

    def test_blank_headword_is_counted_only_as_a_failed_attempt(self):
        from kokusho_etl.langextract.joined_report import rejected_prediction
        report=json.loads(Path('docs/evidence/genkai-132-133-joined.json').read_bytes())
        rejected,=report['rejected_attempts']
        error,=rejected['errors']
        self.assertTrue(rejected_prediction(error))
        self.assertFalse(rejected_prediction(dict(error,reason='unknown')))
        self.assertFalse(rejected_prediction(dict(error,candidate={})))
        self.assertEqual(report['cumulative_usage']['successful_requests'],2)
        fields=report['extraction']['fields']
        self.assertEqual(fields['headword'][0]['text'],'うれ-ふ')
        self.assertEqual(len(fields['definition']),4)

    def test_new_scan_starts_at_second_sense(self):
        from kokusho_etl.langextract.genkai_continuation import numbered_parts
        path=Path('config/extraction/genkai-132-section.json')
        entry=json.loads(path.read_bytes())['groups'][-1][-1]
        initial,=entry['fields']['definition']
        opening='うれ-ふ(他動・規・二)(一)'+initial
        later=['歎キ思フ。シンパイニオモフ。アンジル。憂','悲ム。ナゲク。愁','病ム。患']
        tail='(二)'+later[0]+'(三)'+later[1]+'(四)'+later[2]
        audit=dict(first_fragment=opening,completion='',later_senses=later,
                   note='132コマ末の愁訴で第一義が終わる。133コマ冒頭は第二義。')
        def check(text, **changes):
            return numbered_parts(entry['quote'],[initial],
                                  dict(transcription=text,numbered={**audit,**changes}))
        self.assertEqual(check(tail),(opening,[initial,*later]))
        for text in (tail[3:],tail.replace('(二)','(三)'), '愁訴'+tail):
            with self.assertRaises(ValueError):
                check(text)
        with self.assertRaises(ValueError):
            check(' '+tail,completion=' ')


class RubyGeometry(unittest.TestCase):
    def test_odd_width_rounding_requires_the_pinned_column_and_short_ruby(self):
        from kokusho_etl.langextract.genkai_continuation import aligned_ruby
        regions={404:[3202,3204,788,2506,818,2551],406:[3208,3230,743,2225,802,2843]}
        ruby=dict(box=404,main_box=406)
        self.assertTrue(aligned_ruby(regions,[406,404],ruby))
        self.assertFalse(aligned_ruby(regions,[406,404],dict(box=404)))
        for box in [[788,2506,819,2551],[803,2506,833,2551],
                    [788,2224,818,2300],[788,2225,818,2534]]:
            regions[404]=[3202,3204,*box]
            self.assertFalse(aligned_ruby(regions,[406,404],ruby))

    def test_rejected_responses_included_once_in_continuation_usage(self):
        report=json.loads(Path('docs/evidence/genkai-123-124-joined.json').read_bytes())
        rejected=report['rejected_attempts']
        self.assertEqual(len(rejected),2)
        self.assertEqual(len({r['run_id'] for r in [report,*rejected]}),3)
        for attempt in rejected:
            self.assertTrue(attempt['reason'])
            self.assertEqual({e['reason'] for e in attempt['errors']},{'continuation_mismatch'})
        for key,total in report['cumulative_usage'].items():
            self.assertEqual(total,sum(r['usage'][key] for r in [report,*rejected]))
        self.assertEqual(report['cumulative_usage']['successful_requests'],3)

    def test_slight_overhang_requires_the_pinned_adjacent_column(self):
        from kokusho_etl.langextract.genkai_continuation import aligned_ruby
        regions={387:[0,1,788,2129,817,2185],388:[1,2,742,2131,809,2926]}
        ruby=dict(box=387,main_box=388)
        self.assertTrue(aligned_ruby(regions,[387,388],ruby))
        self.assertFalse(aligned_ruby(regions,[387,388],dict(box=387)))
        self.assertFalse(aligned_ruby(regions,[387,388],dict(ruby,main_box=386)))
        for box in [[788,2128,817,2185],[810,2129,839,2185],[788,2129,817,2140]]:
            regions[387]=[0,1,*box]
            self.assertFalse(aligned_ruby(regions,[387,388],ruby))


@unittest.skipUnless(Path('data/processed/genkai-992954/124.jpg').is_file(), 'requires NDL scans')
class SingleSenseContinuation(unittest.TestCase):
    def test_verb_note_stays_out_of_gloss_and_both_examples_stay_in_it(self):
        profile=load_profile('genkai')
        raw=source_pages(profile,[123,124])
        prompt,pages=prepare_joined(profile,raw)
        prior,original=prepare_joined(profile,raw,version='genkai-joined-123-124-1')
        self.assertEqual([p['raw_text'] for p in pages],[p['raw_text'] for p in original])
        self.assertNotIn('annotations',original[0]['lineage']['expected_fields'])
        self.assertEqual([e['page'] for e in prompt['examples']],[112])
        self.assertNotIn('打タルノ轉カ',str(prompt['examples'])+prompt['prompt'])
        fields=pages[0]['lineage']['expected_fields']
        self.assertEqual(fields['headword'],['う-つ'])
        self.assertEqual(fields['annotations'],['〔打タルノ轉カ〕'])
        gloss,=fields['definition']
        self.assertNotIn('打タル',gloss)
        self.assertIn('ムケニ、ウテテゾ',gloss)
        self.assertTrue(gloss.endswith('カナシキ」所壓'))
        self.assertNotIn('ウツロナル',gloss)
        self.assertEqual(original[0]['lineage']['expected_fields']['definition'],[fields['annotations'][0]+gloss])


@unittest.skipUnless(ARCHIVE.is_file(), 'needs Genkai 115/116 and pre-publication snapshot')
class GenkaiContinuation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.profile=load_profile('genkai')
        cls.raw=source_pages(cls.profile,[115,116])
        _,cls.pages=prepare_joined(cls.profile,cls.raw)
        cls.review=json.loads(Path('config/extraction/genkai-116-join.json').read_bytes())
        cls.old,=[o for o in json.loads(ARCHIVE.read_bytes()) if o['id']==cls.review['previous_id']]

    def test_nonadjacent_or_unconfirmed(self):
        for pair in ([self.raw[0]]*2,[{'page':114},self.raw[0]]):
            with self.assertRaises(ValueError):
                prepare_joined(self.profile,pair)

    def test_exact_source_offsets(self):
        window,=windows(self.pages,200,12)
        pages={p['id']:p for p in self.pages}
        text=window['text']
        start=text.index('天然')
        result=source_spans(start,len(text),window,pages)
        self.assertEqual([(s['page'],s['char_start'],s['char_end']) for s in result],[(115,11,26),(116,0,12)])
        self.assertEqual(''.join(s['raw_text'] for s in result),text[start:])
        entry=dict(start=0,end=len(text),raw_text=text,source_segments=source_spans(0,len(text),window,pages),fields={})
        for key,values in self.pages[0]['lineage']['expected_fields'].items():
            for v in values:
                lo=text.index(v)
                entry['fields'].setdefault(key,[]).append(dict(text=v,source_segments=source_spans(lo,lo+len(v),window,pages)))
        check_joined(entry,self.pages)
        entry['fields']['definition'][0]['source_segments'].pop()
        with self.assertRaisesRegex(ValueError,'quote_mismatch'):
            check_joined(entry,self.pages)

    def test_legacy_quote_has_no_unaccounted_boxes(self):
        verify_legacy(self.old,self.pages,self.review)
        old=deepcopy(self.old)
        old['senses'][0]['citations'].pop()
        with self.assertRaisesRegex(ValueError,'Changed previous'):
            verify_legacy(old,self.pages,self.review)
        with self.assertRaisesRegex(ValueError,'citation mismatch'):
            verify_legacy(old,self.pages,dict(self.review,previous_sha256=digest(canonical(old))))
        with self.assertRaises(ValueError):
            verify_legacy(self.old,self.pages,dict(self.review,following_boxes=[3,4,5]))

    @unittest.skipUnless(ARCHIVE.with_name('117-before.json').is_file(), 'needs 117 snapshot')
    def test_unindexed_donor_excludes_only_inspected_ruby(self):
        _, pages = prepare_joined(self.profile, source_pages(self.profile,[116,117]))
        audit = json.loads(Path('config/extraction/genkai-117-join.json').read_bytes())
        old, = [r for r in json.loads(ARCHIVE.with_name('117-before.json').read_bytes())
                if r['id']==audit['previous_id']]
        verify_legacy(old,pages,audit)
        for change in [dict(redirect_unindexed=False), dict(additional_ruby=[]),
                       dict(additional_ruby=[dict(audit['additional_ruby'][0],box=2)])]:
            with self.assertRaises(ValueError):
                verify_legacy(old,pages,{**audit,**change})


@unittest.skipUnless(ARCHIVE.with_name('120-before.json').is_file(), 'needs Genkai 119/120 snapshot')
class NumberedContinuation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        profile = load_profile('genkai')
        _, cls.pages = prepare_joined(profile, source_pages(profile, [119, 120]))
        cls.audit = json.loads(Path('config/extraction/genkai-120-join.json').read_bytes())
        cls.old, = [r for r in json.loads(ARCHIVE.with_name('120-before.json').read_bytes())
                    if r['id'] == cls.audit['previous_id']]

    def test_different_sources_for_each_definition(self):
        window, = windows(self.pages, 300, 12)
        pages = {p['id']:p for p in self.pages}
        text = window['text']
        first, second = self.pages[0]['lineage']['expected_fields']['definition']
        self.assertTrue(text.endswith('(一)'+first+'(二)'+second))
        for definition, expected in [(first, [119,120]), (second, [120])]:
            start = text.index(definition)
            spans = source_spans(start,start+len(definition),window,pages)
            self.assertEqual([s['page'] for s in spans], expected)
            self.assertEqual(''.join(s['raw_text'] for s in spans), definition)

    def test_numbering_cannot_move_or_create_text(self):
        from kokusho_etl.langextract.genkai_continuation import READINGS, numbered_parts
        review = json.loads(READINGS.read_bytes())['120']
        audit = review['numbered']
        before, initial = audit['first_fragment'].split('(一)')
        for changes in [dict(completion=audit['completion'][:-1]), dict(later_senses=[]),
                        dict(first_fragment=audit['first_fragment'].replace('(一)','(二)')),
                        dict(later_senses=[audit['later_senses'][0]+'〓'])]:
            with self.assertRaises(ValueError):
                numbered_parts(before+initial, [initial], dict(review, numbered={**audit, **changes}))

    def test_validate_second_copy_and_protect_drafts(self):
        verify_legacy(self.old,self.pages,self.audit)
        for change in ('citation','draft'):
            old = deepcopy(self.old)
            if change == 'citation':
                old['senses'][1]['citations'].pop()
            else:
                old['senses'][1]['definition_modern'] = '牛黄の別名。'
            with self.assertRaises(ValueError):
                verify_legacy(old,self.pages,dict(self.audit,previous_sha256=digest(canonical(old))))
        with self.assertRaises(ValueError):
            verify_legacy(self.old,self.pages,dict(self.audit,previous_sense_count=1))


@unittest.skipUnless(ARCHIVE.with_name('126-before.json').is_file(), 'needs Genkai 125/126 scans')
class TruncatedNumberedEntry(unittest.TestCase):
    def test_only_final_sense_extends_and_both_legacy_citations_must_match(self):
        profile=load_profile('genkai')
        _,pages=prepare_joined(profile,source_pages(profile,[125,126]))
        audit=json.loads(Path('config/extraction/genkai-126-join.json').read_bytes())
        old,=[r for r in json.loads(ARCHIVE.with_name('125-before.json').read_bytes())
              if r['id']==audit['previous_id']]
        self.assertEqual(pages[0]['lineage']['expected_fields']['definition'],
                         ['親シマズ。オロソカニナス。','親シムヲ好マズ。忌ミキラフ。ツレナクスル。ウトンズ。'])
        verify_legacy(old,pages,audit)
        for i in range(2):
            changed=deepcopy(old)
            changed['senses'][i]['citations'].pop()
            with self.assertRaisesRegex(ValueError,'citation mismatch'):
                verify_legacy(changed,pages,dict(audit,previous_sha256=digest(canonical(changed))))


@unittest.skipUnless(ARCHIVE.with_name('125-before.json').is_file(), 'needs Genkai 124/125 scans')
class TruncatedWithMargin(unittest.TestCase):
    def test_verify_running_title_before_extending_definition(self):
        profile=load_profile('genkai')
        _,pages=prepare_joined(profile,source_pages(profile,[124,125]))
        audit=json.loads(Path('config/extraction/genkai-125-join.json').read_bytes())
        old,=[r for r in json.loads(ARCHIVE.with_name('124-before.json').read_bytes())
              if r['id']==audit['previous_id']]
        self.assertTrue(old['original_text'].endswith('うつま'))
        self.assertEqual(''.join(p['raw_text'] for p in pages),'うづま-る(自動・規・一)【埋】うづもるニ同ジ。')
        verify_legacy(old,pages,audit)
        proof,=audit['trailing_margin']
        for update in [dict(trailing_margin=[]),dict(trailing_margin=[dict(proof,quote='うづま')]),
                       dict(trailing_margin=[dict(proof,xyxy=[0,0,0,0])]),dict(margin=[246]),
                       dict(margin=[],trailing_margin=[])]:
            with self.subTest(update=update), self.assertRaises(ValueError):
                verify_legacy(old,pages,{**audit,**update})


@unittest.skipUnless(ARCHIVE.with_name('120-before.json').is_file(), 'needs Genkai 120/121 snapshot')
class TruncatedContinuation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        profile = load_profile('genkai')
        _, cls.pages = prepare_joined(profile, source_pages(profile, [120,121]))
        cls.audit = json.loads(Path('config/extraction/genkai-121-join.json').read_bytes())
        cls.old, = [r for r in json.loads(ARCHIVE.with_name('120-before.json').read_bytes())
                    if r['id'] == cls.audit['previous_id']]

    def test_missing_tail_requires_both_image_fragments(self):
        verify_legacy(self.old,self.pages,self.audit)
        opening, tail = self.pages
        self.assertEqual(opening['lineage']['expected_fields']['reading'], ['うす-の-き'])
        self.assertTrue(opening['raw_text'].endswith('葉ハ卵'))
        self.assertTrue(tail['raw_text'].startswith('圓ニテ'))
        self.assertTrue(tail['raw_text'].endswith('ウスノミ。'))
        self.assertNotIn('うすのみ(名)',tail['raw_text'])
        unsigned = dict(self.audit)
        del unsigned['missing_tail']
        with self.assertRaisesRegex(ValueError,'citation mismatch'):
            verify_legacy(self.old,self.pages,unsigned)
        for update in (dict(missing_tail=dict(self.audit['missing_tail'],page=122)),
                       dict(missing_tail=dict(self.audit['missing_tail'],sha256='')),
                       dict(following_boxes=[7]),dict(additional_ruby=[{'box':2}])):
            with self.assertRaises(ValueError):
                verify_legacy(self.old,self.pages,{**self.audit,**update})

    def test_changed_legacy_text_even_if_repinned(self):
        old = dict(self.old,original_text=self.old['original_text'][:-1])
        with self.assertRaisesRegex(ValueError,'extension'):
            verify_legacy(old,self.pages,dict(self.audit,previous_sha256=digest(canonical(old))))

    def test_dividers_cannot_supply_a_reading(self):
        from kokusho_etl.langextract.genkai_continuation import opening_reading, READINGS
        review = json.loads(READINGS.read_bytes())['121']
        for altered in ['うす-の-ぎ','うす--のき','うすのき','うす-の-き-']:
            invalid = dict(review,reading_dividers=dict(review['reading_dividers'],printed=altered))
            with self.assertRaisesRegex(ValueError,'Changed kana'):
                opening_reading(self.old['original_text'],dict(reading=['うすのき']),invalid)


class UnlinkedContinuation(unittest.TestCase):
    @unittest.skipUnless(Path('data/processed/genkai-992954/106-before.json').is_file(),'needs 106 snapshot')
    def test_annotation_and_senses_on_different_scans(self):
        from kokusho_etl.langextract.recovery import window_profile
        profile=load_profile('genkai')
        raw=source_pages(profile,[106,107])
        active,pages=prepare_joined(profile,raw)
        effective=window_profile(dict(profile=active),dict(text=''.join(p['raw_text'] for p in pages)))
        self.assertEqual(active['version'],'genkai-joined-106-107-5')
        self.assertIn('reading',effective['required_fields'])
        self.assertIn('いや',effective['examples'][0]['text'])
        fields=pages[0]['lineage']['expected_fields']
        self.assertEqual(fields['annotations'],['〔心、痛ハシノ轉〕'])
        self.assertEqual('(二)'.join(fields['definition']),pages[1]['raw_text'])
        audit=json.loads(Path('config/extraction/genkai-107-join.json').read_bytes())
        old,=[r for r in json.loads(Path('data/processed/genkai-992954/106-before.json').read_bytes())
              if r['id']==audit['previous_id']]
        verify_legacy(old,pages,audit)
        for ruby in [[],[dict(audit['opening_ruby'][0],quote='イタ')]]:
            with self.assertRaises(ValueError):
                verify_legacy(old,pages,dict(audit,opening_ruby=ruby))
        with self.assertRaisesRegex(ValueError,'Unknown continuation profile'):
            prepare_joined(profile,raw,version='genkai-joined-106-107-6')

    def test_unlinked_ichikura_requires_exact_index_and_unoccupied_target(self):
        from kokusho_etl.langextract.genkai_continuation import check_empty_index
        audit=json.loads(Path('config/extraction/genkai-102-join.json').read_bytes())
        ref=json.loads(Path('docs/evidence/genkai-102-section.json').read_bytes())['continuation']
        target=dict(id=audit['index_only_id'],headword_index=dict(definition_status='unlinked'),senses=[])
        check_empty_index(target,ref,audit)
        for change in [dict(senses=[{}]),dict(id=''),dict(headword_index=dict(definition_status='linked_ocr'))]:
            with self.assertRaises(ValueError):
                check_empty_index({**target,**change},ref,audit)
        for change in [dict(boxes=audit['boxes'][:1]),dict(redirect_unindexed=True),dict(previous_id=target['id'])]:
            with self.assertRaises(ValueError):
                check_empty_index(target,ref,{**audit,**change})
