from copy import deepcopy
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.genkai_review_tiers import preview, regions
from kokusho_etl.storage import digest
from kokusho_etl.langextract.genkai_binding import physical
from kokusho_etl.langextract.image_page import SECTIONS
from kokusho_etl.langextract.recovery import same_image_input, numbered_replay
from scripts.genkai_locations import align, tier, locate, outer_column
from scripts.render_genkai_review_context import plan_context


class LocationTests(unittest.TestCase):
    def test_review_context_follows_printed_columns_onto_next_spread(self):
        left, right = [30, 210, 0, 50, 100, 150, 0, 0], [280, 470, 0, 50, 100, 150, 0, 0]
        current = dict(iiif_canvas_id='current', raw_text='あ六指',
                       line_regions=[[0, 1, 330, 108, 350, 139], [1, 3, 55, 108, 75, 140]])
        successor = dict(iiif_canvas_id='next', raw_text='次欄',
                         line_regions=[[0, 1, 355, 10, 375, 40], [1, 2, 325, 10, 345, 40]])
        layout = {'spreads': {'572': [right, left], '573': [right, left]}}
        packet = dict(slot=1, g={'page': 572}, canvas='current',
                      boxes=[dict(box=1, a=1, b=3, rect=[55, 108, 75, 140], receipt=True, raw_text='六指')])

        windows, holds = plan_context([packet], {572: current, 573: successor}, layout, following=2)
        self.assertEqual(windows[572], [(packet, 5, [1])])
        self.assertEqual(windows[573], [(packet, 0, [0, 1])])
        self.assertEqual(holds, [])
        _, missing = plan_context([packet], {572: current}, layout, following=2)
        self.assertEqual(missing, [dict(slot=1, page=573, reason='next_original_missing')])
        packet['boxes'][0]['raw_text'] = '誤記'
        with self.assertRaisesRegex(ValueError, 'Different Genkai OCR span'):
            plan_context([packet], {572: current, 573: successor}, layout, following=2)

    def test_noki_uses_both_edges_of_the_printed_frame(self):
        entries = [dict(reading='のき', part_of_speech='名', headwords=list('軒檐簷宇')),
                   dict(reading='のぎ', part_of_speech='名', headwords=['芒'])]
        first = dict(key='のさ', text='のさ(名)軒校篤宇〔延木ノ意カ〕屋根ノ裾ノ、')
        second = dict(key='のきを', text='のきを〓 〔延木ノ意カ〕')
        self.assertEqual(list(align(entries, [first,second])),
                         [(first, 'approximate'), (None, 'missing')])
        for broken in ('軒校篤', '軒校篤土', '軒宇'):
            other = dict(first, text=first['text'].replace('軒校篤宇', broken))
            self.assertEqual(list(align(entries, [other,second]))[0][0], second)

    def test_particle_classification_beats_no_inside_examples(self):
        # 470, left upper tier. These short samples keep the provider
        # misreadings of the POS and the one-character kana columns.
        entries = [dict(reading='の', headwords=[head], part_of_speech=pos)
                   for head, pos in [('の', None), ('野','名'), ('箟','名'), ('の','辭'), ('之','辭')]]
        candidates = [dict(box=i, key=key, text=sample) for i,key,sample in [
            (309, 'の', 'の五十音圖、奈行第五ノ假名。'),
            (311, 'の', 'の名)、剛〔延ビタル意〕'),
            (314, 'のを', 'の(を)〓'),
            (316, 'のひ', 'のひ第一類ノ天爾波、上ニ名詞ヲ示ケテ'),
            (321, 'の', 'の鳴ク」行交フ人の、花ヲ手向クル」'),
            (323, 'の', 'の番之第一類ノ天爾波名詞ト名詞トノ關'),
            (332, 'の', 'の如き、ノ意ヲ示スモノ。'),
        ]]
        self.assertEqual([c['box'] for c, _ in align(entries, candidates)],
                         [309,311,314,316,323])

    def test_numbered_replay_preserves_prompt_and_entire_page(self):
        data=json.loads(SECTIONS['992954',271][0].read_bytes())
        old,=data['prior_profiles'].values()
        current=data['profile']
        pages=[dict(groups=data['groups'],passages=data['passages'])]
        parent=dict(profile=old,pages=pages)
        self.assertTrue(numbered_replay(parent,current,pages))
        self.assertFalse(numbered_replay(parent,dict(current,prompt='changed'),pages))
        self.assertFalse(numbered_replay(parent,dict(current,numbered_alignment=False),pages))
        changed=deepcopy(pages)
        changed[0]['groups'][0][0]['ranges'][0][0]+=1
        self.assertFalse(numbered_replay(parent,current,changed))

    def test_fish_heading_does_not_displace_kikori(self):
        entries=[dict(reading=k,part_of_speech='名',headwords=[h])
                 for k,h in [('きこり','樵'),('きこりうを','きこりうを')]]
        fish=dict(key='きおりうなそ',text='きおりうなそ鯛ニ似テ、交叉ノ條アリ、眼赤シマン',
                  heading_box='きおりうな')
        self.assertEqual(list(align(entries,[fish])),[(None,'missing'),(fish,'approximate')])
        woodcutter=dict(key='きこり',text='きこり(名)樵')
        self.assertEqual(list(align(entries,[woodcutter,fish])),
                         [(woodcutter,'literal'),(fish,'approximate')])

    def test_wind_does_not_displace_the_preceding_kasa_nouns(self):
        entries=[dict(reading=k,part_of_speech='名',headwords=[h])
                 for k,h in [('かさ','暈'),('かさ','瘡'),('かさ','嵩'),('かざ','風'),('かざ','氣')]]
        lines=[dict(key=k,text=t) for k,t in [
            ('かさイラ','かさ(イラ)〓〔笠ヲ負フガ如キ意〕'),
            ('かさ','かさ(名)〓〓〔〓ノ轉カ、重ナル義カ〕'),
            ('かさ','かさ(45)〓〔重ナル意〕'),
            ('かさ','かさ(名)風一風ノ轉、熟語ニノミ用ヰル。'),
            ('かざ','かざ(名) [[]ザザスノノカカ、風ノ轉カ]')]]
        self.assertEqual([c for c,_ in align(entries,lines)],lines)
        self.assertEqual(list(align(entries[3:4],lines[3:4])),[(lines[3],'approximate')])
        for body in ('風ノ條ヲ見ヨ','風一氣ノ轉','風ニ同ジ'):
            self.assertEqual(list(align(entries[3:4],[dict(key='かさ',text='かさ(名)'+body)])),
                             [(None,'missing')])

    def test_repeated_dakuten_loss_does_not_move_kakai_to_gagaimo(self):
        entries = [dict(reading=r, part_of_speech='名', headwords=[h]) for r,h in
                   [('かかい','加階'),('ががいも','ががいも')]]
        plant = dict(key='かかいも', text='かかいも(2)〔古言、かがみノ轉〕')
        self.assertEqual(list(align(entries,[plant])), [(None,'missing'),(plant,'approximate')])
        short = dict(key='かかい', text='かかい(名)加階')
        self.assertEqual(list(align(entries,[short])), [(short,'literal'),(None,'missing')])

    def test_ruby_does_not_hide_strength_compound_after_damaged_pos(self):
        entries = [dict(key=r, reading=r, part_of_speech='名', headwords=[h], row={'底本所在':'0172a'})
                   for r,h in [('がうり','毫釐'),('がうりき','強力')]]
        lines = [[0,5,3963,387,4022,547],[5,6,4023,387,4051,427],
                 [6,7,4011,782,4040,834],[7,11,3977,538,4022,611],[11,16,3961,612,4032,919]]
        page = dict(page=158, raw_text='がうていきゴコ(49)强力(一)', line_regions=lines)
        rows = list(locate(page,entries,[[2580,4292,358,1251,2077,2903,0,0]]))
        self.assertEqual([(r['status'],r.get('box')) for r in rows], [('missing',None),('approximate',0)])

    def test_noun_compound_after_corrupt_reading_beats_partial_kana(self):
        noun=dict(reading='かうぐ',part_of_speech='名',headwords=['香具'])
        unrelated=dict(key='かうざよ',text='かうざーよ')
        compound=dict(key='あつらく',text='あつらく(名)香具薰物、匂袋')
        self.assertEqual(list(align([noun],[unrelated,compound])),[(compound,'approximate')])
        reference=dict(compound,text='あつらく(名)香具ニ同ジ')
        self.assertEqual(list(align([noun],[reference])),[(None,'missing')])

    def test_damaged_particle_in_long_heading_does_not_steal_short_head(self):
        entries=[dict(reading=r,part_of_speech='名',headwords=[h]) for r,h in
                 [('かうべ','首'),('かうべをめぐらすうた','かうべをめぐらすうた')]]
        poem=dict(key='かうべなめぐらすうた',text='{かうべ-なめぐらす-うた(45旋頭歌ニ同ジ。')
        self.assertEqual(list(align(entries,[poem])),[(None,'missing'),(poem,'approximate')])

    def test_volume_opens_on_left_leaf_only(self):
        leaves=[[100,200,0,30,60,90,0,0]]
        lines=[[i,i+1,120,y,155,y+5] for i,y in enumerate([5,35,65])]
        page=dict(page=153,raw_text='かがき',input_sha256='ocr',line_regions=lines)
        entries=[dict(key=k,reading=k,headwords=[k],part_of_speech='名',
                      row={'底本所在':'0163'+t}) for k,t in zip('かがき','abc')]
        order=dict(single_leaf='left',ocr_sha256='ocr',changes=[])
        rows=list(locate(page,entries,leaves,order))
        self.assertEqual([(r['tier'],r['box']) for r in rows],[(0,0),(1,1),(2,2)])
        with self.assertRaisesRegex(ValueError,'different printed leaf'):
            list(locate(page,entries,leaves))
        with self.assertRaisesRegex(ValueError,'Left-only'):
            list(locate(page,entries,leaves+[[0,100,0,30,60,90,0,0]],order))

    def test_printed_right_leaf_with_blank_facing_page(self):
        leaves=[[100,200,0,30,60,90,0,0]]
        lines=[[i,i+1,120,y,155,y+5] for i,y in enumerate([5,35,65])]
        page=dict(id='ocr',page=151,raw_text='上中下',input_sha256='ocr',line_regions=lines)
        with TemporaryDirectory() as directory:
            folder=Path(directory)
            (folder/'151.jpg').write_bytes(b'fixture')
            self.assertEqual(preview(page,folder,leaves)['raw_text'],'上\n中\n下')
            with self.assertRaisesRegex(ValueError,'Missing OCR lines'):
                preview(dict(page,line_regions=lines[:-1]),folder,leaves)
            with self.assertRaisesRegex(ValueError,'Missing OCR lines'):
                preview(page,folder,leaves+[[0,100,0,30,60,90,0,0]])
            with self.assertRaisesRegex(ValueError,'printed leaves'):
                preview(page,folder,[])

    def test_damaged_pos_before_full_compound_excludes_homonyms(self):
        entries=[dict(reading='および',headwords=[h],part_of_speech=p)
                 for h,p in [('指','名'),('及','名'),('及','接')]]
        entries.append(dict(reading='およびごし',headwords=['及腰'],part_of_speech='名'))
        compound=dict(key='およびおしイ',text='および·おし(イ〓及腰立チナガラ')
        self.assertEqual(list(align(entries,[compound])),
                         [(None,'missing')]*3+[(compound,'approximate')])
        ref=dict(compound,text='および·おし(イ〓及腰ノ條ヲ見ヨ')
        self.assertNotEqual(list(align(entries,[ref]))[-1],(ref,'approximate'))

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

    def test_hihiko_ruby_does_not_belong_to_the_preceding_verb(self):
        data = json.loads(SECTIONS['992954', 511][0].read_bytes())
        prior, = data['prior_sections'].values()
        self.assertEqual(prior['passages'], data['passages'])
        shift, = data['boundary_changes']
        self.assertEqual((shift['key'], shift['old'], shift['new']), ('GENKAI:031299', 2615, 2614))
        evidence = json.loads(Path('docs/evidence/genkai-511-section.json').read_bytes())
        rows = {r['index_id']: r for r in evidence['rows']}
        verb, noun = rows['GENKAI:031298'], rows['GENKAI:031299']
        self.assertTrue(verb['transcription'].endswith('口比比久」'))
        self.assertIn('孫ノ條ヲ見ヨ', noun['transcription'])
        self.assertEqual(verb['boxes'][-1], 270)
        self.assertEqual(noun['boxes'][0], 271)
        self.assertTrue(set(verb['boxes']).isdisjoint(noun['boxes']))
        self.assertEqual(evidence['usage']['successful_requests'], 0)
        self.assertEqual(evidence['dialogue']['requests'], evidence['parents'][0]['usage']['successful_requests'])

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


