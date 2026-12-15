"""Fork a failed run without altering its evidence or recharging valid windows."""
import json

from ..storage import digest, canonical, save_immutable
from .corpus import windows
from .genkai_numbers import SENSE_NUMBERS
from .image_page import verify_responses
from .runtime import ROOT, execute, plan_run, read_run, run_lock

RETRY_PROMPT = """入力は縦書き辞書の途中から始まり途中で終わる未校正OCR断片。隣の語を結合せず、全文を引用できる完全な辞書項目を探す。entryは読みから次の見出し直前まで原文通り。漢字見出しはheadword、先頭のかなはreading、丸括弧の品詞はpart_of_speech、番号別の語義はdefinition、〔〕内はannotations。headwordだけが文字列、他は個々の原文の配列。原文中の文字を直さない。欠落した情報を推測しない。該当する完全な項目が無い場合は空のextractions配列を返す。例文の転記、プログラム、説明文は禁止。"""


IMAGE_PROMPT = """縦組の古辞書『言海』の本文を、必ず末尾まで全項目に分解。entryは先頭の仮名から次の項目の直前まで、完全にそのまま引用。各項目の最初の丸括弧より前のひらがな（-も含む）がreading。最初の丸括弧内の文字列全体がpart_of_speech。「【」と「】」があれば中の表記がheadword、なければreadingと同じかなをheadwordにもそのまま複写。語義内の漢語を見出しにしないこと。definitionには、品詞と墨付き括弧の後の文章全体を、〔〕内の注や「」の例、句読点、末尾の漢語まで含める。(一)(二)などは番号を除き別々の語義。項目が複数なら必ず全てを個別のentryに分け、出力のentryの連結が入力全文と同じになるようにする。例示語を混ぜない。"""


def retry_examples(profile):
    # 992954/97, left leaf, middle tier.
    text='いさむ(自動・規・一)【勇】氣張リテ、進ミ向フ。心ニ勢ヒ起ル。'
    entry=dict(extraction_class='entry',extraction_text=text,attributes=dict(
        reading=['いさむ'],headword='勇',definition=['氣張リテ、進ミ向フ。心ニ勢ヒ起ル。'],
        part_of_speech=['自動・規・一']))
    return [dict(page=97,source_url=profile['examples'][0]['source_url'],xywh=[1101,1220,144,835],
                 text=text,extractions=[entry])]


SLOT_PROMPT = """画像で範囲を確認した『言海』の翻刻を解析する。entryは全角半角や句読点も含め、与えた文字列の先頭から末尾まで一字も変えずに引用。冒頭の仮名（ハイフンを含む）をreadingの配列に入れ、直後の丸括弧から品詞と活用を中点ごとpart_of_speechの配列に入れる。headwordは墨付き括弧【】の中の語。墨付き括弧がなければ必ず冒頭の仮名をハイフンごとそのままheadwordにも複写する。definitionはその後の語釈全文。用例「」、最後の同義語まで全て残す。番号(一)(二)があれば番号を除いて別々の配列要素とする。何も補わない。"""


FRAMED_PROMPT = """『言海』の漢字見出しをもつ一項目。entryは入力全文をそのまま一度だけ引用。headwordは【と】の間に印刷された表記だけ。冒頭の仮名はreadingだけに入れ、ハイフンも残す。part_of_speechは最初の丸括弧の中全体。definitionは】の直後から末尾までの全文。番号(一)(二)等だけを取り除き番号ごとに一要素とする。参照先の注記や用例は直前の語義に括弧ごと含める。補完や書き換えは禁止。"""


NOTES_PROMPT = """日本の古辞書一項目を解析。entryは入力の全文を一字も変えずに引用。headwordは【】の中の文字列だけ、readingは冒頭の仮名（-も含む）、part_of_speechは最初の括弧の中。definitionには】の次の文字から最終文字までを一字も省略せずコピー。末尾の括弧付きの注釈や参照指示、かぎ括弧の用例も語義の一部なので必ずそのまま含める。語義を分けてよいのは番号(一)(二)などがある場合だけで、その番号は取り除く。それ以外は必ず配列の要素を一つにする。句点、括弧、用例で区切らない。推測禁止。"""
TWO_SENSE_PROMPT = """『言海』の一項。entryに入力全文を正確に複写する。readingは冒頭の仮名、part_of_speechは最初の括弧内、headwordは【】内。definition は必ず長さ2の文字列配列。第1要素は(一)の直後の一文字から(二)の直前まで。〔で始まる場合は〔から複写する。第2要素は(二)直後から入力の最終文字まで。末尾が ) の場合は ) まで全部複写する。〔注〕と(注)は前後の括弧も含めて必ずその位置に残す。注を省いたり独立した要素にしたりしない。出力前に(一)と第1要素と(二)と第2要素を連結し、】の後の全文に完全一致することを確認。補完禁止。"""
NUMBERED_VARIANTS_PROMPT=(
    '一件の全文をentryに複写。二つの語義がある。definitionは必ず二要素の配列とする。'
    '第一要素は(一)の直後から(二)直前まで、第二要素は(二)の直後から最後の文字まで。'
    '番号を含めない。引用例は第二要素の一部である。冒頭の仮名がreading、最初の丸括弧内がpart_of_speech。'
    '【】の中がheadword。〈〉の中を中点で分割し、出現順でvariantsに列挙。原文の改変、補完禁止。')
