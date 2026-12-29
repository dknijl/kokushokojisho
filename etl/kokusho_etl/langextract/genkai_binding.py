"""Bind exact, reciprocal OCR evidence to pinned NINJAL identities, never guess."""
import json
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

from ..genkai_index import LOCK, parse_index
from ..genkai_scans import next_spread
from ..storage import digest
from .grounding import kana_explanation


def physical(entry):
    # 0634 is duplicated in the TSV. Retain the entire provider row as-is.
    if 'GENKAI:023603'<=entry['key']<='GENKAI:023646':
        loc=entry['row']['底本所在']
        if entry['row']['底本画像']!='https://dl.ndl.go.jp/pid/992954/1/392' or entry['page']!=392 or loc[:-1]!='0634':
            raise ValueError('Review the 0634 erratum for this edition')
        return {**entry,'page':396,'index_page':392,'printed_location':'0643'+loc[-1],
                'image_url':'https://dl.ndl.go.jp/pid/992954/1/396'}
    return entry


def _verified_index(profile):
    spec = profile.get('structured_index') or {}
    if (profile['dictionary'] != 'genkai' or profile['source_id'] != '992954' or
            spec.get('provider') != 'NINJAL' or spec.get('version') != '202510'):
        raise ValueError('Unsupported structured index binding profile')
    lock = json.loads(LOCK.read_bytes()); metadata = lock['files'][lock['table']]
    raw = (Path('data/raw/objects') / metadata['sha256']).read_bytes()
    if lock['version'] != '202510' or len(raw) != metadata['bytes'] or digest(raw) != metadata['sha256']:
        raise ValueError('Pinned NINJAL index checksum mismatch')
    return raw, lock['rows'], metadata['sha256']


def _parse_verified(raw, rows):
    text = raw.decode('utf-8'); entries = parse_index(text)
    if len(entries) != rows: raise ValueError('Incomplete pinned NINJAL index')
    return text, [physical(e) for e in entries]


@lru_cache(maxsize=1)
def _spread_keys(raw, rows):
    """Cache only the page order. The exact verified TSV bytes are the cache key."""
    _, entries = _parse_verified(raw, rows)
    keys = defaultdict(list)
    preceding = {}
    previous = None
    for entry in entries:
        page = entry['page']
        preceding.setdefault(page, previous)
        keys[page].append(entry['key'])
        previous = (page, entry['key'])
    return {n: (tuple(ids), preceding[n]) for n, ids in keys.items()}


def spread_keys(profile, page):
    raw, rows, _ = _verified_index(profile)
    return _spread_keys(raw, rows).get(page, ((), None))


def load_catalog(profile):
    raw, rows, checksum = _verified_index(profile)
    text, entries = _parse_verified(raw, rows)
    for e in entries:
        p=e['row']['_provenance'];e['raw_tsv']=text[p['start']:p['end']]
    return {'version': '202510', 'sha256': checksum, 'entries': entries}


def review_entries(profile, page):
    """Read only the headings needed to locate one spread, never for citations."""
    raw, rows, checksum = _verified_index(profile)
    # This exact edition has one unquoted record per line. For any other
    # contents use the full quote-aware parser, including its row count check.
    if (checksum != '098b364e463e747ee18cfe7e6f98ab53188741591e957fc2b4f72c76e2c21baa'
            or rows != 39409):
        _, entries = _parse_verified(raw, rows)
        return [e for e in entries if e['page'] == page]

    # Some rows on 392 belong to 396. Apply physical() in original TSV order.
    spans = [(0, raw.index(b'\n') + 1)]
    for n in ([392, 396] if page == 396 else [page]):
        target = f'\thttps://dl.ndl.go.jp/pid/992954/1/{n}\t'.encode()
        end = 0
        while (pos := raw.find(target, end)) != -1:
            start = raw.rindex(b'\n', 0, pos) + 1
            end = raw.index(b'\n', pos) + 1
            spans.append((start, end))
    selected = []
    text = b''.join(raw[a:b] for a, b in sorted(spans)).decode()
    for entry in parse_index(text):
        # Offsets from a slice must never escape as source provenance.
        del entry['row']['_provenance']
        entry = physical(entry)
        if entry['page'] == page:
            selected.append(entry)
    return selected


def record_match_key(record):
    from .publication import reading_key
    fields = record['fields']
    readings = {reading_key(v['text'], 'genkai') for name in ('reading', 'historical_reading') for v in fields.get(name, [])}
    pos = fields.get('part_of_speech', [])
    head = fields['headword'][0]; spans = head['source_segments']
    if len(readings) != 1 or len(spans) != 1 or spans[0]['source_id'] != '992954': return None
    if not pos:
        kana=head['text']
        raw=record.get('raw_text','')
        if (spans[0].get('evidence_kind')=='image_transcription_unreviewed'
                and raw.startswith(kana) and kana_explanation(kana,raw[1:])
                and [v['text'] for v in fields.get('reading',[])]==[kana]
                and [v['text'] for v in fields.get('definition',[])]==[raw[1:]]):
            return (spans[0]['page'],kana,kana,None)
        return None
    if len(pos)!=1: return None
    return (spans[0]['page'], next(iter(readings)), reading_key(head['text'],'genkai'), pos[0]['text'])


_MANROKU = 'GENKAI:034284'
_MANROKU_CELL = '{眞準(マロク)}ノ音便、{準(ロク)}ノ正シキ事。'
_MANROKU_SCAN = '9f348c2b4cbeac7ff822bee0b9946506386a06313d268304c077e08c4cee0176'


def printed_headwords(entry, image_sha256):
    """Return the printed sequence, preserving the order of the pinned index row."""
    heads=entry['headwords']
    if not image_sha256 or not isinstance(entry.get('page'),int):
        return heads
    # On 0959c the first まんろく has no kanji frame. The index cell
    # includes the gloss and two ruby readings. Keep the TSV row intact.
    if entry['key'] == _MANROKU:
        if (entry['page'] != 556 or image_sha256 != _MANROKU_SCAN
                or heads != [_MANROKU_CELL] or entry['reading'] != 'まんろく'
                or entry['part_of_speech'] != '名'):
            raise ValueError('Unverified Genkai kana-only heading')
        return ['まんろく']
    # The two identical TSV tokens 沍;沍 occupy one frame, with a
    # single inflection table. Preserve the raw pair in the index.
    if entry['page'] == 265 and entry['key'] == 'GENKAI:014423':
        if (image_sha256 != '78f32a7c898f7afa1c65c79b40adeba72dc92557b12fffe5dab3ec800e40ecf6'
                or heads != ['沍', '沍'] or entry['reading'] != 'さえざえし'
                or entry['part_of_speech'] != '形・二'):
            raise ValueError('Unverified repeated Genkai heading')
        return ['沍沍']
    path=Path('config/extraction/transcriptions')/f"992954-{entry['page']}-spellings.json"
    if not path.is_file():
        return heads
    spec=json.loads(path.read_bytes())
    pair=spec['entries'].get(entry['key'])
    if not pair:
        return heads
    pairs = [pair, *spec.get('variant_spellings', {}).get(entry['key'], [])]
    if len(pairs) > 1 and [p[0] for p in pairs] != heads:
        raise ValueError('Unverified Genkai variant order')
    result = heads.copy()
    for indexed, printed in pairs:
        verify_printed_spelling(entry, image_sha256, spec, indexed, printed)
        result[heads.index(indexed)] = printed
    if len(set(result)) != len(result):
        raise ValueError('Duplicate Genkai printed spelling')
    return result


