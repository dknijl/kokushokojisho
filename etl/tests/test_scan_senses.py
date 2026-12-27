from collections import Counter
from unittest import TestCase

from scripts.scan_senses import candidates, proposal, sense_roles, unique_alignment


class SenseTests(TestCase):
    def test_no_partial_or_ambiguous_excerpt(self):
        boxes = [Counter(['甲','甲乙']),Counter(['乙丙。','丙。'])]
        self.assertIsNone(unique_alignment('甲乙丙。',boxes))
        self.assertIsNone(unique_alignment('前文甲丙。',boxes))
        self.assertEqual(unique_alignment('甲丙。',boxes),('甲','丙。'))

    def test_multiple_columns_and_numbering(self):
        self.assertEqual(sense_roles(['（一）甲','乙。','（二）丙。']),['1','1','2'])
        for quotes in [['（一）甲。','（三）乙。'],['甲。「例」'],['甲。','（二）乙。'],['（一）甲。（二）乙。']]:
            self.assertIsNone(sense_roles(quotes))

    def test_complete_excerpt_preserves_spelling(self):
        item = dict(title='燒',reading='やき',page=1,boxes=[[1,n] for n in range(5)],
                    excerpt='やき（名）燒 火ニカケル。',reason='literal_body_or_sense_boundary')
        boxes = [Counter([s]) for s in ('やき','(名)','燒','火ニ','カケル。')]
        self.assertEqual(proposal(item,boxes)['quotes'], ('火ニ','カケル。'))
        self.assertIsNone(proposal(dict(item,title='焼'),boxes))
        self.assertIsNone(proposal(dict(item,reason='editorial_hold'),boxes))
        self.assertIsNone(proposal(dict(item,excerpt='カケル。'),boxes))
        self.assertEqual(candidates('〓',['read','燒','燒']),{'燒':2})