SLOT_PROMPTS=(SLOT_PROMPT,FRAMED_PROMPT,NOTES_PROMPT,TWO_SENSE_PROMPT,NUMBERED_VARIANTS_PROMPT)
KANA_PROMPT = """『言海』の仮名見出し一項目。entryは入力全文をそのまま一字も変えずに引用。headwordは冒頭から最初の ( の直前までのかなとハイフン。readingはこの同じ表記を配列に入れる。最初の丸括弧の中の文字列がpart_of_speech。その後の全文がdefinition。〔〕内は語源などの注であり見出しには絶対に使わず、括弧ごと語義に含める。番号(一)(二)等だけを外し語義ごとに配列に分ける。例、参照指示、最後の同義語や句読点も残す。補完しない。"""


KANA_NOTES_PROMPT = """仮名だけが見出しの『言海』一項目を全文引用。entryは入力の完全な複写。最初の ( の左をハイフンごとheadwordとreadingに複写し、括弧内全体をpart_of_speechとする。その直後から最後までが語義。(一)(二)などがあれば番号を除いて番号ごとにdefinition配列を分割。番号がなければ必ず一要素で、〔から〕までの注も含め一続きに転記する。句点では区切らない。語句も記号も足さず削らない。"""


class NoRetryIntervals(ValueError):
    """The next prompt has no eligible missing fields."""


def two_sense_notes(text):
    framed='】(一)' in text or (
        text.count('】〔')==text.count('〕(一)')==1 and text.index('】〔')<text.index('〕(一)'))
    return (framed and text.count('(一)')==text.count('(二)')==1 and
            text.index('(一)')<text.index('(二)') and '(三)' not in text
            and ('〔' in text or text.endswith(')')))


def annotated_pair(text):
    return two_sense_notes(text) and '】〔' in text and '〕(一)' in text and text.endswith(')')


def kana_gloss(text):
    return ('【' not in text and '】' not in text and '(一)' not in text
            and text.count(')〔')==text.count('〔')==text.count('〕')==1
            and text.index(')〔')<text.index('〕')<len(text)-1)


def kana_gloss_retry():
    from .corpus import load_profile
    from .genkai_continuation import annotated_verb_example
    example=annotated_verb_example(load_profile('genkai'),[])
    fields=example['extractions'][0]['attributes']
    # In the unnumbered spread profile the introductory note is part
    # of the verbatim definition, unlike the joined-page profile.
    fields['definition'][0]=fields.pop('annotations')[0]+fields['definition'][0]
    return dict(examples=[example],prompt=(
        'entryは全文を一回だけ複写。最初の丸括弧より前がheadwordとreading。丸括弧内はpart_of_speech。'
        'definitionは長さ1の配列。最初の〔から最後の文字までを完全に複写する。'
        '先頭は必ず開き括弧の〔。閉じ括弧の〕とその後の説明も含めて一続きの語釈とする。'))


def variant_frame(text):
    return (text.count('【')==text.count('】')==text.count('〈')==text.count('〉')==1
            and '】〈' in text and text.index('【')<text.index('】〈')<text.index('〉'))


def variant_retry():
    # Printed variants: 992954/97, p.54, right middle tier.
    text='いこ-ふ(自動・規・一)【息】〈憩〉息ヲ繼ガムト休ム。休息ス。'
    example=dict(page=97,source_url='https://dl.ndl.go.jp/pid/992954/1/97',
        xywh=[3183,1234,125,823],text=text,extractions=[dict(extraction_class='entry',
            extraction_text=text,attributes=dict(headword='息',variants=['憩'],reading=['いこ-ふ'],
                part_of_speech=['自動・規・一'],definition=['息ヲ繼ガムト休ム。休息ス。']))])
    return dict(prompt='一項目の全文をentryにそのまま複写する。先頭の仮名はreading、括弧内がpart_of_speech。'
        '【】内の第一表記だけをheadword、〈〉内の残りの各表記を中点で分割して順にvariantsに引用する。'
        '〉以降の全文はdefinition。番号があれば番号だけを除き語義ごとに分け、句読点や用例も全て残す。補完禁止。',
        examples=[example],schema_fields=['headword','variants','reading','part_of_speech','definition'],
        required_fields=['variants'])


def three_senses(text):
    markers=('(一)','(二)','(三)')
    return ('】(一)' in text and '(四)' not in text and all(text.count(m)==1 for m in markers)
            and text.index('(一)')<text.index('(二)')<text.index('(三)'))


