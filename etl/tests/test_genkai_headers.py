import unittest
from kokusho_etl.genkai_headers import match_headers, apply_drafts


class HeaderTests(unittest.TestCase):
    def setUp(self):
        self.text = '{きはみ(名)「極」極マル處。ハテ。ツマリ。'
        self.index = dict(key='GENKAI:009298', page=198, reading='きはみ', headwords=['極'], part_of_speech='名')
        self.old = dict(id='old', source_id='992954', headword='きはみ', reading='きはみ', page=198,
                        part_of_speech='名', senses=[{'definition_original':'「極」極マル處。ハテ。ツマリ。'}])

    def matches(self, text=None, entries=None, duplicate=False, frozen=None, corrupt=False):
        text = text or self.text
        quotes = [dict(page=198, start=i, end=j, quote=text[i:j]) for i,j in ((0,4),(4,len(text)))]
        if corrupt:
            quotes[1]['start'] += 1
        row = dict(self.old, citations=quotes)
        return match_headers(entries or [self.index], [row,dict(row,id='other')] if duplicate else [row],
                             frozen or {}, {198:text})

    def test_exact_source_header_and_single_definition(self):
        link = self.matches()[0]
        self.assertEqual(link['definition'], '極マル處。ハテ。ツマリ。')
        self.assertEqual(self.text[link['start']:link['end']], link['definition'])
        self.assertEqual(link['key'], self.index['key'])
        self.assertEqual(link['legacy_id'], 'old')

    def test_never_resolve_collisions_or_already_bound(self):
        self.assertFalse(self.matches(duplicate=True))
        self.assertFalse(self.matches(entries=[self.index,dict(self.index,key='another')]))
        self.assertFalse(self.matches(frozen={self.index['key']:'another'}))
        self.assertFalse(self.matches(frozen={'another':'old'}))

    def test_changed_or_duplicate_gloss_is_not_published(self):
        links = self.matches()
        draft = dict(key=links[0]['key'],head='極',definition=links[0]['definition'],modern='果て。')
        for bad in [dict(draft,head='端'),dict(draft,definition='変更。'),dict(draft,modern='')]:
            with self.assertRaises(ValueError):
                apply_drafts(links,[bad])
        with self.assertRaises(ValueError):
            apply_drafts(links,[draft,draft])

    def test_no_partial_pos_body_matches_or_mixed_entries(self):
        for text in ('きはみ(名詞)極ツマリ。','きはみ(名)果テ。極ツマリ。','きわみ(名)極ツマリ。',
                     'きはみ(名)極ツマリ。きは(名)際ハテ。', 'きはみ(名)極ツマリ', 'きはみ(名)極(一)ツマリ。'):
            with self.subTest(text=text):
                self.assertFalse(self.matches(text))
        self.assertFalse(self.matches(corrupt=True))
        self.old['senses'].append({'definition_original':'他。'})
        self.assertFalse(self.matches())
