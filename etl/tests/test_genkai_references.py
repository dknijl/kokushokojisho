from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import unittest

from scripts.audit_genkai_references import audit,direct_pointer,check_proposal
from scripts.check_genkai_reference_lookup import compare


class GenkaiReferences(unittest.TestCase):
    def test_lookup_preserves_the_literal_reference(self):
        raw = Path('docs/evidence/genkai-references.json').read_bytes()
        refs = json.loads(raw)
        audit = json.loads(Path('docs/evidence/genkai-reference-lookups.json').read_bytes())
        self.assertEqual(audit['reference_sha256'], sha256(raw).hexdigest())
        self.assertEqual(audit['role'], 'kokusho_anon')
        self.assertFalse(audit['database_written'])
        self.assertEqual(audit['counts'], Counter(row['status'] for row in audit['rows']))
        self.assertEqual(len(audit['rows']), refs['counts']['missing'])
        misses = [r for r in refs['rows'] if r['status'] == 'missing']
        for before, after in zip(misses, audit['rows'], strict=True):
            for key in ('entry_id', 'index_id', 'quote', 'range', 'source', 'record_sha256'):
                self.assertEqual(after[key], before[key])
        row, = [r for r in audit['rows'] if r['index_id'] == 'GENKAI:030316']
        self.assertEqual(row['quote'], '勅任ノ條ヲ見ヨ。')
        target, = row['candidates']
        self.assertEqual((target['index_id'], target['headword']), ('GENKAI:024075', '敕任'))
        self.assertTrue(target['has_sense'])
        self.assertEqual(target['source'], 'https://dl.ndl.go.jp/pid/992954/1/402')

    def test_candidate_filter_preserves_ambiguity(self):
        data = json.loads(Path('docs/evidence/genkai-references.json').read_bytes())
        row = next(r for r in data['rows'] if r['term'] == '袵')
        report = json.loads(Path('docs/evidence/genkai-reference-lookups.json').read_bytes())
        matches = next(r for r in report['rows'] if r['term'] == '袵')['candidates']
        catalog = {m['index_id']: dict(page=int(m['source'].split('/')[-1])) for m in matches}
        ignored = [dict(matches[0], index_id=row['index_id']), dict(matches[0], form_type='inflected')]
        result, = compare([row], {'袵': ignored + matches}, catalog)
        self.assertEqual(result['status'], 'multiple')
        self.assertEqual(result['candidates'], matches)
        with self.assertRaises(ValueError):
            compare([row], {'袵': matches + matches}, catalog)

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