def verify_printed_spelling(entry, image_sha256, spec, indexed, printed):
    heads = entry['headwords']
    # Only allow the specific differences seen on the pinned scan. Keep
    # the NINJAL row unchanged and never normalize unrelated entries.
    changes = {('産','產'), ('緑','綠'), ('青','靑'), ('説','說'),
               ('圏','圈'), ('状','狀'), ('黒','黑'), ('唖','啞'),
               ('縁','緣'), ('強','强'), ('内','內'), ('歳','歲'), ('虚','虛'),
               ('徳','德'), ('柿','柹'), ('顔','顏'), ('壷','壺'), ('掲','揭'),
               ('撃','擊'), ('戸','戶'), ('脱','脫'), ('歩','步'), ('渇','渴'), ('潜','潛'),
               ('薫','薰'), ('鴎','鷗'), ('税','稅'), ('餠','餅'), ('涙','淚'),
               ('黄','黃'), ('暦','曆'), ('悦','悅'), ('郷','鄕'), ('戯','戲'),
               ('絶','絕'), ('祷','禱'), ('清','淸'), ('録','錄'), ('教','敎'),
               ('巣','巢'), ('尅','剋'), ('横','橫')}
    if (entry['page'] == 358 and image_sha256 == '1ed08b8f6eef8f3008b4663cf7cfa1154bee1e2b0e9e3901d9a38f7da3ec0ed7'
            and entry['key'] in ('GENKAI:020910', 'GENKAI:020912', 'GENKAI:020920',
                                 'GENKAI:020954', 'GENKAI:020967')):
        changes.add(('増', '增'))
    # The two まみ frames differ in their left radical. Only the first
    # occurrence of the duplicated index token is changed in the reading.
    if (entry['page'] == 555 and image_sha256 == '2fcdbdfd8ec7533850f5e6bb4e42eadf5073f974e77fbe60f1b98c94bc41070d'
            and heads == ['猯', '猯'] and entry['part_of_speech'] == '名'
            and (entry['key'], entry['reading'], indexed, printed)
            == ('GENKAI:034211', 'まみ', '猯', '貒')):
        changes.add(('猯', '貒'))
    if (entry['page'] == 554 and image_sha256 == 'f5ffa18e65f1bacdd917e9e8e75479ced3714eb3fde9dd274f0d824f5ea3256f'
            and (entry['key'], entry['reading'], indexed, printed)
            == ('GENKAI:034142', 'まひびめ', '舞姫', '舞姬')):
        changes.add(('姫', '姬'))
    if (entry['page'] == 550 and image_sha256 == '7b30a5bc45a84e59c43670c81daa9753cd678cc4ad72858d93716ae3a8d8bf4e'
            and (entry['key'], entry['reading'], indexed, printed) in {
                ('GENKAI:033913', 'またたび', '木天膠', '木天蓼'),
                ('GENKAI:033925', 'まだれ', '摩垂', '麻垂'),
            }):
        changes.update({('膠', '蓼'), ('摩', '麻')})
    if (entry['page'] == 549 and image_sha256 == 'd0a0249cb633b2839143506e10e6058fc0c5af5ac6da030f99ccd5aa11926821'
            and (entry['key'], entry['reading']) in {
                ('GENKAI:033819', 'まさる'), ('GENKAI:033822', 'まし'),
                ('GENKAI:033859', 'ます'), ('GENKAI:033860', 'ます'),
                ('GENKAI:033870', 'ますます'),
            } and (indexed, printed) == ('増', '增')):
        changes.add(('増', '增'))
    # This is a transcription discrepancy, not a character variant.
    if (entry['page'],entry['key'],indexed,printed)==(150,'GENKAI:006040','卦','赴'):
        changes.add(('卦','赴'))
    if (entry['page'],entry['key'],indexed,printed)==(156,'GENKAI:006312','慷概','慷慨'):
        changes.add(('概','慨'))
    if (entry['page'],entry['key'],indexed,printed)==(157,'GENKAI:006407','香裏','香裹'):
        changes.add(('裏','裹'))
    if (entry['page'],entry['key'],indexed,printed)==(193,'GENKAI:008937','剞厥','剞劂'):
        changes.add(('厥','劂'))
    if (entry['page'],entry['key'],indexed,printed)==(207,'GENKAI:010016','深湯','探湯'):
        changes.add(('深','探'))
    if (entry['page'],entry['key'],indexed,printed)==(207,'GENKAI:010020','鼓','豉'):
        changes.add(('鼓','豉'))
    if (entry['page'],entry['key'],indexed,printed)==(234,'GENKAI:012084','環俗','還俗'):
        changes.add(('環','還'))
    if (entry['page'],entry['key'],indexed,printed)==(254,'GENKAI:013640','墾意','懇意'):
        changes.add(('墾','懇'))
    if (entry['page'],entry['key'],indexed,printed)==(256,'GENKAI:013751','懇喩','懇諭'):
        changes.add(('喩','諭'))
    if (entry['page'],entry['key'],indexed,printed)==(256,'GENKAI:013771','穀','縠'):
        changes.add(('穀','縠'))
    if (entry['page'],entry['key'],indexed,printed)==(257,'GENKAI:013831','助舗','助舖'):
        changes.add(('舗','舖'))
    if (entry['page'],entry['key'],indexed,printed) in {
            (260,'GENKAI:014024','釆','采'),
            (262,'GENKAI:014183','釆目','采目'),
            (262,'GENKAI:014187','釆配草','采配草')}:
        changes.add(('釆','采'))
    if (entry['page'],entry['key'],indexed,printed)==(260,'GENKAI:014029','菜邑','采邑'):
        changes.add(('菜','采'))
    if (entry['page'],entry['key'],indexed,printed)==(267,'GENKAI:014535','醒','酲'):
        changes.add(('醒','酲'))
    if (entry['page'],entry['key'],indexed,printed)==(270,'GENKAI:014766','棒','捧'):
        changes.add(('棒','捧'))
    if (entry['page'],entry['key'],indexed,printed)==(279,'GENKAI:015302','山獄','山嶽'):
        changes.add(('獄','嶽'))
    if (entry['page'], entry['key'], indexed, printed, image_sha256) == (
            295, 'GENKAI:016305', '帥匠', '師匠',
            'a28ee693860580d90da762822cfc0bd8d41262098adc480ba6165061bf3f88fd'):
        changes.add(('帥', '師'))
    if (entry['page'], entry['key'], indexed, printed, image_sha256) == (
            316, 'GENKAI:017744', '莊司', '莊官',
            '25e9628386c5bbf124692070056ceb6f5c634bbcc895eb4db7521dedf4042545'):
        changes.add(('司', '官'))
    if (entry['page'] == 344 and image_sha256 == 'e01179464d3d5e35c7a4005258793c95c33c12ccb98f0f9d22b037a74fba685c'
            and (entry['key'], indexed, printed) in {
                ('GENKAI:019792', '哀弱', '衰弱'), ('GENKAI:019812', '哀頽', '衰頽')}):
        changes.add(('哀', '衰'))
    if (entry['page'] == 380 and entry['key'] == 'GENKAI:022559'
            and image_sha256 == 'bc34f112c5c37eb31ca78b91cf5fd26dfaf1d5bc2ecbb931d2084ad87441f7e2'
            and heads == ['堅', '縱'] and entry['reading'] == 'たて'):
        changes.add(('堅', '竪'))
    if (entry['page'] == 381 and image_sha256 == '75873ff4d1097f85b71dc4de8c5c16d33bca9f84e3802e769bb272371a0c4d26'
            and (entry['key'], indexed, printed) in {
                ('GENKAI:022578', '堅瓦', '竪瓦'), ('GENKAI:022589', '堅樋', '竪樋')}):
        changes.add(('堅', '竪'))
    if (entry['page'] == 385 and entry['key'] == 'GENKAI:022864'
            and image_sha256 == '196505573e990ce7a14cbaaad5a476ee7ca797eedc39449081e883a484c23709'
            and heads == ['適', '遇', '會'] and entry['reading'] == 'たまたま'):
        changes.add(('遇', '偶'))
    if (entry['page'] == 397 and entry['key'] == 'GENKAI:023665'
            and image_sha256 == '68ef4c50d70a3983f222510596e36c0d00847f4b5720cf97e4abfed76887b360'
            and heads == ['珍默'] and entry['reading'] == 'ちんもく'):
        changes.add(('珍', '沈'))
    if (entry['page'] == 400 and entry['key'] == 'GENKAI:023898'
            and image_sha256 == '34798a734a12c463788e13a41a4cac6c388da23c3ac3d22a7603f2cb4f681ade'
            and heads == ['中瀚'] and entry['reading'] == 'ちゆうかん'):
        changes.add(('瀚', '澣'))
    if (entry['page'] == 401 and entry['key'] == 'GENKAI:024057'
            and image_sha256 == '16a4bc2b6787e713d2ed1127f75bce35b95168021cdd51f15c82ae1dab08e8de'
            and heads == ['直經'] and entry['reading'] == 'ちよくけい'):
        changes.add(('經', '徑'))
    if (entry['page'] == 431 and entry['key'] == 'GENKAI:025997'
            and image_sha256 == '1f2d934fab344bfb32192dac24d25745bd444a95c4391f8c0b2d0dad8af45aad'
            and heads == ['椙'] and entry['reading'] == 'とかみ'):
        changes.add(('椙', '楣'))
    if (entry['page'] == 438 and heads == [indexed]
            and image_sha256 == '830dd240be88cc141b6cb01757673b6303094b99f8fbef325ea7f7656d2b6bd8'
            and (entry['key'], entry['reading'], indexed, printed) in {
                ('GENKAI:026430', 'どび', '茶靡', '茶蘼'),
                ('GENKAI:026457', 'とひやば', '問屋膓', '問屋塲'),
            }):
        changes.add((indexed[-1], printed[-1]))
    if (entry['page'] == 441 and entry['key'] == 'GENKAI:026651'
            and image_sha256 == 'aa70094646f1ce1fae6f8dda6027360f480aceec5d448cb50debf7aa6d4f9eaa'
            and entry['reading'] == 'ともゑ' and heads == ['鞆檜', '巴']
            and (indexed, printed) == ('鞆檜', '鞆繪')):
        changes.add(('檜', '繪'))
    if (entry['page'] == 545 and image_sha256 == '86acd0ea226e372c473017a4e1ed12d680b31b23655cda87b090af7a6945fb96'
            and heads == [indexed] and (entry['key'], entry['reading'], indexed, printed) in {
                ('GENKAI:033613', 'まい', '毎', '每'),
                ('GENKAI:033622', 'まいど', '毎度', '每度'),
                ('GENKAI:033627', 'まいまい', '毎毎', '每每'),
            }):
        changes.add(('毎', '每'))
    if (entry['page'] == 544 and image_sha256 == '72459395908a4f835415f4b281bb865713f559f8e012f2aa805c94d30438d79e'
            and (entry['key'], entry['reading'], indexed, printed) in {
                ('GENKAI:033545', 'ほむら', '焔', '焰'),
                ('GENKAI:033561', 'ほら', '寳螺', '寶螺'),
            }):
        changes.add((indexed[0], printed[0]))
    if (entry['page'] == 540 and entry['key'] == 'GENKAI:033334'
            and image_sha256 == 'a7d484c6ed80d0be8ad5c353490880c6ba1499c2ea9024f0c0d73f0def64ac6a'
            and entry['reading'] == 'ポツタアス' and (indexed, printed) == ('剝篤惡斯', '剝篤亞斯')):
        changes.add(('惡', '亞'))
    # The first framed heading on 539 reads 埃茸. This is not a general
    # equivalence between the two first characters.
    if (entry['page'] == 539 and entry['key'] == 'GENKAI:033220'
            and image_sha256 == '1971e5728a8a4314a02b1824cff0501566ef7103cbfab3793991056c2644c7e1'
            and entry['reading'] == 'ほこりだけ' and (indexed, printed) == ('桙茸', '埃茸')):
        changes.add(('桙', '埃'))
    if (entry['page'] == 537 and entry['key'] == 'GENKAI:033096'
            and image_sha256 == '01c554ee35f5bb4fe55619211e75cc8e6ebac147a94447abe4d8e9816af06083'
            and entry['reading'] == 'ホウゴロウ' and (indexed, printed) == ('鳳五郎', '鳳五郞')):
        changes.add(('郎', '郞'))
    if '歴' in indexed and '歷' in printed:
        scans = {
            469: '3d39b1554b313d4625940a0fb63e5f8b46fb53c412e38428ec56f6bc9601ad23',
            532: 'b9fa440edb2913caef00aa1973f5b49802995068b2b6e8a4f3dc0b986274e021',
            536: '4d97527cd94af49abd3f0ad896f33d3a1deea0868f112d5efef17a8fc5d5a0a4',
        }
        readings = {
            (469, 'GENKAI:028546'): ('ねんれき', '年歴', '年歷'),
            (532, 'GENKAI:032730'): ('へあがる', '歴上', '歷上'),
            (536, 'GENKAI:033032'): ('へんれき', '遍歴', '遍歷'),
            (536, 'GENKAI:033034'): ('へめぐる', '歴廻', '歷廻'),
        }
        if (scans.get(entry['page']) == image_sha256 and
                readings.get((entry['page'], entry['key'])) == (entry['reading'], indexed, printed)):
            changes.add(('歴', '歷'))
    if (entry['page'] == 470 and entry['key'] == 'GENKAI:028564'
            and image_sha256 == 'b42b19404d9a3f6f27fff109ed677d3c5fd7bc0707d23fd5af7b1830b11ce73e'
            and entry['reading'] == 'ねりがね' and (indexed, printed) == ('錬鐵', '鍊鐵')):
        changes.add(('錬', '鍊'))
    if (entry['page'] == 472 and entry['key'] == 'GENKAI:028702'
            and image_sha256 == 'e9ea69737745ca59c4a6b524852d1f9662142dff1df46207f5da10d65dcbe354'
            and entry['reading'] == 'のちせ' and (indexed, printed) == ('後瀬', '後瀨')):
        changes.add(('瀬', '瀨'))
    if (entry['page'] == 476 and entry['key'] == 'GENKAI:029065'
            and image_sha256 == 'c1974dbf249d04f232f34750da65ff387d94b5cfd21f0c5620b521a5481f8104'
            and entry['reading'] == 'ばうこひようか' and (indexed, printed) == ('暴虎憑河', '暴虎馮河')):
        changes.add(('憑', '馮'))
    if (entry['page'] == 505 and entry['key'] == 'GENKAI:030904'
            and image_sha256 == '33a00f8fcc88007075620ec439eee47bfe818bf19c98584593e22e3f00c12af4'
            and heads == ['毘紗門'] and entry['reading'] == 'ビシヤモン'
            and (indexed, printed) == ('毘紗門', '毘沙門')):
        changes.add(('紗', '沙'))
    if (entry['page'] == 504 and heads == [indexed]
            and image_sha256 == '0e265fc141bf77e3d4c2c01c1ef7931cac7413319b4c8feb9ac191e1fec36ec2'
            and (entry['key'], entry['reading'], entry['part_of_speech'], indexed, printed) in {
                ('GENKAI:030827', 'ひごたい', '名', '平江滯', '平江帶'),
                ('GENKAI:030850', 'ひさぐ', '他動・規・二', '堤', '提'),
            }):
        changes.add((indexed[-1], printed[-1]))
    if entry['page']==170 and entry['key'] in ["GENKAI:007320","GENKAI:007345","GENKAI:007353","GENKAI:007365"]:
        changes.add(('擑','檝'))
    # A kana-only index row may omit a framed heading. Pin the row and scan,
    # since the preceding 貝桶 and 飼桶 have exactly the same kana.
    missing_frame = heads == [indexed] and (entry['page'], entry['key'], indexed, printed, image_sha256) in {
        (159, 'GENKAI:006558', 'かがりまつ', '篝松',
         'e2bc2f3db733771266c2f3d84a9b82c6084771fd2f1570808733bddb030984b0'),
        (177, 'GENKAI:007831', 'かひをけ', '飼桶',
         'e90d5685089177b74bce9e33ea2ef95363db21d6678390f09641fca478c0420d'),
        (178, 'GENKAI:007923', 'かへりごと', '返言',
         '5126c48feef4418a922cef8d870622752d506e7ce668ae88b223da0847cc05d9'),
        (396, 'GENKAI:023604', 'ちんきやく', '珍客',
         'be2f865620a41a9a8bf931f04ca91d92c0cc030ce933248b9770c5871806e695'),
    }
    if (spec['source_id']!='992954' or spec['page']!=entry['page']
            or spec['image_sha256']!=image_sha256 or spec['status']!='ai_unreviewed'
            or not spec['note'] or indexed not in heads or indexed==printed
            or (not missing_frame and (len(indexed)!=len(printed)
                or any(a!=b and (a,b) not in changes for a,b in zip(indexed,printed))))):
        raise ValueError('Unverified Genkai image spelling')