class TierReviewTests(unittest.TestCase):
    def test_review_index_preserves_corrected_page_order_and_checks_pins(self):
        from kokusho_etl.langextract.corpus import load_profile
        from kokusho_etl.langextract.genkai_binding import load_catalog, review_entries

        profile = load_profile('genkai')
        try:
            entries = load_catalog(profile)['entries']
        except FileNotFoundError:
            self.skipTest('Requires the pinned NINJAL TSV')
        for n in (70, 392, 396, 556, 632):
            expected = [entry for entry in entries if entry['page'] == n]
            for entry in expected:
                del entry['raw_tsv'], entry['row']['_provenance']
            self.assertEqual(review_entries(profile, n), expected)
        with self.assertRaises(ValueError):
            review_entries(dict(profile, source_id='other'), 556)

    def test_session_reuses_one_snapshot_until_reload(self):
        from io import StringIO
        from unittest.mock import Mock, patch
        from scripts.genkai_review_tiers import session

        first, second = Mock(), Mock()
        for review in (first, second):
            review.ordered = dict(printed_layout=dict(leaves=[[]]))
        first.blocks.return_value = ['original']
        first.checks.report.return_value = 'flag'
        second.blocks.return_value = ['updated']
        load = Mock(side_effect=[first, second])
        commands = '0\ncheck 1\n5\nreload\nall\nquit\nreload\n'
        with patch('sys.stdin', StringIO(commands)), patch('sys.stdout', StringIO()) as out, \
                patch('sys.stderr', StringIO()):
            session(load)
        self.assertEqual(out.getvalue(), 'original\nflag\nupdated\n')
        first.blocks.assert_called_once_with(0)
        first.checks.report.assert_called_once_with(1)
        second.blocks.assert_called_once_with(None)
        self.assertEqual(load.call_count, 2)

    def test_native_checks_include_missing_lines_and_agreed_gaps_across_batches(self):
        from scripts.ocr_check import LIBRARY, LineChecks, levels

        if not LIBRARY.is_file():
            self.skipTest('Run make ocr-check for Lispect tests')
        pairs = [('甲', '甲'), ('甲。', '甲！'), ('甲乙丙丁戊', '甲乙丙丁己'),
                 ('甲乙丙丁', '甲乙丙戊'), ('〓', '〓'), ('字', '。'), ('字', None)]
        text, mapping, regions, readings = '', [], [], {}
        for i, (source, reading) in enumerate(pairs * 5):
            start = len(text)
            text += source
            if reading is not None:
                readings[start] = reading
            mapping.append(dict(start=start, end=len(text), tier=i // 7, ocr_boxes=[i]))
            regions.append([start, len(text), 1, 2, 3, 4])
        page = dict(page=556, raw_text=text, printed_layout=dict(mapping=mapping), line_regions=regions)
        checks = LineChecks(page, readings, {1: '甲。'})
        self.assertEqual(list(levels(checks.records)), list(range(7)) * 5)
        report = checks.report(0).splitlines()
        self.assertEqual([line.split()[0] for line in report[1:]],
                         ['missing', 'blank', 'gap', 'major', 'text', 'marks'])
        self.assertIn("tier=0 [1] boxes=1 xyxy=1,2,3,4 NDL='甲。' OCR='甲！' combined='甲。'", report[-1])
        self.assertIn('agree=1', report[0])
        checks.records[0] = 16
        with self.assertRaisesRegex(ValueError, 'status 2'):
            checks.report()
