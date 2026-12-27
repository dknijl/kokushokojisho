"""Local exact-form joins against the pinned historical UniDic search projection."""
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import unicodedata

from kokusho_etl.storage import digest, canonical, load_json, save_immutable

SOURCE = Path('data/processed/unidic-202612.jsonl')
LOCK = Path('data/unidic-search-202612.json')
CACHE = Path('.runtime/scan-review/unidic')
LARGE = str.maketrans('ァィゥェォャュョッヮ', 'アイウエオヤユヨツワ')


def kana(text):
    return ''.join(chr(ord(c) + 96) if 'ぁ' <= c <= 'ゖ' else c
                   for c in unicodedata.normalize('NFC', text or ''))


def match(reading, form):
    if not reading:
        return 'surface'
    k = kana(reading)
    if k == form:
        return 'exact'
    if k.translate(LARGE) == form.translate(LARGE):
        return 'size'
    return 'surface'


def project(lines, wanted):
    result = defaultdict(list)
    for line in lines:
        (uid, lemma, reading, pos), groups = json.loads(line)
        for group in groups:
            for ctype, cform, base, base_kana, surface, form, _ in group['variants']:
                if surface in wanted:
                    result[surface].append([uid, lemma, pos, form, ctype, cform, group['editions']])
    return dict(result)


def identity():
    return digest(canonical(['unidic-search-v1', load_json(LOCK)]))


def lexicon(wanted):
    manifest = load_json(LOCK)
    with SOURCE.open('rb') as stream:
        sha = hashlib.file_digest(stream, 'sha256').hexdigest()
        if sha != manifest['sha256']:
            raise ValueError('UniDic search projection changed')
        identity = digest(canonical([sha, digest(Path(__file__).read_bytes()), sorted(wanted)]))
        path = CACHE / (identity + '.json')
        if path.exists():
            return load_json(path)
        stream.seek(0)
        data = project(stream, wanted)
    save_immutable(path, canonical(data))
    return data


def terms(item):
    words = set((item['title'] or '').split(';'))
    if not item['title'] and item.get('reading'):
        words.add(item['reading'])
    return {s for s in words if s and not re.search('[〓�□（）]', s)}


def evidence(item, lex):
    matches = []
    for word in sorted(terms(item)):
        for uid, lemma, pos, form, ctype, cform, editions in lex.get(word, []):
            matches.append(dict(id=uid, surface=word, lemma=lemma, pos=pos, kana=form, type=ctype,
                                conjugation=cform, editions=editions, match=match(item['reading'], form)))
    matched = [r for r in matches if r['match'] != 'surface']
    pool = matched or matches
    if not pool:
        return None
    nouns = [r for r in pool if r['pos'].startswith('名詞-普通名詞')]
    return dict(count=len(pool), paired=bool(matched), noun=bool(nouns),
                unambiguous=bool(nouns) and len(nouns) == len(pool) and len({r['id'] for r in pool}) == 1,
                sample=(nouns or pool)[0])


def attach(items):
    lex = lexicon(set().union(*(terms(i) for i in items)))
    for item in items:
        item['unidic'] = evidence(item, lex)
    return lex