def variant_sense_count(text):
    """Route an inspected passage to a prompt. Only LX supplies field values."""
    if not variant_frame(text) or '〉(一)' not in text:
        return 0
    markers=[f'({n})' for n in SENSE_NUMBERS]
    count=sum(text.count(m) for m in markers)
    if (not 2 <= count <= len(markers) or '(廿七)' in text
            or any(f'(二十{n})' in text for n in '一二三四五六七')):
        return 0
    positions=[text.find(m) for m in markers[:count]]
    if -1 in positions or positions!=sorted(positions):
        return 0
    for i, (start, end) in enumerate(zip(positions, positions[1:] + [len(text)])):
        if not text[start + len(markers[i]):end].strip():
            return 0
    return count


def numbered_variants(text):
    return bool(variant_sense_count(text))


def slot_windows(page,intervals,*,framed=False,notes=False,paired=False,numbered=False):
    allowed={(s['start'],s['end']) for s in page['lineage']['slots'] if not s['hold']}
    if not intervals or list(map(tuple,intervals))!=sorted(set(map(tuple,intervals))):
        raise ValueError('Expected distinct ordered image intervals')
    result=[]
    for a,b in intervals:
        if (a,b) not in allowed or not 0<=a<b<=len(page['raw_text']):
            raise ValueError('Unverified image interval')
        item=dict(text=page['raw_text'][a:b],group_start=a,group_end=b,scope='image_slot',
                  segments=[dict(page_id=page['id'],start=0,end=len(page['raw_text']))],
                  clipped_left=False,clipped_right=False)
        if (paired or numbered) and three_senses(item['text']):
            item['three_sense_retry']='complete' if numbered else 'numbered'
        elif numbered and kana_gloss(item['text']) and page.get('page')!=112:
            item['kana_gloss_retry']=kana_gloss_retry()
        elif numbered and annotated_pair(item['text']):
            item['two_sense_retry']=True
            item['tail_prompt']=(
                '入力全体をentryにそのまま転記し、【】内をheadword、冒頭のかなをreading、'
                '最初の丸括弧の中をpart_of_speechにする。definition配列の要素は2個。'
                '最重要：第二義は(二)直後から文末の閉じ括弧 ) まで。句点で切らず、'
                '句点の直後にある半角丸括弧内の説明も括弧ごと第二義の末尾に連結する。'
                '第一義は(一)直後から(二)直前までを複写する。')
        elif numbered:
            if not numbered_variants(item['text']):
                raise ValueError('Expected consecutive numbered senses with variants')
            item['numbered_variants']=True
            count=variant_sense_count(item['text'])
            if count>2:
                item['sense_prompt']=(
                    f'古辞書の一項目。entryは原文全体を一字も変えずに一度だけ引用。語義は{count}個。'
                    f'definitionは必ず{count}要素の配列。各要素は各番号の直後から次の番号の直前または末尾まで。'
                    '番号は除く。各語義に用例と末尾の漢字も残す。冒頭の仮名がreading、最初の丸括弧内がpart_of_speech。'
                    '【】の中だけがheadword。直後の〈〉の別表記を必ずvariantsに配列で列挙。補完禁止。')
            item['variant_retry']=variant_retry()
        elif paired and variant_frame(item['text']):
            item['variant_retry']=variant_retry()
        elif paired:
            if not two_sense_notes(item['text']):
                raise ValueError('Expected two numbered senses with notes')
            item['two_sense_retry']=True
        elif framed:
            text=item['text']
            if '【' in text and '】' in text:
                item['framed_retry']=True
                if notes:
                    item['notes_retry']=True
            elif '【' not in text and '】' not in text:
                item['kana_retry']=True
                if notes:
                    item['notes_retry']=True
            else:
                raise ValueError('Missing printed headword frame')
        result.append(dict(item,id=digest(canonical(item))))
    return result


SINGLE_RESULT_PROMPT = ('入力は辞書項目一つ。entryは入力の全体を一回だけ引用し、項目の繰り返しは禁止。'
                        '【】がなければ最初の丸括弧より前の仮名がheadwordかつreading。'
                        '〔〕の注記を見出しにしない。語義は各番号の直後から次の番号の直前または末尾まで、'
                        '番号を除き省略せず原文のままdefinition配列に順に収録する。空文字は禁止。')


