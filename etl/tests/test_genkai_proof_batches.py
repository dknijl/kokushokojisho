import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts import genkai_proof_batches as proof


def task(key, a, b):
    return dict(key=key, index_spans=[dict(page=7, start=a, end=b)], body_spans=[])


class GenkaiProofTests(unittest.TestCase):
    def setUp(self):
        self.old = {'9': [None, '字', 'じ', 'legacy',
                          [[7, 60, 65, 'abcde', [[1, 2, 3, 4], 'url', None], None], [7, 65, 66, 'f', [[1, 2, 3, 4], 'url', None], None]]]}
        self.tasks = [task('a', 60, 65), task('b', 65, 66), task('c', 66, 67)]
        self.rows = {t['key']: dict(parts=[dict(page=7, char_start=s['start'], char_end=s['end'],
                                                raw_text=text, image_region=[1, 2, 3, 4], source_url='url', iiif_canvas_id='canvas')])
                     for t, text in zip(self.tasks, ['abcde', 'f', 'g']) for s in t['index_spans']}
        self.bindings = {'a': {(60, 65): 3}, 'b': {(65, 66): 4}}
        self.group = dict(keys=['a', 'b'], previous=[dict(id='9')])

    def classify(self):
        return proof.classify(self.group, self.old, self.rows, self.bindings)

    def test_half_open_ranges_and_block_boundary(self):
        edges = list(proof.overlaps(self.tasks, self.old))
        self.assertEqual([e[0] for e in edges], ['a', 'b'])
        routes = list(proof.legacy_routes({7: self.tasks}, edges))
        self.assertEqual([r['keys'] for r in routes], [['a', 'b'], ['c']])
        self.assertEqual(self.classify(), 'partition')
        self.assertEqual(self.group['old_boxes'], {'a': [[7, 3]], 'b': [[7, 4]]})

    def test_machine_ranges_exclude_self_and_connect_peers(self):
        self.old['8'] = ['a', '字', 'じ', 'machine', [[7, None, None, None, False, [[62, 67]]]]]
        edges = list(proof.overlaps(self.tasks, self.old))
        self.assertEqual({e[0] for e in edges if e[1] == '8'}, {'b', 'c'})
        group, = proof.legacy_routes({7: self.tasks}, edges)
        self.assertEqual(group['keys'], ['a', 'b', 'c'])
        self.assertEqual(group['action'], 'review_indexed_overlap')

    def test_incomplete_groups_and_duplicate_claims_are_held(self):
        self.bindings.pop('a')
        self.assertEqual(self.classify(), 'check_proof')
        self.bindings['a'] = {(60, 65): 3}
        self.rows['b']['parts'].extend(self.rows['a']['parts'])
        self.assertEqual(self.classify(), 'shared_box')

    def test_unmatched_and_protected_citations_are_held(self):
        self.old['9'][-1][0][3] = 'wrong'
        self.assertEqual(self.classify(), 'check_boundary')
        self.old['9'][-1][0][4] = False
        self.assertEqual(self.classify(), 'check_geometry')
        self.old['9'][3] = 'multiple'
        self.assertEqual(self.classify(), 'protected')
        self.group['previous'].append(dict(id='10'))
        self.assertEqual(self.classify(), 'multiple_owners')

    def test_duplicate_ocr_locations_do_not_bind(self):
        page = dict(line_regions=[[1, 2, 3, 4, 5, 6]] * 2)
        self.assertIsNone(proof.box_index(page)[1, 2])

    def test_receipt_binding(self):
        row = dict(page=7, key='k', receipt='7.json', receipt_ordinal=0, headword='字', reading='じ',
                   review='案', status='draft', receipt_sha256='r', image_sha256='i')
        record = dict(index=dict(index_id='k', page=7, reading='じ', heading='字'),
                      checked_excerpt='案', status='draft')
        live = [7, 'じ', '字', '1', []]

        def read(name):
            return 'r', dict(image_sha256='i', records=[record])

        self.assertTrue(proof.verified(row, live, read))
        for key, value in [('receipt_ordinal', -1), ('image_sha256', 'changed'), ('receipt_sha256', 'other'),
                           ('review', '別'), ('receipt', '../7.json')]:
            self.assertFalse(proof.verified(dict(row, **{key: value}), live, read))

    def test_draft_does_not_substitute_review_text(self):
        row = dict(headword='字', review='校正済み', status='draft', source_text='じ(名)字原文。', parts=[
            dict(raw_text='じ(名)字原'), dict(raw_text='文。')])
        self.assertEqual(proof.draft(row), dict(h=[[0, 'じ(名)字', 0, 5]], s=[[[0, '原', 5, 6], [1, '文。']]]))
        self.assertIsNone(proof.draft(dict(row, headword='別')))

    def test_truncated_snapshot(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'input'
            path.write_text(json.dumps(['old', '9', *self.old['9']]) + '\n')
            with self.assertRaises(ValueError):
                proof.snapshot(path)