# The side kana ヨ beside large や does not replace the main printed text.
# Key each exception to its row and scan, never to a pronunciation alone.
_PRINTED_READINGS = {
    'GENKAI:023324': (392, 'b0ab600e7a0d80263252f8b9d35065ec5444674b3a13c2de16b5727cebe08e91',
                      '知行', 'ちぎよう', 'ちぎやう'),
    'GENKAI:024234': (406, '289b29e7cd63cb1084cde876053c551a88aebe8893dca12b0b3767165608ba77',
                      '通商', 'つうしよう', 'つうしやう'),
    # 447, lower right leaf. Compare ど in the preceding なかやどり.
    'GENKAI:027057': (447, '798fd627bdd6dadfb5d409a3a5886b476aaaec65477cee92f91fb97b6e71c1f0',
                      '中山菎蒻', 'なかやまごんにやく', 'なかやまどんにやく'),
}


def printed_reading(entry, image_sha256):
    """Keep the large kana in the scan separate from the TSV's reading."""
    pin = _PRINTED_READINGS.get(entry.get('key'))
    if pin and image_sha256:
        page, sha, head, indexed, printed = pin
        if (image_sha256 != sha or entry['page'] != page or entry['headwords'] != [head]
                or entry['part_of_speech'] != '名' or entry['reading'] != indexed):
            raise ValueError('Unverified Genkai printed reading')
        return printed
    return entry['reading']