def window_profile(plan,window):
    profile=plan['profile']
    if window.get('kana_gloss_retry'):
        if not kana_gloss(window['text']) or window['kana_gloss_retry']!=kana_gloss_retry():
            raise ValueError('Invalid kana gloss retry')
        return {**profile,**window['kana_gloss_retry']}
    if profile.get('isolate_references') and window.get('reference_note'):
        text=window['text']
        if text.count(' ')!=1 or not text.endswith(' 同') or '\n' in text:
            raise ValueError('Expected a single reference line')
        examples=[e for e in profile['examples'] if any(
            item['attributes'].get('annotations')=='同' for item in e['extractions'])]
        if not examples:
            raise ValueError('Missing image example for a reference note')
        return {**profile,'examples':examples,'schema_fields':['headword','annotations'],
                'required_fields':['annotations'],
                'prompt':'一行だけをentryに空白も含めて正確に引用。大字をheadwordに、'
                         '右下の参照記号をannotationsに転記。前項を参照して内容を補わない。'}
    if profile.get('isolate_variant_notes') and window.get('variant_note'):
        if '也 又作' not in window['text'] or '\n' in window['text']:
            raise ValueError('Expected one line with a separate variant note')
        tokens=window['text'].split()
        if (profile.get('ordered_note_fields') and len(tokens)==4
                and all('ァ'<=c<='ヺ' for c in tokens[1])):
            return {**profile,'schema_fields':['headword','reading','definition','annotations'],
                    'required_fields':['reading','definition','annotations'],
                    'prompt':'Quote the whole line as one entry. Four space-separated tokens in the source, '
                    'one token per attribute, copied exactly once with NO overlap. '
                    'First token: headword. Second token: reading (katakana, one element array). '
                    'Third token ending 也: definition (one element array). '
                    'Fourth and last token starting 又作: annotations (one string, no spaces).'}
        return {**profile,'required_fields':['annotations','definition'],
                'prompt':profile['prompt']+' この行は割注を含む。又作から末尾までをannotationsの単一文字列に写す。'
                'definitionには也で終わる漢文だけを一つ記録し、異体字注を重複させない。'}
    if profile.get('unbracketed_preamble') and window['text'].partition('(一)')[0].endswith('。') and '(一)' in window['text']:
        # A kana-only entry such as と (428) has a POS but no spelling frame.
        heading = window['text'].partition('(一)')[0]
        if profile.get('printed_variants') and '】〈' in heading and '〉' in heading:
            start='異表記をvariantsに分け、番号のない総説は異表記枠の閉じ括弧〉'
        elif '】' in heading:
            start='見出し枠の後に番号のない総説がある。】'
        else:
            start='仮名見出しに続く品詞の後に番号のない総説がある。品詞の閉じ括弧)'
        base=window_profile({**plan,'profile':{**profile,'unbracketed_preamble':False}},window)
        prompt = base['prompt'].replace('語義は〉の次から。', '')
        return {**base,'schema_fields':[*base['schema_fields'],'annotations'],
                'required_fields':[*base.get('required_fields',[]),'annotations'],
                'prompt':prompt+' '+start+'の直後から最初の(一)の前までを'
                '句点も含めてannotationsに写し、definitionには番号別の各語義を順に記録する。'}
    if profile.get('introductory_notes') and '〕(一)' in window['text']:
        base=window_profile({**plan,'profile':{**profile,'introductory_notes':False}},window)
        return {**base,'schema_fields':[*base['schema_fields'],'annotations'],
                'required_fields':[*base.get('required_fields',[]),'annotations'],
                'prompt':base['prompt']+' ただし最初の(一)より前にある〔〕の注記は、括弧ごとannotationsに複写する。'
                'definitionは(一)以降のみ。すべての番号ごとに区切り、番号を除いた語義全文を順に配列に入れる。'}
    if window.get('variant_retry'):
        if (not profile.get('printed_variants') or profile.get('page')==97
                or profile.get('example_image_sha256')!='c3527f44f90c7dd45d0d7d65f45fd8ae000cc242e9e7dde054de824961ff0813'
                or not variant_frame(window['text']) or window['variant_retry']!=variant_retry()):
            raise ValueError('Invalid variant retry or sample image')
        spec={**profile,**window['variant_retry']}
        if window.get('numbered_variants'):
            examples=[e for e in profile['numbered_senses']['examples'] if '(二)' in e['text']]
            if not examples or not numbered_variants(window['text']):
                raise ValueError('Missing numbered variant evidence')
            spec.update(prompt=window.get('sense_prompt',NUMBERED_VARIANTS_PROMPT),
                        examples=spec['examples']+examples)
        return spec
    if profile.get('printed_variants') and '】〈' in window['text']:
        base=window_profile({**plan,'profile':{**profile,'printed_variants':False}},window)
        return {**base,'schema_fields':[*base['schema_fields'],'variants'],
                'prompt':base['prompt']+' 見出し枠が複数表記のときは【】内だけがheadword。直後の〈〉は同じ枠の別表記。中点で分け印刷順に一字ずつvariants配列に入れる。語義は〉の次から。entryには〈〉も含む全文を引用。'}
    if window.get('scope')=='image_slot':
        if any(window['id'] in s.get('retry_slots',[]) for s in plan.get('recovery',[])):
            return {**profile, 'prompt':SINGLE_RESULT_PROMPT,
                    'examples':profile['numbered_senses']['examples'][-1:]+profile['examples'][-2:]}
        if window.get('three_sense_retry'):
            examples=[e for e in profile['numbered_senses']['examples'] if '(二)' in e['text']]
            if not examples or not three_senses(window['text']):
                raise ValueError('Missing three-sense input or numbered example')
            prompt=('『言海』の辞書項目を一字も変更せずに丸ごとentryに転記。先頭のかながreading、'
                    '最初の丸括弧の中がpart_of_speech、【】の中だけがheadword。'
                    'definitionは必ず3つの文字列からなる配列。各番号の直後から次の番号の直前まで全て写す。'
                    '最後の語義は(三)の直後から入力末尾まで一字も省略せずに写す。番号だけを除く。')
            if window['three_sense_retry']=='complete':
                prompt+=' 括弧の注、用例「」、末尾の漢字や○以下の文も同じ語義に含める。要約も補完も禁止。'
            return {**profile,'examples':examples,'prompt':prompt}
        if window.get('two_sense_retry'):
            examples=[e for e in profile['numbered_senses']['examples'] if '(二)' in e['text']]
            if not examples:
                raise ValueError('Missing numbered image example')
            return {**profile,'examples':examples,'prompt':window.get('tail_prompt',TWO_SENSE_PROMPT)}
        if window.get('kana_retry'):
            examples=[e for e in profile['examples'] if '【' not in e['text'] and '】' not in e['text']]
            if not examples:
                raise ValueError('Missing kana-only image examples')
            if window.get('notes_retry'):
                if '(一)' in window['text'] and '(二)' in window['text']:
                    examples=profile['numbered_senses']['examples'][-1:]+examples
                return {**profile,'examples':examples,'prompt':KANA_NOTES_PROMPT}
            return {**profile,'examples':examples,'prompt':KANA_PROMPT}
        if window.get('framed_retry'):
            examples=profile['numbered_senses']['examples']+retry_examples(profile)
            if window.get('notes_retry'):
                if '(一)' not in window['text']:
                    examples=[e for e in examples if '(一)' not in e['text']]
                return {**profile,'examples':examples,'prompt':NOTES_PROMPT}
            return {**profile,'examples':examples,'prompt':FRAMED_PROMPT}
        examples=profile['examples'][-2:]+retry_examples(profile)
        if '(一)' in window['text'] and '(二)' in window['text']:
            examples=profile['numbered_senses']['examples']+examples
        return {**profile,'examples':examples,'prompt':SLOT_PROMPT}
    for step in plan.get('recovery',[]):
        if window['id'] in step.get('image_retry',[]):
            numeric = '(一)' in window['text'] and '(二)' in window['text']
            examples = profile['examples']
            if numeric:
                examples = profile['numbered_senses']['examples'] + examples[-2:]
            return {**profile,'examples':examples+step['image_examples'],'prompt':step['image_prompt']}
    # Sense markers change the demonstration, never the model's response.
    # Do not inspect review slots or the NINJAL index to choose examples.
    if 'numbered_senses' in profile and '(一)' in window['text'] and '(二)' in window['text']:
        return {**profile,**profile['numbered_senses']}
    for step in reversed(plan.get('recovery',[])):
        if window['id'] in step.get('revised_windows',[]):
            return {**profile,'prompt':step['retry_prompt'],'version':profile['version']+'-fragment-1'}
    return profile


