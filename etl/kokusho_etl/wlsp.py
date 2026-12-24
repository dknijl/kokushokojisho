"""NINJAL Word List by Semantic Principles. Preserve homographs and grouped spellings."""
import csv
import re
import urllib.request
from itertools import groupby
from pathlib import Path

from .storage import canonical, digest, load_json, save_immutable

LOCK = Path('data/wlsp-1.0.1.json')
SOURCE_ID = '9000000001'  # Local numeric API identifier, not an NDL PID.
PARSER = 'wlsp-v1'
TITLE = '分類語彙表増補改訂版データベース'
AUTHOR = '国立国語研究所'
CREDIT = f'{AUTHOR}(2004)『{TITLE}』(ver.1.0)'
CHANGES = '配布版 ver.1.0.1 を見出し番号ごとにまとめ、区切り記号を除き、表記・読み・意味分類を検索用に索引化。'
LICENSE = {'label': 'CC BY-NC-SA 3.0', 'url': 'https://creativecommons.org/licenses/by-nc-sa/3.0/'}
URL = 'https://clrd.ninjal.ac.jp/goihyo.html'
REPO = 'https://github.com/masayu-a/WLSP'
LABELS = 'レコードID 見出し番号 種別 類 部門 中項目 分類項目 分類番号 段落番号 小段落番号 語番号 見出し 見出し本体 読み 逆読み'.split()


def snapshot(lock, name, fetch):
    sha = lock['files'][name]
    path = Path('data/raw/objects') / sha
    if fetch and not path.exists():
        url = f"https://raw.githubusercontent.com/masayu-a/WLSP/{lock['commit']}/{name}"
        with urllib.request.urlopen(url, timeout=60) as response:
            raw = response.read(12_000_000)
        if digest(raw) != sha:
            raise ValueError(f'Unexpected WLSP file: {name}')
        save_immutable(path, raw)
    raw = path.read_bytes()
    if digest(raw) != sha:
        raise ValueError(f'Corrupt WLSP snapshot: {name}')
    return raw.decode('utf-8' if name == 'readme.txt' else 'cp932')


def records(text):
    offset = previous = 0
    for line, raw in enumerate(text.splitlines(keepends=True), 1):
        row = next(csv.reader([raw], strict=True))
        if (len(row) != 15 or not re.fullmatch('[0-9]{6}', row[0]) or int(row[0]) <= previous
                or not re.fullmatch('[0-9]{5}', row[1]) or not re.fullmatch('[1-4][.][0-9]{4}', row[7])
                or not all(row[11:])):
            raise ValueError(f'Invalid WLSP record at line {line}')
        yield row, line, offset, offset + len(raw.rstrip('\r\n'))
        previous = int(row[0])
        offset += len(raw)


def entries(text):
    for n, (number, group) in enumerate(groupby(records(text), key=lambda item: item[0][1]), 1):
        items = list(group)
        base, line, start, _ = items[0]
        if (int(number) != n or base[2] != ('A' if len(items) == 1 else 'B')
                or any(not row[2].isdigit() or row[3:10] != base[3:10] for row, *_ in items[1:])):
            raise ValueError(f'Invalid WLSP heading {number}')
        if base[9:11] == ['99','99'] and base[11:] == ['＊'] * 4:
            continue
        if '＊' in base[11:]:
            raise ValueError(f'Unexpected WLSP separator at {line}')
        forms = {}
        for row, *_ in items:
            forms.setdefault(row[12], 'headword' if row is base else 'variant')
            forms.setdefault(row[11], 'variant')
            forms.setdefault(row[13], 'modern_kana')
            forms['WLSP:' + row[0]] = 'source_entry_id'
        end = items[-1][-1]
        path = ' › '.join(filter(None, [base[3]+'の類', *base[4:7]]))
        yield dict(key='WLSP:'+base[0], line=line, start=start, end=end, raw=text[start:end],
                   heading=base[11], headword=base[12], reading=base[13], code=base[7],
                   location=f'{path}（{base[7]}）', forms=forms)


def prepare(fetch=False):
    lock = load_json(LOCK)
    if lock['version'] != '1.0.1' or not re.fullmatch('[0-9a-f]{40}', lock['commit']):
        raise ValueError('Invalid WLSP release')
    rights = snapshot(lock, 'readme.txt', fetch)
    if not all(value in rights for value in (CREDIT, LICENSE['label'], LICENSE['url'], 'ver.1.0.1')):
        raise ValueError('Missing WLSP attribution or license')
    snapshot(lock, 'kaisetsu.txt', fetch)
    text = snapshot(lock, 'bunruidb.txt', fetch)
    count = rows = 0
    codes = set()
    for entry in entries(text):
        count += 1
        rows += 1 + entry['raw'].count('\n')
        codes.add(entry['code'])
    total = len(text.splitlines())
    counts = dict(rows=total, separators=total-rows, entries=count, classes=len(codes))
    if any(v != lock[k] for k, v in counts.items()):
        raise ValueError(f'Incomplete WLSP release: {counts}')
    identity = digest(canonical([PARSER, lock, LICENSE, CREDIT, CHANGES]))
    return lock, text, dict(artifact_id=identity, dataset='wlsp', **counts)


def public_entry(e, lock, identity):
    key = e['key']
    url = f"{REPO}/blob/{lock['commit']}/bunruidb.txt#L{e['line']}"
    citation = dict(id='1', source_id=SOURCE_ID, title=TITLE, edition_label=e['location'],
                    page=e['line'], page_unit='line', quote=e['raw'], span_start=e['start'],
                    span_end=e['end'], source_url=url, canvas_id=None, rights=LICENSE)
    rows = list(csv.reader(e['raw'].splitlines()))
    fields = [dict(label=label, value=value) for label, value in zip(LABELS, rows[0], strict=True)]
    for row in rows[1:]:
        fields.append(dict(label='併記 '+row[0], value=f'{row[11]}（読み {row[13]}）'))
    source = dict(dataset='wlsp', title=TITLE, creator=AUTHOR, credit=CREDIT, changes=CHANGES,
                  license=LICENSE, url=URL, entry_url=url, version=lock['version'], entry_id=key,
                  snapshot_date=lock['snapshot_date'], note_status='not_in_dataset', readings=[],
                  fields=fields, citations=[citation], classification_code=e['code'])
    return dict(id=str(int(digest(('ninjal:'+key).encode())[:15], 16)), headword=e['headword'],
                reading=e['reading'], part_of_speech=None, senses=[], examples=[],
                forms=[dict(text=t, type=k) for t,k in e['forms'].items()],
                original_text=e['raw'], extraction_id=key, artifact_id=identity,
                publication_status='source_transcription', source_transcription=source)