# Both facsimiles print 形、二 and シキ・シケレ・シク・シク.
_PRINTED_ADJECTIVES = {
    'GENKAI:024350': (408, '付付', 'つきづきし',
                      '2fbee65298175a484b08279be12f62de7aa429d65e1be3a894908cd42919f263'),
    'GENKAI:027642': (457, '苦苦', 'にがにがし',
                      '94cc1a72c672f72cf79d35309ec14cbecdc14d0872442aac4d2c76fb088352ea'),
}


def printed_pos(entry, image_sha256):
    """Keep the printed conjugation class distinct from the index classification."""
    if image_sha256 and entry['key'] in _PRINTED_ADJECTIVES:
        page, head, reading, sha = _PRINTED_ADJECTIVES[entry['key']]
        if (entry['page'] != page or entry['headwords'] != [head]
                or entry['reading'] != reading or entry['part_of_speech'] != '形・一'
                or image_sha256 != sha):
            raise ValueError('Unverified printed conjugation class')
        return '形・二'
    return entry['part_of_speech']


def image_spellings(entry, image_sha256):
    """Index spellings plus facsimile spellings verified for this row and scan."""
    heads=entry['headwords']
    return [*heads,*(h for h in printed_headwords(entry,image_sha256) if h not in heads)]


def index_spelling(entry, image_sha256, printed):
    """Recover the exact corresponding TSV spelling without reversing a normalization."""
    heads = printed_headwords(entry, image_sha256)
    if len(heads) == 1 and len(entry['headwords']) == 2 and heads == [printed]:
        return entry['headwords'][0]
    indexed, = (h for h,p in zip(entry['headwords'], heads, strict=True) if p == printed)
    return indexed


def index_coverage(entries, catalog, pages):
    """Measure reciprocal matches to the printed index, not sense accuracy."""
    index = [row for row in catalog['entries'] if row['page'] in pages]
    def match(size):
        targets = defaultdict(set)
        for row in index:
            for head in row['headwords']:
                targets[(row['page'],head,row['reading'],row['part_of_speech'])[:size]].add(row['key'])
        candidates = []
        for entry in entries:
            h = entry['fields']['headword'][0]
            spans = h['source_segments']
            if len(spans)!=1:
                continue
            key = (spans[0]['page'],h['text'])
            if size > 2:
                from .publication import reading_key
                readings = {reading_key(v['text'],'genkai') for kind in ('reading','historical_reading')
                            for v in entry['fields'].get(kind,[])}
                if len(readings)!=1:
                    continue
                key += (next(iter(readings)),)
            if size > 3:
                match_key=record_match_key(entry)
                if match_key is None:
                    continue
                key += (match_key[-1],)
            candidates.append(targets.get(key,set()))
        uses = Counter(k for keys in candidates for k in keys)
        return sorted(k for keys in candidates if len(keys)==1 for k in keys if uses[k]==1)
    full=match(4)
    return dict(index_version=catalog['version'], index_sha256=catalog['sha256'],index_entries=len(index),
                grounded_candidates=len(entries), unique_head=len(match(2)), unique_head_reading=len(match(3)),
                unique_head_reading_pos=len(full), matched_keys=full,
                unmatched_keys=sorted({row['key'] for row in index}-set(full)))


def index_matches_public(entry, detail):
    index = detail.get('headword_index', {})
    fields = {k:v for k,v in entry['row'].items() if k != '_provenance'}
    binding = detail.get('machine_extraction', {}).get('index_binding', {})
    corrected = (entry['key'] == _MANROKU and binding.get('index_spelling') == _MANROKU_CELL
                 and binding.get('image_sha256') == _MANROKU_SCAN
                 and binding.get('matched_headword') == detail.get('headword') == 'まんろく'
                 and entry['headwords'] == [_MANROKU_CELL])
    return (index.get('entry_id') == entry['key'] and index.get('version') == '202510' and
            (corrected or detail.get('headword') in entry['headwords']) and detail.get('reading') == entry['reading'] and
            detail.get('part_of_speech') == entry['part_of_speech'] and
            index.get('fields') == fields and any(
                c.get('evidence_kind') == 'published_headword_index' and c.get('source_id') == '992954' and
                c.get('page') == entry['page'] and c.get('source_url') == entry.get('image_url',fields['底本画像']) and c.get('quote') == entry['raw_tsv']
                for c in index.get('citations', [])))


def verified_headword_split(base, record, page_texts):
    """Allow only a legacy heading accidentally included in the sole gloss.

    All three original OCR boxes must match the image-supported model output,
    individually and in the same order. Never edit a reviewed/modern sense.
    """
    if (not record.get('image_reference') or base.get('publication_status')!='provisional'
            or base.get('examples') or len(base.get('senses',[]))!=1
            or len(record['source_segments'])!=1 or len(record['fields']['definition'])!=1):
        return False
    sense=base['senses'][0]
    if (sense.get('review_status')!='provisional' or sense.get('ocr_status')!='uncorrected'
            or sense.get('extraction_status')!='machine_extracted' or sense.get('definition_modern')
            or sense.get('modernization_status')!='not_created' or sense.get('source_label')):
        return False
    span=record['source_segments'][0]
    raw=page_texts.get(span['page'])
    if raw is None or span.get('evidence_kind')!='image_transcription_unreviewed':
        return False
    gloss=record['fields']['definition'][0]['text']
    head=record['fields']['headword'][0]['text']
    expected=[base['reading']+'('+base['part_of_speech']+')',head,gloss]
    citations=sense.get('citations',[])
    ranges=span.get('ocr_ranges',[])
    if (len(citations)!=3 or len(ranges)!=3 or base['headword']!=head
            or base['original_text']!=''.join(expected) or sense['definition_original']!=head+gloss):
        return False
    return all(c['source_id']=='992954' and c['page']==span['page']
               and (c['span_start'],c['span_end'])==(r['char_start'],r['char_end'])
               and raw[r['char_start']:r['char_end']]==c['quote']==text
               for c,r,text in zip(citations,ranges,expected,strict=True))