def split_windows(original, ids, overlap):
    """Bisect clipped windows retaining their page coordinates and edge flags."""
    if not ids or not set(ids).issubset(w['id'] for w in original):
        raise ValueError('Unknown recovery windows')
    result=[]
    for w in original:
        if w['id'] not in ids:
            result.append(w)
            continue
        size=len(w['text'])
        # Children may overlap by more than half their own length. Keep the
        # configured overlap as long as both children are strictly shorter.
        if size < overlap+2:
            raise ValueError('Cannot split this range without losing required overlap')
        mid=(size+overlap)//2
        for start,end in ((0,mid),(mid-overlap,size)):
            child=dict(text=w['text'][start:end],segments=w['segments'],
                       group_start=w['group_start']+start, group_end=w['group_start']+end,
                       clipped_left=w['clipped_left'] or start>0,
                       clipped_right=w['clipped_right'] or end<size)
            result.append({**child,'id':digest(canonical(child))})
    return result


def expected_windows(plan):
    settings=plan['settings']
    result=windows(plan['pages'],settings['max_char_buffer'],settings['overlap'])
    isolated=set()
    stage=0
    for split in plan.get('recovery',[]):
        if 'retry_slots' in split:
            ids={w['id'] for w in result}
            targets=set(split['retry_slots'])
            reusable=set(split['reused'])
            if (not isolated or not targets or split['prompt']!=SINGLE_RESULT_PROMPT
                    or not targets<={w['id'] for w in result if w.get('scope')=='image_slot'}
                    or targets!=ids-reusable or not reusable<=ids
                    or any(f'chunks/{key}/raw.jsonl' not in split['hashes'] for key in reusable)):
                raise ValueError('Invalid interrupted slot recovery')
            continue
        if 'rebind_boxes' in split or 'align_numbers' in split:
            mode = 'align_numbers' if 'align_numbers' in split else 'rebind_boxes'
            ids={w['id'] for w in result}
            if (plan['profile']['dictionary']!='genkai' or split[mode] is not True
                    or (mode=='align_numbers' and plan['profile'].get('numbered_alignment') is not True)
                    or set(split)!={'parent',mode,'hashes','reused'}
                    or set(split['reused'])!=ids or len(split['reused'])!=len(ids)
                    or any(f'chunks/{key}/raw.jsonl' not in split['hashes'] for key in ids)):
                raise ValueError('Invalid image box revision')
            continue
        if 'isolated' in split:
            ids={w['id'] for w in result}
            framed=bool(isolated)
            intervals=set(map(tuple,split['isolated']))
            if (plan['profile']['dictionary']!='genkai' or stage>=stage_limit(plan['profile'])
                    or split['slot_prompt']!=SLOT_PROMPTS[stage] or (framed and not intervals<=isolated)
                    or split['image_examples']!=retry_examples(plan['profile'])
                    or set(split['reused'])!=ids
                    or any(f'chunks/{key}/raw.jsonl' not in split['hashes'] for key in ids)):
                raise ValueError('Invalid isolated window scope')
            added=slot_windows(plan['pages'][0],split['isolated'],framed=framed,notes=stage==2,paired=stage==3,numbered=stage==4)
            kana_prompt=KANA_NOTES_PROMPT if stage==2 else KANA_PROMPT
            if split.get('kana_prompt')!=(kana_prompt if any(w.get('kana_retry') for w in added) else None):
                raise ValueError('Invalid kana retry prompt')
            result+=added
            # Older stage 3 runs only handled two senses and variants. A
            # final three-sense pass can still use their stage 2 intervals.
            if stage==3:
                intervals.update((a,b) for a,b in isolated if three_senses(plan['pages'][0]['raw_text'][a:b])
                                 or kana_gloss(plan['pages'][0]['raw_text'][a:b]))
            isolated=intervals
            stage+=1
            continue
        if isolated:
            raise ValueError('Invalid step after isolated retry')
        if 'image_retry' in split:
            ids={w['id'] for w in result}
            reused=set(split['reused'])
            if (plan['profile'].get('input_kind')!='image_transcription'
                    or split['image_examples']!=retry_examples(plan['profile'])
                    or split['image_prompt']!=IMAGE_PROMPT or not reused<=ids
                    or set(split['image_retry'])!=ids-reused
                    or any(f'chunks/{key}/raw.jsonl' not in split['hashes'] for key in reused)):
                raise ValueError('Invalid image retry scope')
            continue
        if 'retry_prompt' in split:
            if (split['retry_prompt']!=RETRY_PROMPT or split['split'] or
                    set(split['revised_windows'])!={w['id'] for w in result}-set(split['reused'])):
                raise ValueError('Invalid recovery prompt scope')
            continue
        result=split_windows(result,split['split'],settings['overlap'])
    return result


