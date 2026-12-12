"""Check the two retained source fragments of the 興米 continuation."""
from copy import deepcopy
import json
from pathlib import Path
from unittest import TestCase, skipUnless

from kokusho_etl.genkai_drafts import append_continuation, image_drafts
from kokusho_etl.langextract.genkai_extension import binding, extend, verify_extension
from kokusho_etl.storage import canonical, digest


class ExtensionEvidence(TestCase):
    def setUp(self):
        self.receipt = json.loads(Path('docs/evidence/genkai-140-extension.json').read_bytes())
        self.key = self.receipt['index_id']
        first, last = self.receipt['citations']
        initial, = image_drafts(139)['entries'][self.key]['senses']
        self.senses = [dict(initial, page=139, source_id='992954', url=first['source_url'])]

    def test_one_sense_and_two_sources(self):
        sense, = append_continuation(self.senses,self.receipt,self.key)
        self.assertEqual(sense['original'], ''.join(c['quote'] for c in self.receipt['citations']))
        self.assertEqual(sense['continuation']['url'],'https://dl.ndl.go.jp/pid/992954/1/140')
        self.assertIn('あはおこし',sense['modern'])
        self.assertNotIn('あはおこし',self.senses[0]['modern'])

    def test_reject_shift_to_following_headword(self):
        self.receipt['citations'][1]['quote'] += 'おこす'
        with self.assertRaises(ValueError):
            append_continuation(self.senses,self.receipt,self.key)

    @skipUnless(Path('data/processed/langextract/040c45e55dfe0a4fb55ce4c81ea9002dfeffebe6840a634908c8c83c7855579b/plan.json').is_file(),
                'requires local 139–140 inference evidence')
    def test_reject_modified_opening_and_repeated_append(self):
        draft, pin, snapshot = binding(140)
        first, tail = self.receipt['citations']
        joined, = snapshot['records']
        machine = dict(run_id=pin['run_id'],record_sha256=pin['record_sha256'],
                       index_binding=dict(entry_id=self.key),raw_text=joined['image_reference']['parts'][0]['text'],
                       citations=[dict(ocr_ranges=joined['source_segments'][0]['ocr_ranges'])],
                       fields=[dict(name=k,values=[dict(text=first['quote'])] if k=='definition' else values)
                               for k,values in joined['fields'].items()])
        base = dict(id=pin['entry_id'],headword_index=dict(entry_id=self.key),publication_status='provisional',
                    machine_extraction=machine,senses=[dict(definition_original=first['quote'],citations=[first],
                    definition_modern=self.senses[0]['modern'],modernization_status='ai_draft',review_status='provisional')])
        draft = dict(draft, previous_detail_sha256=digest(canonical(base)))
        merged = extend(base,draft,pin,snapshot)
        self.assertEqual(merged['senses'][0]['citations'],[first,tail])
        self.assertEqual(merged['machine_extraction'],machine)
        self.assertEqual(len(base['senses'][0]['citations']),1)
        other = deepcopy(base)
        other['senses'][0]['review_status']='rejected'
        with self.assertRaises(ValueError):
            extend(other, draft, pin, snapshot)
        with self.assertRaises(ValueError):
            extend(merged, draft, pin, snapshot)
        self.assertIs(verify_extension(base),base)