def pair_namesakes(pair, redirect, disjoint):
    """Separate a reciprocal pair's sibling from independently moved OCR rows."""
    if not pair or not redirect or 'single_donor' in pair:
        return None
    sibling = redirect.get('disjoint_homonyms', [])
    others = redirect.get('independent_homonyms', [])
    if others and ('parts' in redirect or 'transfer' in redirect or len(pair['parts']) != 2):
        return None
    if (len(sibling) == 1 and sorted(sibling + others) == sorted(disjoint)
            and len(set(disjoint)) == len(disjoint)):
        return others
    return None


def disambiguate_partitions(items,hold):
    """Require an independent, unambiguous move for each disjoint OCR homonym."""
    moves=defaultdict(list)
    transfers=[]
    for i in items:
        if ('redirect' in i and not i.get('disjoint_homonyms')
                and not any(i['detail'].get('machine_extraction',{}).get('index_binding',{}).get(k)
                            for k in ('ordered_pair', 'ordered_triple'))):
            audit=i['redirect']
            if 'transfer' not in audit:
                moves[audit['previous_id']].append(i['detail'])
            elif audit['transfer'].get('keys') and 'parts' not in audit:
                transfers.append(i)
    # A third namesake (e.g. 香車 abbreviated to きやう) can depend on
    # both redirects of an independently verified pair (京 and 卿).
    # Exclude conditional moves, incomplete pairs and multi-entry splits.
    if transfers and any(i.get('disjoint_homonyms') for i in items):
        from .genkai_reconciliation import finalize_transfers
        for i in finalize_transfers(transfers,lambda *_:None):
            moves[i['redirect']['previous_id']].append(i['detail'])
    result=[]
    for item in items:
        conflicts=item.pop('disjoint_homonyms',[])
        if conflicts:
            current=item['detail']['headword_index']['entry_id']
            valid=all(len(moves[old])==1 and moves[old][0]['headword_index']['entry_id']!=current
                      and moves[old][0]['headword']!=item['detail']['headword']
                      for old in conflicts)
            if not valid:
                hold(item['record'],'existing_publication_conflict',conflicts)
                continue
        result.append(item)
    return result


def check_partition_pairs(items, pairs, hold):
    """A merged OCR row can end at one or both homonymous columns.

    A preceding entry normally receives the redirect. For a shared donor
    require both columns and any explicitly listed, unambiguous trailing entries.
    """
    by_key = {i['detail']['headword_index']['entry_id']:i for i in items}
    result = []
    for item in items:
        key = item['detail']['headword_index']['entry_id']
        if key in pairs and 'partition' in item:
            pair = pairs[key]
            if len(pair['parts']) != 2:
                hold(item['record'], 'unsupported_homonym_partition')
                continue
            first,second = (p['index_id'] for p in pair['parts'])
            sibling = by_key.get(second)
            audit = item['partition']
            if 'shared_donor' in pair:
                tail = pair.get('partition_tail', [])
                keys = [first, second, *tail]
                if (audit['parts'] != keys or 'transfer' in audit
                        or len(set(keys)) != len(keys) or any(k in pairs for k in tail)
                        or audit['previous_id'] != pair['shared_donor']
                        or 'single_donor' in pair or 'no_donor' in pair
                        or not all(pairs.get(k) == pair for k in (first, second))
                        or not all(by_key.get(k, {}).get('partition') == audit
                                   and 'redirect' not in by_key[k] for k in keys)):
                    hold(item['record'], 'incomplete_ordered_pair', [audit['previous_id']])
                    continue
                result.append(item)
                continue
            # 愚息 + 具足 + 具足. The two headings have independently
            # checked column order. Neither may take the old row's ID.
            if (len(audit['parts']) == 3 and audit['parts'][1:] == [first, second]
                    and audit['parts'][0] not in pairs and 'single_donor' not in pair
                    and 'transfer' not in audit and pairs.get(first) == pairs.get(second)
                    and all(by_key.get(k, {}).get('partition') == audit
                            and 'redirect' not in by_key[k] for k in audit['parts'])):
                result.append(item)
                continue
            if (key != first or 'single_donor' in pair or 'transfer' in audit
                    or len(audit['parts']) != 2 or audit['parts'][-1] != key
                    or audit['parts'][0] in pairs or pairs.get(second) != pair
                    or not sibling or 'redirect' in sibling or 'partition' in sibling):
                hold(item['record'],'incomplete_ordered_pair',[audit['previous_id']])
                continue
        result.append(item)
    return result


def publication_plan(records, existing, snapshot, catalog):
    from .genkai_misbindings import plan_repairs
    from .genkai_reflow import plan_columns
    from .genkai_supplement import bind_supplement
    if 'margin_review' in snapshot:
        # select_margin_record pins a single unpublished record. Other column
        # groups on this spread have already been committed and must not replay.
        check, = snapshot['margin_review']['checks'].values()
        if len(records)!=1 or records[0]['record_sha256']!=check['record_sha256']:
            raise ValueError('Unexpected margin prediction')
        return _publication_plan(records, existing, snapshot, catalog)
    supplemental={(p['page'],s['start'],s['end']):(p,s) for p in snapshot['pages']
                  for s in p.get('lineage',{}).get('slots',[]) if s.get('supplement')}
    if not supplemental:
        def reconcile(entries, rows, run, index):
            return plan_repairs(_publication_plan, entries, rows, run, index)
        return plan_columns(reconcile, records, existing, snapshot, catalog)
    indexed=[]; other=[]
    for r in records:
        span,=r['source_segments']
        target=supplemental.get((span['page'],span['char_start'],span['char_end']))
        if target:
            other.append((r,*target))
        else:
            indexed.append(r)
    items,errors=plan_repairs(_publication_plan,indexed,existing,snapshot,catalog)
    for record,page,slot in other:
        item=bind_supplement(record,page,slot,existing,snapshot,catalog)
        if item:
            items.append(item)
        else:
            errors.append(dict(source_entry_key=record['source_entry_key'],reason='unverified_supplement'))
    if len({i['detail']['id'] for i in items})!=len(items):
        raise ValueError('Supplement and existing item have the same public identity')
    order={r['source_entry_key']:i for i,r in enumerate(records)}
    return sorted(items,key=lambda i:order[i['record']['source_entry_key']]),errors