def verify_inherited(plan, directory):
    """Check the exact inherited responses before validation or publication."""
    for step in plan.get('recovery',[]):
        for name,sha in step['hashes'].items():
            parts=name.split('/')
            if (len(parts) not in (3,4) or parts[0]!='chunks' or parts[1] not in step['reused']
                    or any(p in ('','.','..') for p in parts)
                    or digest((directory/name).read_bytes())!=sha):
                raise ValueError('Recovered checkpoint has changed')


def recover(identity, settings, *, dry_run=False, resume=False, root=ROOT, split_pending=False,
            revise_prompt=False):
    parent=read_run(identity,root)['plan']
    profile=parent['profile']
    if profile.get('input_kind')!='ordered_ocr' or parent['settings']!=settings.public():
        raise ValueError('Recovery requires ordered OCR and the exact original model settings')
    if expected_windows(parent)!=parent['windows']:
        raise ValueError('Parent window layout mismatch')
    source=root/identity
    with run_lock(source):
        completed=[]
        failed=[]
        files={}
        for window in parent['windows']:
            key=window['id']
            path=source/'chunks'/key
            if (path/'raw.jsonl').exists():
                completed.append(window)
                for file in [path/'raw.jsonl',*(path/'requests').glob('*.json')]:
                    files[str(file.relative_to(source))]=file.read_bytes()
            elif any((path/'failures').glob('*.json')):
                failed.append(key)
        if not failed:
            raise ValueError('No failed windows to split; use ordinary resume for interrupted runs')
        if split_pending:
            failed.extend(w['id'] for w in parent['windows'] if w not in completed
                          and w['id'] not in failed and len(w['text'])>settings.max_char_buffer*0.75)
        verify_responses({'windows':completed,'profile':profile},source)
        plan=plan_run(profile,parent['pages'],settings)['plan']
        plan['recovery']=[*parent.get('recovery',[]),dict(parent=identity,split=failed,
            reused=[w['id'] for w in completed],hashes={p:digest(v) for p,v in files.items()})]
        if revise_prompt:
            if profile['dictionary']!='genkai' or split_pending:
                raise ValueError('Fragment prompt is for Genkai only; do not split in this step')
            plan['recovery'][-1].update(split=[],retry_prompt=RETRY_PROMPT,
                revised_windows=[w['id'] for w in parent['windows'] if w not in completed])
        plan['windows']=expected_windows(plan)
        run={'plan':plan,'id':digest(canonical(plan))}
        info=dict(parent=identity,run_id=run['id'],reused=len(completed),
                  split=len(plan['recovery'][-1]['split']),chunks=len(plan['windows']))
        if dry_run:
            return dict(info,model_called=False)
        directory=root/run['id']
        with run_lock(directory):
            if (directory/'plan.json').exists() and not resume:
                raise ValueError('Recovery already exists; use --resume')
            save_immutable(directory/'plan.json',canonical(run))
            for name,data in files.items():
                save_immutable(directory/name,data)
    return {**info, **execute(run,settings,resume=True,root=root)}


