"""Import identity/conflict contracts; these are not model accuracy tests."""
import copy
import unittest
from kokusho_etl.langextract.importer import evidence_record, separate_conflicts


def entry(start=10):
    # The exact 出座 excerpt is from config/extraction/jirin.json (863016/50).
    text = 'いで-まし[出座](名)天皇のみゆき。'
    def span(a, b):
        return {'source_id': '863016', 'page': 50, 'page_id': '863016_50',
                'char_start': start+a, 'char_end': start+b, 'raw_text': text[a:b],
                'source_url': 'https://dl.ndl.go.jp/pid/863016/1/50',
                'iiif_canvas_id': 'https://dl.ndl.go.jp/api/iiif/863016/canvas/50',
                'image_region': None, 'volume': '1907'}
    fields = {}
    for name, value in [('headword', '出座'), ('reading', 'いで-まし'), ('definition', '天皇のみゆき。')]:
        a = text.index(value); b = a+len(value)
        fields[name] = [{'text': value, 'start': a, 'end': b, 'source_segments': [span(a, b)]}]
    return {'raw_text': text, 'start': 0, 'end': len(text),
            'fields': fields, 'source_segments': [span(0, len(text))]}


class ImportIdentityTests(unittest.TestCase):
    def test_physical_slots_across_transcription_revisions(self):
        def slot(page,start,end,region,boxes):
            span={'source_id':'3438234','page':3,'page_id':page,'image_region':region,
                  'char_start':start,'char_end':end}
            return dict(source_entry_key=page,record_sha256=page,source_segments=[span],
                        image_reference=dict(ocr_sha256='ocr',image_sha256='image',ocr_boxes=boxes))
        waterfall=slot('old',112,119,[885,2125,302,430],[32,33,38,79,80,81])
        spring=slot('new',114,118,[885,2555,302,485],[31,28,39,40,66,67,70,71])
        self.assertEqual(separate_conflicts([spring],[waterfall]),([spring],[],[]))
        for changed in [dict(ocr_boxes=[]),dict(ocr_boxes=[32]),dict(image_sha256='different'),
                        dict(ocr_sha256='different')]:
            candidate=copy.deepcopy(spring)
            candidate['image_reference'].update(changed)
            self.assertTrue(separate_conflicts([candidate],[waterfall])[2])
        spring['source_segments'][0]['image_region'][1]-=1
        self.assertTrue(separate_conflicts([spring],[waterfall])[2])
        moved=slot('revised',130,137,[885,2125,302,430],[32,33,38,79,80,81])
        self.assertTrue(separate_conflicts([moved],[waterfall])[2])

    def test_window_offsets_do_not_change_entry_identity_or_evidence(self):
        value = entry(); shifted = copy.deepcopy(value)
        shifted['start'] += 200; shifted['end'] += 200
        for fields in shifted['fields'].values():
            for field in fields: field['start'] += 200; field['end'] += 200
        self.assertEqual(evidence_record(value), evidence_record(shifted))
        self.assertNotEqual(evidence_record(value)['source_entry_key'], evidence_record(entry(100))['source_entry_key'])

    def test_duplicate_evidence_is_not_inserted_again(self):
        value = evidence_record(entry())
        additions, unchanged, errors = separate_conflicts([value], [value])
        self.assertEqual(additions, [])
        self.assertEqual(unchanged, [value['source_entry_key']])
        self.assertEqual(errors, [])

    def test_changed_fields_and_shifted_head_are_quarantined_not_overwritten(self):
        prior = evidence_record(entry()); changed = entry()
        changed['fields']['definition'] = []
        current = evidence_record(changed)
        self.assertEqual(current['source_entry_key'], prior['source_entry_key'])
        self.assertNotEqual(current['record_sha256'], prior['record_sha256'])
        for value in (current, evidence_record(entry(11))):
            additions, unchanged, errors = separate_conflicts([value], [prior])
            self.assertFalse(additions or unchanged)
            self.assertEqual(errors[0]['reason'], 'existing_canonical_conflict')
            self.assertEqual(errors[0]['existing_keys'], [prior['source_entry_key']])

    def test_absent_fields_stay_empty_and_lists_keep_individual_evidence(self):
        value = entry(); value['fields']['definition'] = []; value['fields']['variants'] = []
        result = evidence_record(value)
        self.assertEqual(result['fields']['definition'], [])
        self.assertEqual(result['fields']['variants'], [])
        self.assertEqual(result['fields']['reading'][0]['text'], 'いで-まし')
        self.assertEqual(result['fields']['reading'][0]['source_segments'][0]['char_start'], 10)


if __name__ == '__main__': unittest.main()
