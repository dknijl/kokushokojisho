"""Real OCR excerpt and index row; fixtures test binding, not model accuracy."""
import copy
import json
from pathlib import Path
import unittest
from kokusho_etl.langextract.genkai_binding import image_spellings, printed_headwords, record_match_key
from kokusho_etl.langextract.corpus import load_profile, source_spans
from kokusho_etl.langextract.grounding import validate_extraction
from kokusho_etl.langextract.importer import evidence_record
from kokusho_etl.langextract.publication import publication_plan, extracted_senses
from kokusho_etl.storage import digest


def fixture():
    profile = load_profile('genkai'); example = profile['examples'][0]
    text = '柱'*10 + example['text'] + '次の項目'
    page = {'id':'992954_97','source_id':'992954','page':97,'volume':'1-4',
            'raw_text':text,'input_sha256':digest(text.encode()),
            'source_url':example['source_url'],'iiif_canvas_id':'https://dl.ndl.go.jp/api/iiif/992954/canvas/97',
            'image_region':None,'source':{'external_id':'992954','title':'言海','edition_label':'第1–4冊',
            'rights':'PDM','rights_url':'https://creativecommons.org/publicdomain/mark/1.0/',
            'iiif_manifest_url':'https://dl.ndl.go.jp/api/iiif/992954/manifest.json'}}
    e = copy.deepcopy(example['extractions'][0]); e['char_interval']={'start_pos':10,'end_pos':10+len(example['text'])}
    grounded=validate_extraction(e,text)
    window={'segments':[{'page_id':page['id'],'start':0,'end':len(text)}]}
    for value in [grounded]+[v for values in grounded['fields'].values() for v in values]:
        value['source_segments']=source_spans(value['start'],value['end'],window,{page['id']:page})
    record=evidence_record(grounded)
    snapshot={'id':'a'*64,'pages':[page],'parameters':{'run_id':'b'*64,'profile':profile,
        'langextract_version':'1.7.2','settings':{'provider':'openai','model':'fixture-only'},'statistics':{'model_versions':[]}}}
    row={'整理番号':'1979','見出し語':'いけん','見出し語（漢字表記）':'異見','語種':'漢','品詞':'名','位相注記':'',
         '和ノ通用字・和漢通用字':'和漢用','漢ノ通用字':'','底本所在':'0054b',
         '底本画像':example['source_url'],'日国ID':'2002003607d6XSWernPz'}
    index={'key':'GENKAI:001979','page':97,'reading':'いけん','headwords':['異見'],'part_of_speech':'名','row':row,
           'raw_tsv':'retained TSV fixture row'}
    catalog={'version':'202510','sha256':'098b364e463e747ee18cfe7e6f98ab53188741591e957fc2b4f72c76e2c21baa','entries':[index]}
    base={'id':'80000097','headword':'異見','reading':'いけん','part_of_speech':'名','extraction_id':index['key'],
          'artifact_id':'c'*64,'publication_status':'source_index','original_text':'retained TSV fixture row',
          'forms':[{'text':'GENKAI:001979','type':'source_entry_id'},{'text':'いけん','type':'historical_kana'}],
          'senses':[],'examples':[],
          'headword_index':{'entry_id':index['key'],'version':'202510','fields':row,'definition_status':'unlinked',
            'citations':[{'source_id':'992954','page':97,'source_url':example['source_url'],
                          'evidence_kind':'published_headword_index','quote':'retained TSV fixture row'}]}}
    return record,snapshot,catalog,base