def distinct_tier_heading(columns, entries, page, boxes):
    """Check homonyms with different TSV tiers against the inspected scan."""
    from .genkai_reconciliation import review_spec
    from .printed_layout import CONFIG, tier_position
    ref = page['lineage']
    spec = review_spec(page['page'])
    pins = spec.get('tier_headings', {}).get(columns[0]['index_id'])
    if (not pins or len(pins) != len(columns) or spec.get('source_id') != '992954'
            or spec.get('status') != 'ai_unreviewed' or spec.get('page') != page['page']
            or spec.get('image_sha256') != ref['image_sha256']):
        return None
    layout = json.loads(CONFIG.read_bytes())['992954']
    scan = str(page['page'])
    if layout['images'].get(scan) != ref['image_sha256']:
        return None
    leaves = layout['spreads'][scan]
    previous, last_tier, last_page = -1, -1, None
    match = None
    continuation = pins[0].get('continues_in')
    if continuation:
        # A heading can start at the end of a tier, with its final senses
        # immediately to the right of another homograph in the next tier.
        if len(columns) != 2:
            return None
        first, second = columns
        if (first['hold'] or pins[1].get('held', '') != second['hold']
                or (second['hold'] and boxes != first['ocr_boxes'])
                or page['raw_text'][first['end']:second['start']] != '\n\n'
                or second['start'] != first['end'] + 2
                or ref['slots'].index(second) != ref['slots'].index(first) + 1):
            return None
    for slot, pin in zip(columns, pins, strict=True):
        key = slot['index_id']
        loc = entries[key]['row']['底本所在']
        start, end = slot['start'], slot['end']
        if (pin.get('index_id') != key or pin.get('location') != loc or not loc
                or pin.get('boxes') != slot['ocr_boxes'] or not pin.get('note')
                or pin.get('quote_sha256') != digest(page['raw_text'][start:end].encode())
                or (slot['hold'] and not continuation) or start < previous or not start < end):
            return None
        positions = [tier_position(ref['ocr_regions'][i], leaves) for i in slot['ocr_boxes']]
        if not positions or any(p is None for p in positions):
            return None
        tier = positions[0][0]
        if continuation and slot is first:
            ids = slot['ocr_boxes']
            split = len(ids) - len(continuation)
            regions = ref['ocr_regions']
            if (split <= 0 or not second['ocr_boxes'] or ids[split:] != continuation
                    or any(p[0] != tier + 1 for p in positions[split:])
                    or min(regions[i][2] for i in continuation) <= max(regions[i][4] for i in second['ocr_boxes'])):
                return None
            positions = positions[:split]
        # The two 日 headings on 500 straddle the gutter, 0846c to 0847a.
        next_leaf = (continuation and last_tier == 2 and tier == 3
                     and last_page.isdecimal() and loc[:-1].isdecimal()
                     and int(loc[:-1]) == int(last_page) + 1)
        if (loc[-1] != 'abc'[tier % 3] or any(p[0] != tier for p in positions)
                or (continuation and slot is second and tier != last_tier + 1)
                or slot['category'] != ('右頁','左頁')[tier // 3] + '上中下'[tier % 3] + '段'
                or tier <= last_tier or (last_page is not None and not next_leaf and
                    (loc[:-1] != last_page or tier // 3 != last_tier // 3))):
            return None
        previous, last_tier, last_page = end, tier, loc[:-1]
        if boxes == slot['ocr_boxes']:
            match = slot
    return match


def distinct_printed_heading(record, keys, entries, page):
    """Distinguish headings by printed variants or explicitly audited TSV tiers."""
    ref = page.get('lineage', {})
    image = record.get('image_reference', {})
    if (len(keys) < 2 or not ref.get('image_sha256')
            or image.get('image_sha256') != ref['image_sha256']
            or len(record['source_segments']) != 1):
        return None
    columns = [s for s in ref.get('slots', []) if s.get('index_id') in keys]
    if [s['index_id'] for s in columns] != keys:
        return None
    headings = []
    used = set()
    for key, slot in zip(keys, columns, strict=True):
        fields = slot['expected_fields']
        spelling = fields['headword'] + fields.get('variants', [])
        if (spelling != printed_headwords(entries[key], ref['image_sha256'])
                or not slot['ocr_boxes'] or used.intersection(slot['ocr_boxes'])):
            return None
        used.update(slot['ocr_boxes'])
        headings.append(spelling)
    printed = [v['text'] for k in ('headword','variants') for v in record['fields'].get(k, [])]
    if all(h == printed for h in headings):
        slot = distinct_tier_heading(columns, entries, page, image.get('ocr_boxes'))
        if not slot:
            from .genkai_homonyms import numbered_equivalent_heading
            slot = numbered_equivalent_heading(record, columns, entries, page)
        if not slot or record['source_segments'][0].get('ocr_ranges') != slot['ocr_ranges']:
            return None
    elif headings.count(printed) == 1 and any(len(h) > 1 for h in headings):
        slot = columns[headings.index(printed)]
    else:
        return None
    span, = record['source_segments']
    a, b = slot['start'], slot['end']
    if (slot['hold'] or span['page_id'] != page['id'] or image.get('ocr_boxes') != slot['ocr_boxes']
            or (span['char_start'], span['char_end']) != (a,b)
            or page['raw_text'][a:b] != record['raw_text']):
        return None
    return slot['index_id']


def distinct_variant_siblings(record, entry, by_match, entries, page):
    """A unique main spelling may share a variant with a separate column (品・科 / 科)."""
    key = entry['key']
    siblings = set()
    for variant in record['fields'].get('variants', []):
        match = (entry['page'], entry['reading'], variant['text'], entry['part_of_speech'])
        keys = by_match.get(match, [])
        if key in keys and len(keys) > 1 and distinct_printed_heading(record, keys, entries, page) == key:
            siblings.update(set(keys) - {key})
    return siblings


def verified_spelling_source(record, entry, printed, pages):
    """A printed variant must belong to this index row on its opening scan."""
    ref = pages[entry['page']]['lineage']
    evidence = record.get('image_reference', {})
    spans = record['source_segments']
    joined = ref.get('joined')
    if joined:
        parts = joined['parts']
        if (len(spans) != 2 or len(parts) != 2 or parts != evidence.get('parts')
                or joined['index_id'] != entry['key'] or joined['headword'] != printed
                or evidence.get('index_id') != entry['key'] or parts[0]['page'] != entry['page']
                or parts[1]['page'] != next_spread(entry['page'])
                or joined['reading_sha256'] != evidence.get('transcription_sha256')
                or digest(record['raw_text'].encode()) != joined['reading_sha256']):
            return False
        for part, span in zip(parts, spans, strict=True):
            page = pages.get(part['page'])
            if (not page or page['lineage'].get('joined') != joined
                    or part['image_sha256'] != page['lineage']['image_sha256']
                    or span['page_id'] != page['id'] or span['page'] != part['page']
                    or span['raw_text'] != part['text'] or span['ocr_ranges'] != part['ocr_ranges']
                    or page['raw_text'] != part['text']):
                return False
        return record['raw_text'] == ''.join(part['text'] for part in parts)
    if len(spans) != 1 or evidence.get('image_sha256') != ref['image_sha256']:
        return False
    span = spans[0]
    return any(s['index_id'] == entry['key'] and s['headword'] == printed and not s['hold']
               and (s['start'], s['end']) == (span['char_start'], span['char_end'])
               for s in ref['slots'])


def finalize_image_groups(grouped, pairs, hold):
    """A transfer from the second homograph depends on both columns."""
    from .genkai_reconciliation import finalize_transfers
    from .genkai_homonyms import complete_pairs
    checked = finalize_transfers(grouped, hold)
    complete = complete_pairs(checked, pairs, hold)
    # A rejected pair can strand its neighbour (代・代 → 城, 331).
    if len(complete) < len(checked):
        return finalize_transfers(complete, hold)
    return complete


def verified_header_owners(existing, public_by_key, index_by_key, unique_records, pages):
    """Identify legacy kana rows already accounted for by a distinct printed header.

    For example the OCR label にき on 457 covers 二季, not the earlier
    日記 cross-reference. Neither the header nor its source is moved.
    """
    from .genkai_reconciliation import reviewed_overlap
    by_id = {row['id']: row for row in existing}
    owners = {}
    for key, rows in public_by_key.items():
        if len(rows) != 1 or key not in unique_records:
            continue
        owner, = rows
        header = owner['headword_index'].get('header_binding', {})
        old = by_id.get(header.get('legacy_entry_id'))
        if not old or header.get('policy') != 'header-v1' or 'headword_index' in old:
            continue
        entry = index_by_key[key]
        record = unique_records[key]
        head = record['fields']['headword'][0]['text']
        if (header.get('legacy_extraction_id') != old.get('extraction_id')
                or not index_matches_public(entry, owner)
                or head != header.get('matched_headword') or head == old['headword']
                or entry['reading'] != old['reading'] or entry['part_of_speech'] != old['part_of_speech']
                or len(owner['senses']) != 1 or len(old['senses']) != 1):
            continue
        sense, = owner['senses']
        gloss = sense['definition_original']
        if (not gloss or not header.get('header') or not header['header'].endswith(head)
                or header['header'] + gloss != old['original_text']
                or [f['text'] for f in record['fields']['definition']] != [gloss]):
            continue
        page = pages[entry['page']]
        audit = reviewed_overlap(old, record, entry, page)
        if not audit or any(k in audit for k in ('transfer', 'margin', 'additional_ocr_fragments')):
            continue
        spans = record['source_segments'][0]['ocr_ranges']
        offsets = [(s['char_start'], s['char_end']) for s in spans]
        if not offsets or any(b != c for (_, b), (c, _) in zip(offsets, offsets[1:])):
            continue
        a, b = offsets[0][0], offsets[-1][1]
        citations = sense['citations']
        if (page['lineage']['ocr'][a:b] == old['original_text']
                and [(c['source_id'], c['page'], c['span_start'], c['span_end'], c['quote'])
                     for c in citations] == [('992954',entry['page'],b-len(gloss),b,gloss)]):
            owners[old['id']] = key
    return owners


def _publication_plan(records, existing, snapshot, catalog):
    from .publication import public_detail, extracted_senses, ocr_intersects, reading_key, entry_citations
    from .genkai_reconciliation import (reviewed_overlap, partition_member, finalize_partitions,
                                       review_spec, retained_prefix_matches)
    pages={p['page']:p for p in snapshot['pages']}
    withheld={n:review_spec(n).get('holds',{}) for n in pages}
    if (snapshot['parameters']['profile']['dictionary'] != 'genkai' or catalog['version'] != '202510'):
        raise ValueError('Structured index identity mismatch')
    index_by_key = {e['key']:e for e in catalog['entries']}; by_match = defaultdict(list)
    for e in catalog['entries']:
        if e['page'] not in pages:
            continue
        ref=pages[e['page']].get('lineage',{})
        reading = printed_reading(e, ref.get('image_sha256'))
        pos = printed_pos(e, ref.get('image_sha256'))
        for h in set(image_spellings(e,ref.get('image_sha256'))):
            by_match[(e['page'], reading, h, pos)].append(e['key'])
    candidates = {r['source_entry_key']: by_match.get(record_match_key(r), []) for r in records}
    distinct = {}
    from .genkai_homonyms import final_homographs, matching_final_sibling
    final_pairs = {}
    for record in records:
        source = record['source_entry_key']
        keys = candidates[source]
        if len(keys) == 1 and record['fields'].get('variants'):
            entry = index_by_key[keys[0]]
            distinct[keys[0]] = distinct_variant_siblings(
                record, entry, by_match, index_by_key, pages[entry['page']])
        if len(keys) > 1:
            page = pages[index_by_key[keys[0]]['page']]
            key = distinct_printed_heading(record, keys, index_by_key, page)
            if not key:
                result = final_homographs(record, keys, index_by_key, pages)
                if result:
                    key, final_pairs[key] = result
            if key:
                candidates[source] = [key]
                distinct[key] = set(keys) - {key}
    from .genkai_homonyms import ordered_pairs
    pairs = ordered_pairs(records, candidates, pages, index_by_key)
    uses = Counter(k for keys in candidates.values() for k in keys)
    unique_records = {keys[0]: r for r in records
                      if len(keys := candidates[r['source_entry_key']]) == 1 and uses[keys[0]] == 1}
    public_by_key = defaultdict(list)
    for d in existing:
        if 'headword_index' in d: public_by_key[d['headword_index']['entry_id']].append(d)
    header_owners = verified_header_owners(existing, public_by_key, index_by_key, unique_records, pages)
    page_texts = {p['page']:p.get('printed_layout',p.get('lineage',{})).get('ocr',p['raw_text']) for p in snapshot['pages']}
    accepted = []; errors = []
    def hold(record, reason, ids=()):
        errors.append({'source_entry_key':record['source_entry_key'], 'reason':reason, 'existing_ids':sorted(ids)})
    for record in records:
        keys = candidates[record['source_entry_key']]
        if not record['fields'].get('definition'):
            hold(record, 'index_definition_not_extracted'); continue
        if len(keys) != 1 or uses[keys[0]] != 1:
            hold(record, 'index_match_not_unique'); continue
        entry = index_by_key[keys[0]]; targets = public_by_key[entry['key']]
        if entry['key'] in withheld.get(entry['page'],{}):
            hold(record,'image_transcription_incomplete'); continue
        if len(targets) != 1 or not index_matches_public(entry, targets[0]):
            hold(record, 'public_index_missing_or_conflicting', [d['id'] for d in targets]); continue
        base = targets[0]; prior = base.get('machine_extraction')
        pair = pairs.get(entry['key'])
        if pair and base['senses'] and not prior:
            hold(record, 'existing_publication_conflict', [base['id']]); continue
        if prior and (prior['source_entry_key'] != record['source_entry_key'] or
                      prior['record_sha256'] != record['record_sha256'] or
                      prior.get('index_binding', {}).get('entry_id') != entry['key']):
            hold(record, 'existing_publication_conflict', [base['id']]); continue
        # Existing OCR meanings remain authoritative. A different segmentation
        # cannot be attached to them merely because the heading happens to match.
        page = pages.get(entry['page'])
        reading, printed, pos = record_match_key(record)[1:]
        if pos != entry['part_of_speech'] and not verified_spelling_source(record,entry,printed,pages):
            hold(record,'unverified_image_pos'); continue
        if reading != entry['reading'] and not verified_spelling_source(record,entry,printed,pages):
            hold(record,'unverified_image_reading'); continue
        if printed not in entry['headwords'] and not verified_spelling_source(record,entry,printed,pages):
            hold(record,'unverified_image_spelling'); continue
        audit = reviewed_overlap(base,record,entry,page,margin_review=snapshot.get('margin_review')) if base['senses'] and not prior else None
        resegmented = not prior and (bool(audit) or verified_headword_split(base,record,page_texts))
        if not prior and not resegmented and base['senses'] and (base['original_text'] != record['raw_text'] or
                not ocr_intersects(base, record, page_texts, '992954')):
            hold(record, 'existing_publication_conflict', [base['id']]); continue
        overlaps = []
        disjoint = []
        redirect = None
        for other in existing:
            if other['id'] == base['id']: continue
            same_word = (other['headword'] in entry['headwords'] and
                reading_key(other.get('reading'), 'genkai') in (entry['reading'], reading) and
                other.get('part_of_speech') == entry['part_of_speech'] and
                any(c['source_id']=='992954' and c['page']==entry['page'] for c in entry_citations(other)))
            intersects=ocr_intersects(other, record, page_texts, '992954')
            if same_word and not intersects:
                if other['id'] in header_owners and header_owners[other['id']] != entry['key']:
                    continue
                sibling = other.get('headword_index',{}).get('entry_id')
                if (sibling in distinct.get(entry['key'], ())
                        and index_matches_public(index_by_key[sibling], other)):
                    boundary = final_pairs.get(entry['key'])
                    if not other['senses'] or (boundary and matching_final_sibling(other, boundary)):
                        continue
                if pair and other.get('headword_index',{}).get('entry_id') in {
                        part['index_id'] for part in pair['parts']}:
                    continue
                if (pair and pair.get('single_donor', {}).get('previous_id') == other['id']
                        and pair['single_donor']['index_id'] != entry['key']):
                    # complete_pairs requires the pinned sibling to actually absorb it.
                    continue
                disjoint.append(other['id'])
                continue
            if intersects:
                check = reviewed_overlap(other,record,entry,page,margin_review=snapshot.get('margin_review'))
                if check and 'published_tail' in check:
                    tail = check['published_tail']
                    if not any(d['id'] == tail['entry_id'] and d['senses']
                               and d.get('headword_index', {}).get('entry_id') == tail['index_id']
                               and d.get('machine_extraction', {}).get('record_sha256') == tail['record_sha256']
                               and d['machine_extraction']['run_id'] == tail['run_id'] for d in existing):
                        check = None
                if not check:
                    check=partition_member(other,record,entry,page)
                if check and not redirect and not prior and not base['senses'] and 'headword_index' not in other:
                    redirect = check
                else:
                    overlaps.append(other['id'])
        transfer=(redirect or audit or {}).get('transfer')
        receiving=transfer and transfer.get('recipient_part', transfer['keys'][1])==entry['key']
        # A recipient may also have a separate namesake. Verify that row's
        # independent destination before finalizing either side of the move.
        separate=redirect and not pair and (
            ('parts' in redirect and not transfer) or
            (disjoint and (not transfer or (receiving and 'parts' not in redirect))
             and redirect.get('disjoint_homonyms')==sorted(disjoint)))
        # Two separate OCR rows can share the exact same spelling, reading
        # and POS. Defer just the pinned sibling to complete_pairs, which
        # checks the reciprocal move and rejects either missing half.
        # On 380 the two kana-only たて also share a legacy spelling
        # with 干. Check its separate destination before complete_pairs.
        independent = pair_namesakes(pair, redirect, disjoint)
        # Both さく cross-references (268) lack legacy rows. Their namesakes
        # must still resolve to independently audited redirects for 作 and 柵.
        kana_pair = pair and (pair.get('single_donor') or not redirect)
        if (disjoint and (kana_pair or (not pair and not redirect)) and not prior and not base['senses']
                and not overlaps and page and 'lineage' in page):
            from .genkai_reconciliation import separate_kana_entry
            namesakes = {d['id']: d for d in existing if d['id'] in disjoint}
            separate = separate_kana_entry(page, record, entry['key'], namesakes, unique_records)
        if not separate and independent is None:
            overlaps+=disjoint
        retained = None
        if (len(overlaps) == 1 and not disjoint and not pair and not audit and not redirect
                and (prior or not base['senses']) and entry['page'] in (475, 478, 501, 532)):
            old, = [o for o in existing if o['id'] == overlaps[0]]
            if retained_prefix_matches(page, record, entry['key'], old):
                spec = review_spec(entry['page'])
                retained = (spec['retained_prefix'] if entry['page'] == 475
                            else spec['retained_prefixes'][entry['key']])
        if overlaps and not receiving and not retained:
            hold(record, 'existing_publication_conflict', overlaps); continue
        detail = public_detail(record, snapshot, base)
        if retained:
            detail['machine_extraction']['retained_prefix'] = retained
        # An overlapping split is checked as a group before any redirect.
        # The second of two fully pinned columns may have picked up
        # one ruby from the following independently cited entry.
        outgoing = (pair and transfer and redirect and not disjoint
                    and set(pair) == {'regions', 'parts', 'note'}
                    and len(pair['parts']) == 2
                    and pair['parts'][1]['index_id'] == entry['key'] == transfer['keys'][0]
                    and transfer['keys'][1] not in pairs
                    and set(transfer) == {'keys', 'box', 'quote', 'xyxy', 'note'}
                    and 'parts' not in redirect)
        if pair and (overlaps or (transfer and not outgoing)):
            hold(record,'existing_publication_conflict',overlaps); continue
        if audit or redirect:
            detail['machine_extraction']['image_correction'] = audit or redirect
        if resegmented:
            detail['machine_extraction']['previous_ocr_senses']=detail['senses']
        added_senses = not base['senses'] or resegmented
        if added_senses:
            detail['senses'] = extracted_senses(record, snapshot['pages'][0]['source'])
            detail['publication_status'] = 'provisional'
        detail['headword_index']['definition_status'] = 'linked_ocr'
        detail['machine_extraction'].setdefault('index_binding', {
            'entry_id':entry['key'], 'version':catalog['version'], 'tsv_sha256':catalog['sha256'],
            'policy':'same_head_page_headword_reading_pos_reciprocal_v1',
            'matched_headword':record['fields']['headword'][0]['text'],
            'matched_reading':entry['reading'], 'matched_part_of_speech':entry['part_of_speech'],
            'page':entry['page']})
        if pos != entry['part_of_speech']:
            detail['machine_extraction']['index_binding'].update(
                policy='reviewed_image_pos_v1', printed_part_of_speech=pos,
                image_sha256=page['lineage']['image_sha256'])
        if reading != entry['reading']:
            detail['machine_extraction']['index_binding'].update(
                policy='reviewed_image_reading_v1', printed_reading=reading,
                image_sha256=page['lineage']['image_sha256'])
        if printed not in entry['headwords']:
            detail['machine_extraction']['index_binding'].update(
                policy='reviewed_image_spelling_v1',
                index_spelling=index_spelling(entry,page['lineage']['image_sha256'],printed),
                image_sha256=page['lineage']['image_sha256'])
        if entry['key'] in distinct:
            detail['machine_extraction']['index_binding'].update(
                printed_headwords=printed_headwords(entry,page['lineage']['image_sha256']))
        if entry['key'] in final_pairs:
            detail['machine_extraction']['index_binding'].update(
                policy='same_tier_continuation_v1', final_homographs=final_pairs[entry['key']])
        if pair and len(pair['parts']) == 4:
            detail['machine_extraction']['index_binding'].update(
                policy='same_tier_image_order_quartet_v1', ordered_quartet=pair)
        elif pair and len(pair['parts']) == 3:
            detail['machine_extraction']['index_binding'].update(
                policy='same_tier_image_order_triple_v1', ordered_triple=pair)
        elif pair:
            detail['machine_extraction']['index_binding'].update(
                policy='same_tier_image_order_pair_v1', ordered_pair=pair)
        if entry['key'] == _MANROKU:
            if (printed != 'まんろく' or detail['extraction_id'] != _MANROKU
                    or detail['machine_extraction']['index_binding'].get('index_spelling') != _MANROKU_CELL
                    or record['raw_text'] != 'まんろく(名)眞準ノ音便、準ノ正シキヿ。'):
                raise ValueError('Unexpected Genkai kana-only reading')
            detail['headword'] = printed
            detail['forms'] = [f for f in detail['forms'] if f != dict(type='headword', text=_MANROKU_CELL)]
        accepted.append({'record':record, 'detail':detail, 'bound':True, 'added_senses':added_senses})
        if entry['key'] == _MANROKU and not prior:
            accepted[-1]['index_heading_correction'] = _MANROKU_CELL
        if kana_pair and disjoint and separate:
            # The two kana-only さい columns have separate namesakes, including
            # two 才. Check those redirects only after all pairs are complete.
            accepted[-1]['kana_owners'] = namesakes.keys()
        if redirect:
            accepted[-1]['partition' if 'parts' in redirect else 'redirect'] = redirect
            if (separate and disjoint and not pair and not transfer and 'parts' not in redirect
                    and redirect.get('partition_namesakes') == sorted(disjoint)):
                accepted[-1]['partition_namesakes'] = disjoint
            elif separate and disjoint and not kana_pair:
                accepted[-1]['disjoint_homonyms']=disjoint
            if independent:
                accepted[-1]['disjoint_homonyms'] = independent
        if receiving:
            accepted[-1]['overlaps']=overlaps
        if transfer and not redirect:
            accepted[-1]['indexed_transfer']=audit
    checked=check_partition_pairs(disambiguate_partitions(accepted,hold),pairs,hold)
    grouped=finalize_partitions(checked,hold)
    accepted = finalize_image_groups(grouped, pairs, hold)
    owners = {i['redirect']['previous_id'] for i in accepted
              if 'redirect' in i and 'kana_owners' not in i}
    rejected = {part['index_id'] for i in accepted if 'kana_owners' in i
                and not owners.issuperset(i['kana_owners'])
                for part in pairs[i['detail']['headword_index']['entry_id']]['parts']}
    result = []
    # A kana abbreviation (籐 on 428) can share a legacy spelling with a
    # merged row. Only count its redirect after every child has survived.
    resolved = {i['redirect']['previous_id']: i for i in accepted
                if 'redirect' in i and 'partition_namesakes' not in i
                and 'transfer' not in i['redirect'] and 'kana_owners' not in i
                and i['detail']['headword_index']['entry_id'] not in pairs}
    for item in accepted:
        namesakes = item.pop('partition_namesakes', [])
        if namesakes:
            head = item['detail']['headword']
            if any(old not in resolved or resolved[old]['detail']['headword'] == head
                   or any(t['headword'] == head for t in resolved[old]['redirect'].get('targets', []))
                   for old in namesakes):
                hold(item['record'], 'existing_publication_conflict', namesakes)
                continue
        item.pop('kana_owners',None)
        if item['detail']['headword_index']['entry_id'] in rejected:
            hold(item['record'],'incomplete_ordered_pair')
        else:
            result.append(item)
    return result, errors
