"""Batch lookup against the editorial database’s published dictionaries."""
from collections import defaultdict
import subprocess
import json
from pathlib import Path
import re
import unicodedata

from kokusho_etl.storage import digest, canonical, load_json

SOURCE = Path('data/processed/unidic-202612.jsonl')
LOCK = Path('data/unidic-search-202612.json')
QUERY = Path(__file__).with_name('scan_dictionary.sql')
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


def database_rows(wanted):
    sql = QUERY.read_text().replace('__PIN__', identity()).replace('__WORDS__', canonical(sorted(wanted)).hex())
    return map(json.loads, run_sql(sql).splitlines())


def run_sql(sql):
    result = subprocess.run(['docker', '--context', 'colima', 'exec', '-i', 'kojimaru-editorial-qa',
                             'psql', '-XqAt', '-v', 'ON_ERROR_STOP=1', '-U', 'postgres',
                             '-d', 'kojimaru_editorial_qa'], input=sql.encode(), stdout=subprocess.PIPE, check=True)
    return result.stdout


def lookup(wanted):
    rows = database_rows(wanted)
    lex = {}
    others = defaultdict(list)
    seen = set()
    for kind, entry, *fields in rows:
        if kind == 'u':
            if entry in seen:
                raise ValueError('Duplicate UniDic result')
            seen.add(entry)
            if fields[0]:
                lex[entry] = fields[0]
        elif kind == 'd':
            sources, word, reading = fields
            if word in wanted and sources:
                others[word].append((entry, sorted(set(sources)), reading))
        else:
            raise ValueError('Unexpected dictionary result')
    if seen != wanted:
        raise ValueError('Incomplete UniDic lookup')
    return lex, others


def related(item, others):
    reading = kana(item.get('reading'))
    return sorted((word, entry, source, other)
                  for word in terms(item) if item['title']
                  for entry, sources, other in others.get(word, [])
                  if item['pid'] not in sources and reading and reading == kana(other)
                  for source in sources)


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
    lex, others = lookup({word for item in items for word in terms(item)})
    for item in items:
        item['unidic'] = evidence(item, lex)
        item['related'] = related(item, others)
        item['lemma_link'] = identify(item, lex)
    return lex


def identify(item, lex):
    """Resolve a spelling/reading pair only. A lexical link says nothing about the sense."""
    word = item['title']
    if not word or ';' in word or not item['related'] or not item['reading']:
        return None
    candidates = {uid for uid, _, _, form, *_ in lex.get(word, []) if form == kana(item['reading'])}
    return next(iter(candidates)) if len(candidates) == 1 else None


def register_links(items, plan):
    links = {i['key']: {name: i[name] for name in
                        ('pid', 'page', 'receipt', 'title', 'reading', 'lemma_link', 'related')}
             for i in items if i['lemma_link']}
    payload = canonical([plan, identity(), links]).hex()
    sql = f"""
    BEGIN;
    DO $$
    BEGIN
        IF current_database() <> 'kojimaru_editorial_qa' THEN
            RAISE EXCEPTION 'Expected editorial QA';
        END IF;
    END $$;
    CREATE TEMP TABLE incoming ON COMMIT DROP AS
        WITH input AS MATERIALIZED (
            SELECT convert_from(decode('{payload}','hex'),'UTF8')::jsonb AS data
        ), batch AS MATERIALIZED (
            SELECT data->>0 AS plan, data->>1 AS artifact, data->2 AS links FROM input
        )
        SELECT plan, artifact, key AS candidate, value AS evidence
        FROM batch CROSS JOIN LATERAL jsonb_each(links);
    INSERT INTO editorial_lookup.links SELECT * FROM incoming ON CONFLICT DO NOTHING;
    DO $$
    BEGIN
        IF EXISTS (SELECT * FROM incoming EXCEPT SELECT * FROM editorial_lookup.links) THEN
            RAISE EXCEPTION 'Conflicting lexical evidence for this scan plan';
        END IF;
    END $$;
    SELECT count(*) FROM incoming;
    COMMIT;
    """
    return int(run_sql(sql))