class GenkaiBindingTests(unittest.TestCase):
    def test_mami_distinguishes_two_radicals_without_rewriting_index_tokens(self):
        scan = '2fcdbdfd8ec7533850f5e6bb4e42eadf5073f974e77fbe60f1b98c94bc41070d'
        row = dict(key='GENKAI:034211', page=555, reading='まみ', part_of_speech='名',
                   headwords=['猯', '猯'])
        self.assertEqual(printed_headwords(row, scan), ['貒', '猯'])
        self.assertEqual(row['headwords'], ['猯', '猯'])
        for changed in [dict(reading='まむ'), dict(headwords=['猯']), dict(part_of_speech='動')]:
            with self.assertRaises(ValueError):
                printed_headwords({**row, **changed}, scan)

    def test_scan_specific_spellings_require_the_pinned_reading(self):
        for page, key, kana, indexed, printed in [
                (537, 'GENKAI:033096', 'ホウゴロウ', '鳳五郎', '鳳五郞'),
                (539, 'GENKAI:033220', 'ほこりだけ', '桙茸', '埃茸'),
                (540, 'GENKAI:033334', 'ポツタアス', '剝篤惡斯', '剝篤亞斯'),
                (544, 'GENKAI:033545', 'ほむら', '焔', '焰'),
                (544, 'GENKAI:033561', 'ほら', '寳螺', '寶螺'),
                (545, 'GENKAI:033613', 'まい', '毎', '每'),
                (545, 'GENKAI:033622', 'まいど', '毎度', '每度'),
                (545, 'GENKAI:033627', 'まいまい', '毎毎', '每每'),
                (549, 'GENKAI:033819', 'まさる', '増', '增'),
                (549, 'GENKAI:033822', 'まし', '増', '增'),
                (550, 'GENKAI:033913', 'またたび', '木天膠', '木天蓼'),
                (550, 'GENKAI:033925', 'まだれ', '摩垂', '麻垂'),
                (554, 'GENKAI:034142', 'まひびめ', '舞姫', '舞姬')]:
            scan = json.loads(Path(f'config/extraction/genkai-{page}-section.json').read_bytes())['profile']['image_sha256']
            row = dict(key=key, page=page, headwords=[indexed], reading=kana)
            self.assertEqual(printed_headwords(row, scan), [printed])
            self.assertEqual(printed_headwords(row, None), [indexed])
            with self.assertRaises(ValueError):
                printed_headwords(dict(row, reading=kana[:-1]), scan)
            with self.assertRaises(ValueError):
                printed_headwords(row, '0' * 64)

    def test_henreki_and_hemeguru_have_distinct_printed_spellings(self):
        scan = '4d97527cd94af49abd3f0ad896f33d3a1deea0868f112d5efef17a8fc5d5a0a4'
        for key, kana, indexed, printed in [
                ('GENKAI:033032', 'へんれき', '遍歴', '遍歷'),
                ('GENKAI:033034', 'へめぐる', '歴廻', '歷廻')]:
            row = dict(key=key, page=536, headwords=[indexed], reading=kana)
            self.assertEqual(printed_headwords(row, scan), [printed])
            self.assertEqual(row['headwords'], [indexed])
            with self.assertRaises(ValueError):
                printed_headwords(dict(row, reading='れき'), scan)
            with self.assertRaises(ValueError):
                printed_headwords(row, '0' * 64)

    def test_heagaru_keeps_the_index_spelling_and_requires_the_correct_scan(self):
        data = json.loads(Path('config/extraction/genkai-532-section.json').read_bytes())
        scan = data['profile']['image_sha256']
        row = dict(key='GENKAI:032730', page=532, headwords=['歴上'], reading='へあがる')
        self.assertEqual(printed_headwords(row, scan), ['歷上'])
        self.assertEqual(row['headwords'], ['歴上'])
        with self.assertRaises(ValueError):
            printed_headwords(row, '0' * 64)
        with self.assertRaises(ValueError):
            printed_headwords(dict(row, reading='れきじやう'), scan)

    def test_niganigashi_keeps_index_class_and_printed_inflections_separate(self):
        from kokusho_etl.langextract.genkai_binding import printed_pos
        data = json.loads(Path('config/extraction/genkai-457-section.json').read_bytes())
        scan = data['profile']['image_sha256']
        first = data['groups'][0][0]
        row = dict(key=first['index_id'], page=457, headwords=['苦苦'],
                   reading='にがにがし', part_of_speech='形・一')
        self.assertEqual(first['fields']['part_of_speech'], [printed_pos(row, scan)])
        self.assertEqual(printed_pos(row, scan), '形・二')
        self.assertEqual(printed_pos(row, None), '形・一')
        for change in (dict(reading='にくにくし'), dict(page=408), dict(headwords=['付付']),
                       dict(part_of_speech='名')):
            with self.assertRaises(ValueError):
                printed_pos(dict(row, **change), scan)
        with self.assertRaises(ValueError):
            printed_pos(row, '0' * 64)

    @unittest.skipUnless(Path('data/processed/genkai-992954/457-before.json').exists(), 'needs Genkai 457')
    def test_niki_header_source_requires_verified_separate_gloss(self):
        from kokusho_etl.langextract.genkai_binding import load_catalog, verified_header_owners
        from kokusho_etl.langextract.importer import prepare_import
        prior = json.loads(Path('data/processed/genkai-992954/457-before.json').read_bytes())
        report = json.loads(Path('docs/evidence/genkai-457-section.json').read_bytes())
        run = prepare_import(report['run_id'])
        page, = run['pages']
        key, legacy = 'GENKAI:027655', '176880858480980812'
        header, = [e for e in prior if e.get('headword_index', {}).get('entry_id') == key]
        index, = [e for e in load_catalog(load_profile('genkai'))['entries'] if e['key'] == key]
        record, = [r for r in run['records'] if r['fields']['headword'][0]['text'] == '二季']

        def owners(detail, candidate):
            return verified_header_owners(prior, {key: [detail]}, {key: index},
                                          {key: candidate}, {457: page})

        self.assertEqual(owners(header, record), {legacy: key})
        changed = copy.deepcopy(header)
        changed['senses'][0]['citations'][0]['span_start'] += 1
        self.assertFalse(owners(changed, record))
        changed = copy.deepcopy(header)
        changed['headword_index']['header_binding']['legacy_entry_id'] = '756381162509219178'
        self.assertFalse(owners(changed, record))
        changed = copy.deepcopy(record)
        changed['fields']['definition'][0]['text'] = '日記ニ同ジ。'
        self.assertFalse(owners(header, changed))

    def test_tsukidzukishi_class_is_specific_to_the_scanned_entry(self):
        from kokusho_etl.langextract.genkai_binding import printed_pos
        scan = '2fbee65298175a484b08279be12f62de7aa429d65e1be3a894908cd42919f263'
        row = dict(key='GENKAI:024350', page=408, headwords=['付付'],
                   reading='つきづきし', part_of_speech='形・一')
        self.assertEqual(printed_pos(row, scan), '形・二')
        self.assertEqual(printed_pos(row, None), '形・一')
        self.assertEqual(row['part_of_speech'], '形・一')
        self.assertEqual(printed_pos(dict(row, key='GENKAI:024355'), scan), '形・一')
        with self.assertRaises(ValueError):
            printed_pos(row, '0' * 64)
        for change in (dict(reading='つきなし'), dict(page=407), dict(headwords=['無付']),
                       dict(part_of_speech='名')):
            with self.assertRaises(ValueError):
                printed_pos(dict(row, **change), scan)

    def test_boukohyouka_preserves_index_and_printed_form_on_476(self):
        scan = 'c1974dbf249d04f232f34750da65ff387d94b5cfd21f0c5620b521a5481f8104'
        row = dict(page=476, key='GENKAI:029065', reading='ばうこひようか', headwords=['暴虎憑河'])
        self.assertEqual(printed_headwords(row, scan), ['暴虎馮河'])
        self.assertEqual(image_spellings(row, scan), ['暴虎憑河', '暴虎馮河'])
        self.assertEqual(printed_headwords(row, None), ['暴虎憑河'])
        for changed in [dict(reading='ばうこ'), dict(headwords=['憑河'])]:
            with self.assertRaises(ValueError):
                printed_headwords(dict(row, **changed), scan)
        with self.assertRaises(ValueError):
            printed_headwords(row, '0' * 64)

    def test_nochise_uses_the_printed_form_only_on_472(self):
        scan = 'e9ea69737745ca59c4a6b524852d1f9662142dff1df46207f5da10d65dcbe354'
        row = dict(page=472, key='GENKAI:028702', reading='のちせ', headwords=['後瀬'])
        self.assertEqual(printed_headwords(row, scan), ['後瀨'])
        self.assertEqual(image_spellings(row, scan), ['後瀬', '後瀨'])
        self.assertEqual(printed_headwords(row, None), ['後瀬'])
        for changed in [dict(reading='のち'), dict(headwords=['後世'])]:
            with self.assertRaises(ValueError):
                printed_headwords(dict(row, **changed), scan)
        with self.assertRaises(ValueError):
            printed_headwords(row, '0' * 64)

    def test_nerigane_and_variant_of_neru_on_470(self):
        scan = 'b42b19404d9a3f6f27fff109ed677d3c5fd7bc0707d23fd5af7b1830b11ce73e'
        iron = dict(page=470, key='GENKAI:028564', reading='ねりがね', headwords=['錬鐵'])
        walk = dict(page=470, key='GENKAI:028578', reading='ねる', headwords=['邌', '徐歩'])
        self.assertEqual(image_spellings(iron, scan), ['錬鐵', '鍊鐵'])
        self.assertEqual(printed_headwords(walk, scan), ['邌', '徐步'])
        self.assertEqual(printed_headwords(walk, None), ['邌', '徐歩'])
        with self.assertRaises(ValueError):
            printed_headwords(dict(iron, reading='ねり'), scan)
        with self.assertRaises(ValueError):
            printed_headwords(iron, '0' * 64)

    def test_nenreki_preserves_both_spellings_on_the_correct_scan(self):
        scan = '3d39b1554b313d4625940a0fb63e5f8b46fb53c412e38428ec56f6bc9601ad23'
        row = dict(page=469, key='GENKAI:028546', reading='ねんれき', headwords=['年歴'])
        self.assertEqual(printed_headwords(row, scan), ['年歷'])
        self.assertEqual(image_spellings(row, scan), ['年歴', '年歷'])
        self.assertEqual(printed_headwords(row, None), ['年歴'])
        with self.assertRaises(ValueError):
            printed_headwords(dict(row, reading='ねんれい'), scan)
        with self.assertRaises(ValueError):
            printed_headwords(row, '0' * 64)

    def test_tomoe_preserves_second_frame_and_index_spelling(self):
        scan = 'aa70094646f1ce1fae6f8dda6027360f480aceec5d448cb50debf7aa6d4f9eaa'
        row = dict(page=441, key='GENKAI:026651', reading='ともゑ', headwords=['鞆檜', '巴'])
        self.assertEqual(printed_headwords(row, scan), ['鞆繪', '巴'])
        self.assertEqual(image_spellings(row, scan), ['鞆檜', '巴', '鞆繪'])
        self.assertEqual(printed_headwords(row, None), ['鞆檜', '巴'])
        for change in [dict(reading='とも'), dict(headwords=['鞆檜'])]:
            with self.assertRaises(ValueError):
                printed_headwords(dict(row, **change), scan)
        with self.assertRaises(ValueError):
            printed_headwords(row, '0' * 64)

    def test_genkai_438_printed_spellings_preserve_index_rows(self):
        scan = '830dd240be88cc141b6cb01757673b6303094b99f8fbef325ea7f7656d2b6bd8'
        for key, reading, indexed, printed in [
            ('GENKAI:026430', 'どび', '茶靡', '茶蘼'),
            ('GENKAI:026457', 'とひやば', '問屋膓', '問屋塲'),
        ]:
            with self.subTest(key=key):
                row = dict(page=438, key=key, reading=reading, headwords=[indexed])
                self.assertEqual(image_spellings(row, scan), [indexed, printed])
                self.assertEqual(printed_headwords(row, scan), [printed])
                self.assertEqual(printed_headwords(row, None), [indexed])
                with self.assertRaises(ValueError):
                    printed_headwords(dict(row, reading='とひや'), scan)
                with self.assertRaises(ValueError):
                    printed_headwords(row, '0' * 64)

    def test_tokami_keeps_index_spelling_and_pins_printed_beam_to_scan(self):
        scan = '1f2d934fab344bfb32192dac24d25745bd444a95c4391f8c0b2d0dad8af45aad'
        row = dict(page=431, key='GENKAI:025997', reading='とかみ', headwords=['椙'])
        self.assertEqual(image_spellings(row, scan), ['椙', '楣'])
        self.assertEqual(printed_headwords(row, scan), ['楣'])
        self.assertEqual(printed_headwords(row, None), ['椙'])
        with self.assertRaises(ValueError):
            printed_headwords(dict(row, reading='すぎ'), scan)
        with self.assertRaises(ValueError):
            printed_headwords(row, '0' * 64)

    def test_chokkei_keeps_the_index_and_printed_forms(self):
        scan = '16a4bc2b6787e713d2ed1127f75bce35b95168021cdd51f15c82ae1dab08e8de'
        row = dict(page=401, key='GENKAI:024057', reading='ちよくけい', headwords=['直經'])
        self.assertEqual(image_spellings(row, scan), ['直經', '直徑'])
        self.assertEqual(printed_headwords(row, None), ['直經'])
        with self.assertRaises(ValueError):
            printed_headwords(dict(row, reading='ちよくげん'), scan)
        with self.assertRaises(ValueError):
            printed_headwords(row, '0' * 64)

    def test_chukan_frame_is_limited_to_the_middle_tier(self):
        scan = '34798a734a12c463788e13a41a4cac6c388da23c3ac3d22a7603f2cb4f681ade'
        row = dict(page=400, key='GENKAI:023898', reading='ちゆうかん', headwords=['中瀚'])
        self.assertEqual(image_spellings(row, scan), ['中瀚', '中澣'])
        self.assertEqual(printed_headwords(row, None), ['中瀚'])
        with self.assertRaises(ValueError):
            printed_headwords(dict(row, reading='ちゆうくわん'), scan)
        with self.assertRaises(ValueError):
            printed_headwords(row, '0' * 64)

    def test_chinmoku_correction_is_limited_to_the_printed_word(self):
        scan = '68ef4c50d70a3983f222510596e36c0d00847f4b5720cf97e4abfed76887b360'
        row = dict(page=397, key='GENKAI:023665', reading='ちんもく', headwords=['珍默'])
        self.assertEqual(image_spellings(row, scan), ['珍默', '沈默'])
        self.assertEqual(printed_headwords(row, None), ['珍默'])
        with self.assertRaises(ValueError):
            printed_headwords(row, '0' * 64)
        with self.assertRaises(ValueError):
            printed_headwords(dict(row, reading='ちんみ'), scan)

    def test_chinkyaku_frame_uses_physical_page_and_keeps_kana(self):
        from kokusho_etl.langextract.genkai_binding import index_spelling, physical
        scan = 'be2f865620a41a9a8bf931f04ca91d92c0cc030ce933248b9770c5871806e695'
        index = dict(page=392, key='GENKAI:023604', reading='ちんきやく', headwords=['ちんきやく'],
                     row={'底本所在': '0634上', '底本画像': 'https://dl.ndl.go.jp/pid/992954/1/392'})
        row = physical(index)
        self.assertEqual(image_spellings(row, scan), ['ちんきやく', '珍客'])
        self.assertEqual(index_spelling(row, scan, '珍客'), 'ちんきやく')
        self.assertEqual(printed_headwords(index, scan), ['ちんきやく'])
        with self.assertRaises(ValueError):
            printed_headwords(row, '0' * 64)

    def test_tamatama_second_variant_is_specific_to_the_printed_frame(self):
        from kokusho_etl.langextract.genkai_binding import index_spelling
        scan = '196505573e990ce7a14cbaaad5a476ee7ca797eedc39449081e883a484c23709'
        row = dict(page=385, key='GENKAI:022864', reading='たまたま', headwords=['適', '遇', '會'])
        self.assertEqual(printed_headwords(row, scan), ['適', '偶', '會'])
        self.assertEqual(index_spelling(row, scan, '偶'), '遇')
        self.assertEqual(row['headwords'], ['適', '遇', '會'])
        with self.assertRaises(ValueError):
            printed_headwords(row, '0' * 64)
        with self.assertRaises(ValueError):
            printed_headwords(dict(row, headwords=['遇', '適', '會']), scan)

    def test_image_corrections_preserve_source_spellings(self):
        for n, key, indexed, printed, scan in (
            (254, 'GENKAI:013640', '墾意', '懇意', 'c5309a8b567d754abc495e3deab073f1e55aa7650f72a0c840c97300c3268105'),
            (256, 'GENKAI:013751', '懇喩', '懇諭', '51d29e818ab3b4ff1355dd90c304a891cf9af19dc0faac82ce9566498d9d2175'),
            (256, 'GENKAI:013771', '穀', '縠', '51d29e818ab3b4ff1355dd90c304a891cf9af19dc0faac82ce9566498d9d2175'),
            (257, 'GENKAI:013831', '助舗', '助舖', 'bd7a757f59338a3da3bd2cf5d0867bd8526415b803384aa599ed9cd51f1ff8f8'),
            (257, 'GENKAI:013864', '暦', '曆', 'bd7a757f59338a3da3bd2cf5d0867bd8526415b803384aa599ed9cd51f1ff8f8'),
            (260, 'GENKAI:014024', '釆', '采', '7aac6be30283ea8a58ffdcefbfd96d126651dfc5878b88419bc64304419dde23'),
            (260, 'GENKAI:014029', '菜邑', '采邑', '7aac6be30283ea8a58ffdcefbfd96d126651dfc5878b88419bc64304419dde23'),
            (267, 'GENKAI:014535', '醒', '酲', 'd1dbc42567e7bb129031520bd7418f17f308d4621585e0d367e6d1166484f1c1'),
            (270, 'GENKAI:014766', '棒', '捧', 'be794aa50203b2185f8483d4df9b62a2f0f1615b7c1ab9bb9667131c7c65990e'),
            (279, 'GENKAI:015302', '山獄', '山嶽', '5ad5419fe10a939097a3ee5542e3153d93a633fcf87254fce9c4028274fb400b'),
        ):
            with self.subTest(key=key):
                row = dict(page=n, key=key, headwords=[indexed])
                self.assertEqual(printed_headwords(row, scan), [printed])
                self.assertEqual(image_spellings(row, scan), [indexed, printed])
                self.assertEqual(row['headwords'], [indexed])
                with self.assertRaises(ValueError):
                    printed_headwords(row, '0' * 64)

    def test_genkai_358_printed_spellings_round_trip(self):
        from kokusho_etl.langextract.genkai_binding import index_spelling
        scan = '1ed08b8f6eef8f3008b4663cf7cfa1154bee1e2b0e9e3901d9a38f7da3ec0ed7'
        for number, indexed, printed in (
            (20910, '増額', '增額'), (20912, '増給', '增給'), (20920, '増減', '增減'),
            (20954, '増長', '增長'), (20967, '増補', '增補'), (20981, '總録', '總錄'),
            (20982, '僧録司', '僧錄司'),
        ):
            with self.subTest(number=number):
                row = dict(page=358, key=f'GENKAI:{number:06d}', headwords=[indexed])
                self.assertEqual(image_spellings(row, scan), [indexed, printed])
                self.assertEqual(index_spelling(row, scan, printed), indexed)
                self.assertEqual(row['headwords'], [indexed])
                with self.assertRaises(ValueError):
                    printed_headwords(row, '0' * 64)

    def test_repeated_kanji_in_a_single_frame(self):
        from kokusho_etl.langextract.genkai_binding import index_spelling
        row = dict(page=265, key='GENKAI:014423', headwords=['沍', '沍'],
                   reading='さえざえし', part_of_speech='形・二')
        scan = '78f32a7c898f7afa1c65c79b40adeba72dc92557b12fffe5dab3ec800e40ecf6'
        self.assertEqual(printed_headwords(row, scan), ['沍沍'])
        self.assertEqual(index_spelling(row, scan, '沍沍'), '沍')
        self.assertEqual(row['headwords'], ['沍', '沍'])
        with self.assertRaises(ValueError):
            printed_headwords(row, '0' * 64)
        with self.assertRaises(ValueError):
            printed_headwords(dict(row, headwords=['沍', '冱']), scan)

    def test_gokyo_requires_scan_and_index_match(self):
        row = dict(page=241, key='GENKAI:012720', headwords=['五教'])
        scan = '38620aa708313433f1984d24d5b98437f60dbd697fe6a505e9f390d4c1e780be'
        self.assertEqual(printed_headwords(row, scan), ['五敎'])
        self.assertEqual(image_spellings(row, scan), ['五教', '五敎'])
        self.assertEqual(row['headwords'], ['五教'])
        with self.assertRaises(ValueError):
            printed_headwords(row, '0' * 64)
        with self.assertRaises(ValueError):
            printed_headwords(dict(row, headwords=['五常']), scan)

    def test_genzoku_keeps_index_spelling_and_checks_scan(self):
        row = dict(page=234, key='GENKAI:012084', headwords=['環俗'])
        scan = '3ac63cd3f803a4d5727ee14c1ba5c3df770c1044dd9ea853d48217ae2cfbc3ea'
        self.assertEqual(printed_headwords(row, scan), ['還俗'])
        self.assertEqual(image_spellings(row, scan), ['環俗', '還俗'])
        self.assertEqual(row['headwords'], ['環俗'])
        with self.assertRaises(ValueError):
            printed_headwords(row, '0' * 64)

    def test_unlabelled_kana_on_190(self):
        section=json.loads(Path('config/extraction/genkai-190-section.json').read_bytes())
        rows={r['index_id']:r for group in section['groups'] for r in group}
        for key,kana in [('GENKAI:008709','き'),('GENKAI:008710','ぎ')]:
            row=rows[key]
            text=row['quote']
            extraction=dict(extraction_class='entry',extraction_text=text,attributes=row['fields'],
                            char_interval=dict(start_pos=0,end_pos=len(text)))
            record=validate_extraction(extraction,text,framed=True)
            head,=record['fields']['headword']
            self.assertEqual((head['start'],head['end']),(0,1))
            self.assertNotIn('part_of_speech',record['fields'])
            head['source_segments']=[dict(source_id='992954',page=190,evidence_kind='image_transcription_unreviewed')]
            self.assertEqual(record_match_key(record),(190,kana,kana,None))
            self.assertIsNone(record_match_key(dict(record,raw_text=text[:-1])))
            head['source_segments'][0]['evidence_kind']='ocr'
            self.assertIsNone(record_match_key(record))
            extraction['attributes']['definition']=[text[1:-1]]
            with self.assertRaisesRegex(ValueError,'attribute_ambiguous'):
                validate_extraction(extraction,text,framed=True)

    def test_preserve_old_gloss_only_when_three_image_boxes_prove_split(self):
        from kokusho_etl.langextract.genkai_binding import verified_headword_split
        quotes=['いそね(名)','磯根','磯トイフニ同ジ。']
        spans=[dict(char_start=a,char_end=b) for a,b in [(0,6),(6,8),(8,16)]]
        cites=[dict(page=100,source_id='992954',quote=q,span_start=s['char_start'],span_end=s['char_end'])
               for q,s in zip(quotes,spans,strict=True)]
        raw=''.join(quotes)
        sense=dict(review_status='provisional',ocr_status='uncorrected',extraction_status='machine_extracted',
                   modernization_status='not_created',definition_original=raw[6:],definition_modern='',citations=cites)
        base=dict(headword='磯根',reading='いそね',part_of_speech='名',senses=[sense],
                  publication_status='provisional',original_text=raw)
        record=dict(image_reference=dict(review_status='ai_unreviewed'),
                    fields=dict(headword=[dict(text=quotes[1])],definition=[dict(text=quotes[2])]),
                    source_segments=[dict(page=100,evidence_kind='image_transcription_unreviewed',ocr_ranges=spans)])
        self.assertTrue(verified_headword_split(base,record,{100:raw}))
        for change in [dict(review_status='reviewed'),dict(definition_modern='校訂済み'),
                       dict(citations=cites[::-1]),dict(definition_original=quotes[2])]:
            self.assertFalse(verified_headword_split(dict(base,senses=[dict(sense,**change)]),record,{100:raw}))
        self.assertFalse(verified_headword_split(base,record,{100:' '+raw}))
        self.assertFalse(verified_headword_split(base,dict(record,image_reference=None),{100:raw}))

    def test_unique_index_keeps_id_and_tsv_and_adds_individual_ocr_senses(self):
        record,snapshot,catalog,base=fixture();before=copy.deepcopy(base)
        accepted,errors=publication_plan([record],[base],snapshot,index_catalog=catalog)
        self.assertFalse(errors);self.assertEqual(len(accepted),1)
        d=accepted[0]['detail'];self.assertTrue(accepted[0]['bound'])
        self.assertEqual(d['id'],'80000097');self.assertEqual(d['original_text'],base['original_text'])
        self.assertEqual(d['headword_index']['fields'],base['headword_index']['fields'])
        self.assertEqual(d['headword_index']['definition_status'],'linked_ocr')
        self.assertEqual([s['definition_original'] for s in d['senses']],['人ニ異ナル意見。異存。','告ケ警ムルコト。'])
        self.assertTrue(all(s['definition_modern']=='' for s in d['senses']))
        self.assertEqual(d['machine_extraction']['index_binding']['entry_id'],'GENKAI:001979')
        self.assertEqual(base,before)
        again,errors=publication_plan([record],[d],snapshot,index_catalog=catalog)
        self.assertFalse(errors);self.assertEqual(again[0]['detail'],d)

    def test_wrong_reading_pos_page_and_duplicate_index_never_bind(self):
        for change in ('reading','pos','page','duplicate','tampered_public_index','public_heading','tsv_quote','no_definition'):
            record,snapshot,catalog,base=fixture()
            if change=='reading':catalog['entries'][0]['reading']='いこく'
            if change=='pos':catalog['entries'][0]['part_of_speech']='副'
            if change=='page':catalog['entries'][0]['page']=98
            if change=='duplicate':
                other=copy.deepcopy(catalog['entries'][0]);other['key']='GENKAI:999999';catalog['entries'].append(other)
            if change=='tampered_public_index':base['headword_index']['fields']={**base['headword_index']['fields'],'品詞':'副'}
            if change=='public_heading':base['headword']='別の見出し'
            if change=='tsv_quote':base['headword_index']['citations'][0]['quote']='別の原文'
            if change=='no_definition':record['fields']['definition']=[]
            with self.subTest(change=change):
                accepted,errors=publication_plan([record],[base],snapshot,index_catalog=catalog)
                self.assertFalse(accepted);self.assertTrue(errors)

    def test_reciprocal_uniqueness_and_existing_publication_conflicts(self):
        record,snapshot,catalog,base=fixture()
        other=copy.deepcopy(record);other['source_entry_key']='lx:other'
        accepted,errors=publication_plan([record,other],[base],snapshot,index_catalog=catalog)
        self.assertFalse(accepted);self.assertEqual(len(errors),2)
        legacy={**copy.deepcopy(base),'id':'other','extraction_id':'old-ocr','original_text':record['raw_text']}
        legacy.pop('headword_index')
        legacy['senses']=extracted_senses(record,snapshot['pages'][0]['source'])
        accepted,errors=publication_plan([record],[base,legacy],snapshot,index_catalog=catalog)
        self.assertFalse(accepted);self.assertTrue(errors)

    def test_same_word_on_another_page_does_not_block_a_unique_match(self):
        record,snapshot,catalog,base=fixture(); other=copy.deepcopy(base)
        other['id']='another-page';other['headword_index']['entry_id']='GENKAI:999999'
        other['headword_index']['citations'][0]['page']=98
        accepted,errors=publication_plan([record],[base,other],snapshot,index_catalog=catalog)
        self.assertFalse(errors);self.assertEqual(len(accepted),1)
        accepted,errors=publication_plan([record],[base,{**base,'id':'second-index-copy'}],snapshot,index_catalog=catalog)
        self.assertFalse(accepted);self.assertTrue(errors)

    def test_changed_answer_cannot_replace_an_already_bound_record(self):
        record,snapshot,catalog,base=fixture()
        accepted,_=publication_plan([record],[base],snapshot,index_catalog=catalog)
        d=accepted[0]['detail'];d['senses'][0]['definition_modern']='保存確認用の既存説明'
        d['forms'].append({'text':'既存活用形','type':'inflected','conjugation':'keep'})
        again,errors=publication_plan([record],[d],snapshot,index_catalog=catalog)
        self.assertFalse(errors);self.assertEqual(again[0]['detail'],d)
        changed=copy.deepcopy(record);changed['record_sha256']='d'*64
        accepted,errors=publication_plan([changed],[d],snapshot,index_catalog=catalog)
        self.assertFalse(accepted);self.assertTrue(errors)

    def test_existing_original_and_modern_meanings_are_not_replaced(self):
        record,snapshot,catalog,base=fixture()
        base['original_text']=record['raw_text'];base['publication_status']='provisional'
        base['headword_index']['definition_status']='linked_ocr'
        base['senses']=extracted_senses(record,snapshot['pages'][0]['source'])
        base['senses'][0]['definition_modern']='既存の説明案'
        base['forms'].append({'text':'保存する語形','type':'inflected','conjugation':'keep'})
        accepted,errors=publication_plan([record],[base],snapshot,index_catalog=catalog)
        self.assertFalse(errors);self.assertEqual(accepted[0]['detail']['senses'],base['senses'])
        self.assertTrue(all(f in accepted[0]['detail']['forms'] for f in base['forms']))


