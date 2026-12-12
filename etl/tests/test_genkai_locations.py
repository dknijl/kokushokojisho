from copy import deepcopy
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.genkai_review_tiers import preview, regions
from kokusho_etl.storage import digest
from kokusho_etl.langextract.genkai_binding import physical
from kokusho_etl.langextract.image_page import SECTIONS
from kokusho_etl.langextract.recovery import same_image_input
from scripts.genkai_locations import align, tier, locate, outer_column


class LocationTests(unittest.TestCase):
    def test_mixed_kana_noun_does_not_anchor_the_shorter_prefix(self):
        # Genkai 137. OCR gives どん for ごん in 閻浮提金.
        entries=[dict(reading='エンブダ',headwords=['閻浮提'],part_of_speech='名'),
                 dict(reading='エンブダごん',headwords=['閻浮提金'],part_of_speech='名')]
        gold=dict(key='エンブダどん',text='エンブ·ダーどん(名)閣浮提金')
        self.assertEqual(list(align(entries,[gold])),[(None,'missing'),(gold,'approximate')])
        short=dict(key='エンブダ',text='エンブ-ダ(名)閻浮提')
        self.assertEqual(list(align(entries,[short,gold])),[(short,'literal'),(gold,'approximate')])

    def test_short_last_column_requires_three_aligned_tiers(self):
        starts=[367,1233,2074]
        # Genkai 135, left leaf. The running head and the repeated OCR
        # of 地楡 must not count as additional tiers.
        body=[[0,4,687,368,740,499], [4,11,698,1273,753,1468],
              [11,19,703,2086,759,2328]]
        margin=[[19,27,594,402,644,672], [27,28,600,1247,656,1357],
                [28,31,613,2104,661,2211]]
        self.assertEqual(outer_column(margin+body,starts,784,-1),725.5)
        for remove in range(3):
            rest=body[:remove]+body[remove+1:]
            self.assertEqual(outer_column(margin+rest*2,starts,784,-1),784)
        self.assertEqual(outer_column(body,starts,784,1),784)

    def test_damaged_ryo_heading_does_not_claim_the_preceding_noun(self):
        short=dict(reading='うまれ',headwords=['生'],part_of_speech='名')
        long=dict(reading='うまれう',headwords=['右馬寮'],part_of_speech='名')
        ocr=dict(key='うままれら',text='うままれら〓右馬〓うまのつかさヲ見ヨ。')
        self.assertEqual(list(align([short,long],[ocr])),[(None,'missing'),(ocr,'approximate')])
        for text in ['うままれら〓右〓〓','うままれら〓本文右馬〓','うままれら〓右馬屋']:
            self.assertEqual(list(align([long],[dict(ocr,text=text)])),[(None,'missing')])

    def test_kanji_in_note_cannot_break_a_homonym_tie(self):
        rows=[dict(reading='うろこ',headwords=[h],part_of_speech='名') for h in ('鱗','うろこ')]
        kana=dict(key='うろお',text='うろお名〔鱗ノ義、狀似タレバイフ〕頭垢。')
        self.assertEqual(list(align(rows,[kana])),[(None,'ambiguous')]*2)
        framed=dict(key='うろこ',text='うろこ(名)鱗〔いろこノ轉〕')
        self.assertEqual(list(align(rows,[framed,kana])),[(framed,'literal'),(kana,'approximate')])

    def test_broken_divider_requires_the_complete_heading_before_noun_marker(self):
        entry = dict(reading='うちのくらのつかさ',headwords=['うちのくらのつかさ'],part_of_speech='名')
        ocr = dict(key='うちのくら',text='{うちの-くら」のつかさ名內藏寮ニ同ジ。')
        self.assertEqual(list(align([entry],[ocr])),[(ocr,'approximate')])
        for bad in ['「うちのくら」のつかさ名','うちのくら」のつかさ動','うちのくら」のつかさの名']:
            self.assertEqual(list(align([entry],[dict(ocr,text=bad)])),[(None,'missing')])

    def test_voiced_compound_after_explicit_divider(self):
        entries = [dict(reading='うすべ',headwords=['うすべ'],part_of_speech='名'),
                   dict(reading='うすべどり',headwords=['臼邊鳥'],part_of_speech='名')]
        c = dict(key='うすべとり',text='{うすべ-とり〓百邊島にはとりニ同ジ。')
        self.assertEqual(list(align(entries,[c])),[(None,'missing'), (c,'approximate')])
        short = dict(key='うすべ',text='うすべ(名)おすめどりニ同ジ。')
        self.assertEqual(list(align(entries,[short,c])),[(short,'literal'), (c,'approximate')])

    def test_kana_in_pos_is_not_part_of_a_shorter_lemma(self):
        entries = [dict(reading='うしろ',headwords=['後'],part_of_speech='名'),
                   dict(reading='うしろあし',headwords=['後足'],part_of_speech='名')]
        ocr = dict(key='うしろあしイン',text='うしろあし(イン)後從足ヲ後ニシテ逃ゲムトスルコト。')
        self.assertEqual(list(align(entries,[ocr])),[(None,'missing'), (ocr,'literal')])
        self.assertEqual(ocr['key'],'うしろあしイン')

    def test_preview_keeps_excluded_margin_and_duplicate_boxes(self):
        # Small coordinate fixture with one duplicated region and a margin.
        leaves=[[100,200,0,30,60,90,0,0],[0,100,0,30,60,90,0,0]]
        lines=[[i,i+1,x,y,x+5,y+5] for i,(x,y) in enumerate(
            [(120,5),(120,35),(120,65),(20,5),(20,35),(20,65),(210,10),(120,5)])]
        raw=dict(id='ocr',page=119,raw_text='うけとるうし柱う',input_sha256='original',line_regions=lines)
        saved=deepcopy(raw)
        with TemporaryDirectory() as tmp:
            folder=Path(tmp)
            (folder/'119.jpg').write_bytes(b'page')
            ordered=preview(raw,folder,leaves)
            with self.assertRaisesRegex(ValueError,'source changed'):
                preview(raw,folder,leaves,dict(ocr_sha256='stale',changes=[]))
        self.assertEqual(raw,saved)
        self.assertEqual(ordered['raw_text'],'う\nけ\nと\nる\nう\nし')
        header,*rows=regions(ordered)
        self.assertEqual(json.loads(header),dict(page=119,image_sha256=digest(b'page'),
            ocr_sha256='original',section_boxes=8,leaves=leaves,excluded=[6]))
        self.assertEqual(sorted(int(r.split()[2]) for r in rows),list(range(8)))
        self.assertEqual(rows[-1],'outside - 6 210 10 215 15 柱')

    def test_noun_he_is_a_location_hint_only(self):
        entry=dict(reading='いへ',headwords=['家'],part_of_speech='名')
        ocr=dict(key='いヘ',text='いヘ(名) 刻(一)人ノ住ムニ作レル建物。')
        self.assertEqual(list(align([entry],[ocr])),[(ocr,'approximate')])
        exact=dict(key='いへ',text='いへ(名)家')
        self.assertEqual(list(align([entry],[ocr,exact])),[(exact,'literal')])
        for text in ['いヘ','いヘ(副)','いヘがら(名)']:
            self.assertEqual(list(align([entry],[dict(ocr,text=text)])),[(None,'missing')])

    def test_noun_marker_closes_corrupt_kana_heading(self):
        # Genkai 108, left leaf middle tier, consecutive OCR boxes 294–299.
        entries=[dict(reading=k,headwords=[k],part_of_speech='名')
                 for k in ('いねこき','いねつきこまろ')]
        short=dict(key='いねよいき',text='いねよいき(名)いなあと二同ジ。')
        long=dict(key='いねつきよいまろ',text='{いね-つきよいまろ(名)きりぎりすニ同ジ。')
        self.assertEqual(list(align(entries,[short,long])),
                         [(short,'approximate'),(long,'approximate')])
        self.assertEqual(list(align(entries,[long])),[(None,'missing'),(long,'approximate')])

    def test_prefix_with_damaged_noun_marker(self):
        entries=[dict(reading=k,headwords=[h],part_of_speech='名') for k,h in
                 [('いばら','薔薇'),('いばらしやうび','いばらしやうび')]]
        candidate=dict(key='いばらちやうび',text='いばら-ちやうび(行)薔薇ニ同ジ。')
        self.assertEqual(list(align(entries,[candidate])),[(None,'missing'),(candidate,'approximate')])

    def test_adverb_does_not_take_the_adjectives_inflection_column(self):
        entries=[dict(reading=k,headwords=[k],part_of_speech=pos) for k,pos in
                 [('いとど','名'),('いとど','副'),('いとどし','形・二')]]
        noun=dict(key='いとど',text='いとど(4)蟋蟀ニ同シ。')
        adjective=dict(key='いとどレシキシケレシクシク',
                       text='{いとど·レ·シキ·シケレ·シク·シク(形.二)彌甚ダシ。')
        self.assertEqual(list(align(entries,[noun,adjective])),
                         [(None,'ambiguous'),(None,'ambiguous'),(adjective,'approximate')])
        identified=dict(noun,text='いとど(名)蟋蟀ニ同ジ。')
        self.assertEqual(list(align(entries,[identified,adjective])),
                         [(identified,'literal'),(None,'missing'),(adjective,'approximate')])

    def test_adjacent_kana_prefix_does_not_steal_the_next_head(self):
        # Genkai 105, right leaf lower tier. 52, is the OCR for いつて.
        entries=[dict(key=str(n),reading=k,headwords=[h],row={'底本所在':'0070c'})
                 for n,(k,h) in enumerate([('いつて','一手'),('いつてう','一朝')])]
        lines=[('52,',3873,2099,3929,2222),('名',3878,2226,3926,2290),
               ('一手',3868,2293,3926,2405),('いつてう(名)一朝',3804,2099,3860,2437)]
        def page(parts):
            text=''
            boxes=[]
            for value,*coords in parts:
                boxes.append([len(text),len(text)+len(value),*coords])
                text+=value
            return dict(raw_text=text,line_regions=boxes)
        leaves=[[2550,4290,378,1223,2068,2900,0.010,-0.003],
                [629,2380,415,1262,2105,2945,-0.009,0.012]]
        first,second=locate(page(lines),entries,leaves)
        self.assertEqual((first['box'],first['status']),(0,'approximate'))
        self.assertEqual((second['box'],second['status']),(3,'literal'))
        first,second=locate(page(lines[-1:]),entries,leaves)
        self.assertEqual(first['status'],'missing')
        self.assertEqual(second['quote'],'いつてう(名)一朝')

    def test_damaged_compound_with_shared_kanji_prefix(self):
        for prefix,word,pos,short,long,key,text in [
            ('いもせ','いもせどり','名','妹脊','妹脊鳥','いもせとり','{いもせ-とり(45)妹脊鳥ほととぎすノ異名。'),
            ('いや','いやいとこ','接頭','彌','彌從弟','いやいとまイラ','いやいとま(イラ)彌從弟父ノいとおノ子'),
        ]:
            entries=[dict(reading=prefix,headwords=[short],part_of_speech=pos),
                     dict(reading=word,headwords=[long],part_of_speech='名')]
            candidate=dict(key=key,text=text)
            self.assertEqual(list(align(entries,[candidate])),[(None,'missing'),(candidate,'approximate')])

    def test_ambiguous_alignment_is_not_forced(self):
        entry={'reading':'いちご','headwords':['一期']}
        candidate={'key':'いちご','text':'いちご(名)一期'}
        self.assertEqual(list(align([entry],[candidate,candidate])),[(None,'ambiguous')])
        self.assertEqual(list(align([entry,entry],[candidate])),[(None,'ambiguous')]*2)
        self.assertEqual(list(align([entry,entry],[candidate,candidate])),[(candidate,'literal')]*2)
        self.assertEqual(list(align([entry],[])),[(None,'missing')])
        self.assertEqual(list(align([entry],[dict(key='い',text='い') ])),[(None,'missing')])

    def test_duplicated_folio_is_edition_specific(self):
        row={'底本所在':'0634a','底本画像':'https://dl.ndl.go.jp/pid/992954/1/392'}
        original=dict(key='GENKAI:023603',page=392,row=row)
        corrected=physical(original)
        self.assertEqual((corrected['page'],tier(corrected)),(396,3))
        self.assertEqual((original['page'],tier(original)),(392,0))
        self.assertEqual(physical(dict(original,key='GENKAI:023271'))['page'],392)
        with self.assertRaises(ValueError):
            physical(dict(original,page=395))

    def test_shift_only_side_boxes_never_text_or_holds(self):
        data=json.loads(SECTIONS['992954',102][0].read_bytes())
        prior,=data['prior_sections'].values()
        self.assertEqual(data['passages'],prior['passages'])
        self.assertEqual(data['leading_fragment']['index_id'],'GENKAI:002329')
        self.assertEqual(data['leading_fragment']['text'],'處')
        self.assertEqual(data['leading_fragment']['end'],data['groups'][0][0]['ranges'][0][0])
        self.assertEqual(len(data['boundary_changes']),7)
        def page(section):
            slots=[dict(quote=s['quote'],hold=s['hold'],fields=s['fields'],ocr_ranges=s['ranges'],xyxy=s['xyxy'])
                   for group in section['groups'] for s in group]
            return dict(lineage=dict(slots=slots),line_regions=[],raw_text=''.join(section['passages']))
        parent=dict(profile=prior['profile'],pages=[page(prior)])
        current=page(data)
        self.assertTrue(same_image_input(parent,data['profile'],[current]))
        self.assertFalse(same_image_input(parent,dict(data['profile'],prompt='changed'),[current]))
        for field in ('hold','quote','fields'):
            changed=deepcopy(current)
            changed['lineage']['slots'][0][field]='changed'
            self.assertFalse(same_image_input(parent,data['profile'],[changed]))