def numbered_replay(parent, profile, pages):
    """Only the validation policy may change, including its version suffix."""
    old = parent['profile']
    return (old.get('dictionary') == 'genkai' and 'numbered_alignment' not in old
            and profile == dict(old, version=old['version']+'-numbered', numbered_alignment=True)
            and len(pages) == 1 and parent['pages'] == pages)


def same_image_input(parent,profile,pages):
    """Allow reassigning OCR boxes only. No change to text, holds, labels or prompts."""
    if len(pages)!=1 or len(parent['pages'])!=1:
        return False
    if {**profile,'version':parent['profile']['version']}!=parent['profile']:
        return False
    def without_boxes(page):
        slots=[{k:v for k,v in s.items() if k not in ('xyxy','ocr_boxes','ocr_ranges')}
               for s in page['lineage']['slots']]
        return {**page,'line_regions':[line[:2] for line in page['line_regions']],
                'lineage':{**page['lineage'],'slots':slots}}
    return without_boxes(parent['pages'][0])==without_boxes(pages[0])


def interrupted_windows(parent,directory):
    """Require an explicit failure. A missing file alone never authorizes a fork."""
    missing=set()
    failed=False
    for w in parent['windows']:
        path=directory/'chunks'/w['id']
        if (path/'raw.jsonl').is_file():
            continue
        missing.add(w['id'])
        for f in (path/'failures').glob('*.json'):
            error=json.loads(f.read_bytes())
            if (error['chunk_id']==w['id'] and error['status']=='failed; raw responses retained; not published'
                    and digest(canonical(error))==f.stem):
                failed=True
    if not failed:
        raise ValueError('No recorded image failure. Resume the original run')
    return missing


def retry_image(identity,profile,pages,settings,*,dry_run=False,resume=False,root=ROOT,isolate=False,rebind=False):
    """Retry whole passages. No predicted field is spliced or filled from the review."""
    from .runtime import validate_run
    parent=read_run(identity,root)['plan']
    directory=root/identity
    align = rebind and numbered_replay(parent,profile,pages)
    isolated=[step['isolated'] for step in parent.get('recovery',[]) if 'isolated' in step]
    resume_slots=bool(isolated and not isolate and not rebind and not (directory/'complete.json').is_file())
    if (profile.get('dictionary')!='genkai' or 'numbered_senses' not in profile or
            (rebind and (isolate or (not align and parent['pages']==pages)))
            or (not rebind and not resume_slots and parent.get('recovery')
                and (not isolate or len(isolated)>=stage_limit(profile)))
            or (not align and not same_image_input(parent,profile,pages)) or
            parent['settings']!=settings.public()
            or parent['windows']!=expected_windows(parent)):
        raise ValueError('Expected a completed original Genkai image run with unchanged inputs')
    with run_lock(directory):
        unfinished=set()
        missing=[]
        if (directory/'complete.json').is_file():
            verify_responses(parent,directory)
            report_id=validate_run(identity,root)['report_id']
            report=json.loads((directory/'validation'/(report_id+'.json')).read_bytes())
            passed={(e['start'],e['end']) for e in report['entries']}
            missing=[slot for slot in pages[0]['lineage']['slots'] if not slot['hold']
                     and (slot['start'],slot['end']) not in passed]
        else:
            if isolate or rebind or (parent.get('recovery') and not resume_slots):
                raise ValueError('Only an initial image run can retry interrupted passages')
            unfinished=interrupted_windows(parent,directory)
            if resume_slots and any(unfinished.intersection(s.get('retry_slots',[])) for s in parent['recovery']):
                raise ValueError('Interrupted slots already retried with the single-result prompt')
            verify_responses({**parent,'windows':[w for w in parent['windows']
                                                  if w['id'] not in unfinished]},directory)
        todo=[]; reused=[]; files={}
        for w in parent['windows']:
            key=w['id']
            if key in unfinished or (not rebind and not isolate and
                    any(w['group_start']<=s['start']<w['group_end'] for s in missing)):
                todo.append(key)
                continue
            reused.append(key)
            folder=directory/'chunks'/key
            for f in [folder/'raw.jsonl',*(folder/'requests').glob('*.json')]:
                files[str(f.relative_to(directory))]=f.read_bytes()
        if isolate:
            todo=[[s['start'],s['end']] for s in missing]
            if isolated:
                kana_examples=any('【' not in e['text'] and '】' not in e['text'] for e in profile['examples'])
                allowed=isolated[-1]
                if len(isolated)==4:
                    allowed=allowed+[[a,b] for a,b in isolated[2] if three_senses(pages[0]['raw_text'][a:b])
                                    or kana_gloss(pages[0]['raw_text'][a:b])]
                todo=[[a,b] for a,b in todo if [a,b] in allowed and (
                      '【' in pages[0]['raw_text'][a:b] or kana_examples)]
        if isolate and len(isolated)==3:
            todo=[[a,b] for a,b in todo if two_sense_notes(pages[0]['raw_text'][a:b]) or three_senses(pages[0]['raw_text'][a:b])
                  or (profile.get('printed_variants') and variant_frame(pages[0]['raw_text'][a:b]))]
        if isolate and len(isolated)==4:
            todo=[[a,b] for a,b in todo if final_retry(profile,pages[0]['raw_text'][a:b])]
        if not todo and not align and (isolate or parent['pages']==pages):
            raise NoRetryIntervals('No unresolved legible passages')
        plan=plan_run(profile,pages,settings)['plan']
        for stage,intervals in enumerate(isolated):
            plan['windows']+=slot_windows(pages[0],intervals,framed=stage>0,notes=stage==2,paired=stage==3,numbered=stage==4)
        if plan['windows']!=parent['windows']:
            raise ValueError('Image retry requires identical model inputs')
        step=dict(parent=identity,image_examples=retry_examples(profile),reused=reused,
                  hashes={name:digest(data) for name,data in files.items()})
        if resume_slots:
            step.pop('image_examples')
            step.update(retry_slots=todo,prompt=SINGLE_RESULT_PROMPT)
        elif rebind:
            step.pop('image_examples')
            step['align_numbers' if align else 'rebind_boxes']=True
        elif isolate:
            step.update(isolated=todo,slot_prompt=SLOT_PROMPTS[len(isolated)])
            added=slot_windows(pages[0],todo,framed=bool(isolated),notes=len(isolated)==2,paired=len(isolated)==3,numbered=len(isolated)==4)
            if any(w.get('kana_retry') for w in added):
                step['kana_prompt']=KANA_NOTES_PROMPT if len(isolated)==2 else KANA_PROMPT
            plan['windows']+=added
        else:
            step.update(image_prompt=IMAGE_PROMPT,image_retry=todo)
        plan['recovery']=[*parent.get('recovery',[]),step]
        if plan['windows']!=expected_windows(plan):
            raise ValueError('Invalid image retry windows')
        run=dict(id=digest(canonical(plan)),plan=plan)
        info=dict(run_id=run['id'],parent=identity,reused=len(reused),retry=len(todo))
        if rebind:
            info.update(model_called=False)
            info['align_numbers' if align else 'rebind_boxes']=True
        if dry_run:
            return {**info,'model_called':False}
        target=root/run['id']
        with run_lock(target):
            if (target/'plan.json').exists() and not resume:
                raise ValueError('Recovery already exists; use --resume')
            save_immutable(target/'plan.json',canonical(run))
            for name,data in files.items():
                save_immutable(target/name,data)
    return {**info,**execute(run,settings,resume=True,root=root)}


