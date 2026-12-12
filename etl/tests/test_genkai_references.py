import json
from pathlib import Path
import unittest

from scripts.audit_genkai_references import audit,direct_pointer,check_proposal


class GenkaiReferences(unittest.TestCase):
    def test_pointer_cannot_be_a_partial_explanation(self):
        self.assertEqual(direct_pointer('わにあしノ條ヲ見ヨ。'),'わにあし')
        self.assertEqual(direct_pointer('寢ヌ、ヲ見ヨ。'),'寢ヌ')
        for quote in ('其條ヲ見ヨ。','支干ノ名、其條ヲ見ヨ。','第一ノ位。(くらゐノ條ヲ見ヨ)','ヲ見ヨ。'):
            self.assertIsNone(direct_pointer(quote))

    def test_no_guessing_from_the_lookup_index(self):
        data=json.loads(Path('docs/evidence/genkai-references.json').read_bytes())
        rows={r['index_id']:r for r in data['rows']}
        self.assertEqual(rows['GENKAI:003925']['targets'],['GENKAI:019595','GENKAI:019596'])
        self.assertEqual(rows['GENKAI:004031']['targets'],['GENKAI:004100'])
        row=rows['GENKAI:004025']
        self.assertEqual(row['targets'],[])
        spec=row['pending_review']
        self.assertEqual(spec['original'],row['quote'])
        self.assertEqual(spec['proposed'],'さんごじゆなヲ見ヨ。')
        with self.assertRaisesRegex(ValueError,'no longer matches'):
            check_proposal(spec,row,{},spec['image_sha256'],{'さんごじゆな':{'wrong'}})

    @unittest.skipUnless(Path('data/processed/genkai-992954/124.jpg').is_file(),'requires local scans')
    def test_original_sources_and_hashes(self):
        expected=json.loads(Path('docs/evidence/genkai-references.json').read_bytes())
        self.assertEqual(audit(),expected)