class ReconciledImageTests(unittest.TestCase):
    def test_only_same_boxes_can_redirect_an_unedited_provisional_entry(self):
        from unittest.mock import patch
        from kokusho_etl.langextract.genkai_reconciliation import reviewed_overlap
        from kokusho_etl.storage import canonical
        record,snapshot,catalog,_=fixture()
        index=catalog['entries'][0]
        page=snapshot['pages'][0]
        span=record['source_segments'][0]
        a,b=span['char_start'],span['char_end']
        page['lineage']=dict(image_sha256='original',ocr=page['raw_text'],
            slots=[dict(start=a,end=b,index_id=index['key'],hold='',ocr_ranges=[dict(char_start=a,char_end=b)])])
        span.update(ocr_ranges=[dict(char_start=a,char_end=b)],evidence_kind='image_transcription_unreviewed')
        legacy=dict(id='34',publication_status='provisional',senses=[dict(review_status='provisional',
            modernization_status='not_created',ocr_status='uncorrected',definition_modern='',
            citations=[dict(source_id='992954',page=97,span_start=a,span_end=b,quote=page['raw_text'][a:b])])])
        check=dict(previous_id='34',previous_sha256=digest(canonical(legacy)),headword='異見',
                   quote_sha256=digest(record['raw_text'].encode()))
        spec=dict(source_id='992954',page=97,status='ai_unreviewed',image_sha256='original',
                  checks={index['key']:check})
        with patch('pathlib.Path.is_file',return_value=True),patch('pathlib.Path.read_bytes',return_value=canonical(spec)):
            self.assertTrue(reviewed_overlap(legacy,record,index,page))
            protected = dict(legacy, headword_index=dict(entry_id=index['key'], header_binding={}))
            pinned = dict(check, previous_sha256=digest(canonical(protected)))
            with patch('pathlib.Path.read_bytes', return_value=canonical(dict(spec, checks={index['key']: pinned}))):
                self.assertIsNone(reviewed_overlap(protected,record,index,page))
            self.assertIsNone(reviewed_overlap({**legacy,'examples':[1]},record,index,page))
            span['ocr_ranges'][0]['char_end']-=1
            self.assertIsNone(reviewed_overlap(legacy,record,index,page))
            span['ocr_ranges'][0]['char_end']+=1
            page['lineage']['slots'][0]['hold']='unclear'
            self.assertIsNone(reviewed_overlap(legacy,record,index,page))
        page['lineage']['slots'][0]['hold']=''
        ref=page['lineage']
        offset=len(ref['ocr'])
        ref.update(ocr=ref['ocr']+'(笑',excluded=[0],ocr_regions=[[offset,offset+2,576,2160,632,2270]])
        legacy['senses'][0]['citations'].append(dict(source_id='992954',page=97,span_start=offset,
                                                     span_end=offset+2,quote='(笑'))
        check.update(previous_sha256=digest(canonical(legacy)),
                     margin=[dict(box=0,quote='(笑',xyxy=[576,2160,632,2270],note='欄外')])
        with patch('kokusho_etl.langextract.genkai_reconciliation.review_spec',return_value=spec):
            self.assertTrue(reviewed_overlap(legacy,record,index,page))
            ref['excluded']=[]
            self.assertIsNone(reviewed_overlap(legacy,record,index,page))
            ref['excluded']=[0]
            ref['ocr_regions'][0][2]+=1
            self.assertIsNone(reviewed_overlap(legacy,record,index,page))
            ref['ocr_regions'][0][2]-=1
            ref['ocr_regions'].append([offset+2,offset+3,738,2152,767,2201])
            ref['ocr']+='ニ'
            for item in (span,ref['slots'][0]):
                item['ocr_ranges'].append(dict(char_start=offset+2,char_end=offset+3))
            self.assertIsNone(reviewed_overlap(legacy,record,index,page))
            check['additional_boxes']=[dict(box=1,quote='ニ',xyxy=[738,2152,767,2201],note='傍訓')]
            self.assertTrue(reviewed_overlap(legacy,record,index,page))
            ref['excluded'].append(1)
            self.assertIsNone(reviewed_overlap(legacy,record,index,page))