def stage_limit(profile):
    extended=profile.get('printed_variants') or profile.get('introductory_notes')
    return len(SLOT_PROMPTS) if extended else len(SLOT_PROMPTS)-1


def final_retry(profile,text):
    return bool((profile.get('printed_variants') and (numbered_variants(text) or three_senses(text)))
                or (profile.get('introductory_notes') and (annotated_pair(text)
                    or (profile.get('page')!=112 and kana_gloss(text)))))


def retry_budget(profile,page,stage):
    legible=[s for s in page['lineage']['slots'] if not s['hold']]
    remaining=max(0,len(SLOT_PROMPTS)-1-stage)
    extra=0
    if stage_limit(profile)==len(SLOT_PROMPTS) and stage<len(SLOT_PROMPTS):
        extra=sum(final_retry(profile,page['raw_text'][s['start']:s['end']]) for s in legible)
    return dict(remaining_stages=remaining+bool(extra),max_additional_windows=remaining*len(legible)+extra)


def resolve_image(identity,profile,pages,settings,*,resume=False,dry_run=False,root=ROOT):
    """Run the remaining bounded prompts on one spread. No database writes."""
    from .image_report import report
    from .runtime import statistics,validate_run
    plan=read_run(identity,root)['plan']
    if (profile['dictionary']!='genkai' or not same_image_input(plan,profile,pages)
            or plan['settings']!=settings.public() or not (root/identity/'complete.json').is_file()
            or plan['windows']!=expected_windows(plan)):
        raise ValueError('Expected a completed matching image run')
    stage=sum('isolated' in step for step in plan.get('recovery',[]))
    if dry_run:
        return dict(run_id=identity,status='planned_only',model_called=False,**retry_budget(profile,pages[0],stage))
    history=[]
    while True:
        comparison=report(identity,root)
        history.append(dict(run_id=identity,report=comparison['report'],eligible=comparison['eligible'],
                            requests=statistics(identity,root)['successful_requests']))
        if stage>=stage_limit(profile):
            break
        try:
            result=retry_image(identity,profile,pages,settings,resume=resume,root=root,isolate=True)
        except NoRetryIntervals:
            break
        identity=result['run_id']
        stage+=1
    return {**validate_run(identity,root),'stages':history,'database_written':False}
