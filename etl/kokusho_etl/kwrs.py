"""NINJAL's twenty volumes of the 1617 Wamyō Ruijushō transcription."""
import re
import urllib.request
from pathlib import Path

from .storage import canonical, digest, load_json, save_immutable

LOCK = Path('data/kwrs-20171109.json')
URL = 'https://www2.ninjal.ac.jp/textdb_dataset/kwrs/'
PID = '2606770'
TITLE = '二十巻本和名類聚抄［古活字版］'
EDITION = '元和3年刊・国立国会図書館蔵 WA7-102'
VERSION = '2017-11-09'
PARSER = 'kwrs-v1'
LICENSE = {'label': 'CC BY 4.0', 'url': 'https://creativecommons.org/licenses/by/4.0/'}
CHANGES = '国立国語研究所の翻字本文を行ごとに収録。検索用に割注を除いた表記を追加し、見出しが空の行は注文冒頭の名称を使用。'
ORIGINAL = 'https://dl.ndl.go.jp/pid/' + PID


def object_text(url, sha, fetch):
    path = Path('data/raw/objects') / sha
    if fetch and not path.exists():
        with urllib.request.urlopen(url, timeout=45) as response:
            raw = response.read(2_000_000)
        if digest(raw) != sha:
            raise ValueError(f'Upstream content changed: {url}')
        save_immutable(path, raw)
    raw = path.read_bytes()
    if digest(raw) != sha:
        raise ValueError(f'Corrupt snapshot: {path}')
    return raw.decode('utf-8')  # Keep the BOM and CRLF for exact source offsets.


def parse_volume(text, volume):
    separators = list(re.finditer(r'^-{20,}\r?$', text, re.M))
    if len(separators) != 3 or '底本：国立国会図書館蔵本（WA7-102）' not in text:
        raise ValueError('Unexpected transcription layout or witness')
    creator = re.search(r'^翻字担当者：([^\r\n]+)', text[separators[2].end():], re.M)
    if not creator:
        raise ValueError('Missing transcription credit')
    start = separators[1].end()
    body = text[start:separators[2].start()]
    records = []
    for line in body.splitlines(keepends=True):
        raw = line.rstrip('\r\n')
        pos = start
        start += len(line)
        if not raw:
            continue
        # The 乳 field in volume 3 ends with a quoted newline.
        if raw == '"' and records and records[-1]['raw'].endswith('"'):
            continue
        cols = raw.split('\t')
        if volume == 7 and len(cols) == 2 and cols[1] == '利根郡':
            cols.append('')
        if len(cols) != 3 or not cols[0].startswith(f'巻{volume}・'):
            raise ValueError(f'Unexpected transcription row at {volume}/{pos}')
        location, heading, annotation = cols
        if annotation.startswith('"'):
            if not (volume == 3 and heading == '乳' and text.startswith('"', start)):
                raise ValueError('Unrecognized quoted field')
            annotation = annotation[1:]
            raw = text[pos:start+1]
        # Preserve empty heading cells. List items are indexed under their printed names.
        word = re.split('[［　]', heading or annotation, 1)[0]
        if not word:
            raise ValueError('Missing searchable name')
        note = annotation if heading or annotation != word else ''
        quote = note or raw
        offset = pos + (raw.index(note, len(location)+len(heading)+2) if note else 0)
        records.append(dict(key=f'KWRS:{volume:02}:{len(records)+1:04}', volume=volume,
                            location=location, heading=heading, annotation=annotation,
                            headword=word, note=note, creator=creator[1], raw=raw, start=pos,
                            span_start=offset, span_end=offset+len(quote)))
    return records


def prepare(fetch=False):
    lock = load_json(LOCK)
    if lock['url'] != URL or [v['volume'] for v in lock['volumes']] != list(range(1, 21)):
        raise ValueError('Expected NINJAL volumes 1–20 in order')
    rights = object_text(URL, lock['rights_sha256'], fetch)
    if not re.search(r'翻字本文は<a [^>]*creativecommons.org/licenses/by/4\.0/', rights):
        raise ValueError('Missing CC BY 4.0 for the transcription')
    texts, entries = [], []
    for v in lock['volumes']:
        n = v['volume']
        name = f'kwrs-{n:03}.txt'
        if name != v['file'] or f'href="txt/{name}"' not in rights:
            raise ValueError('Volume not listed by NINJAL')
        text = object_text(URL+'txt/'+name, v['sha256'], fetch)
        rows = parse_volume(text, n)
        if len(rows) != v['rows']:
            raise ValueError(f'Incomplete volume {n}')
        texts.append(text)
        entries.extend(rows)
    identity = digest(canonical([PARSER, lock, entries]))
    report = dict(artifact_id=identity, dataset='kwrs', volumes=len(texts), entries=len(entries),
                  headings=sum(bool(e['heading']) for e in entries),
                  listed_names=sum(not e['heading'] for e in entries),
                  with_notes=sum(bool(e['note']) for e in entries),
                  per_volume=[v['rows'] for v in lock['volumes']])
    return lock, texts, entries, report


def public_entry(e, lock, identity):
    key, n = e['key'], e['volume']
    v = lock['volumes'][n-1]
    url = URL+'txt/'+v['file']
    credit = f"国立国語研究所『{TITLE}』巻{n}（翻字担当者：{e['creator']}）"
    attribution = dict(title=TITLE, version=VERSION, entry_id=key, creator=e['creator'],
                       url=URL, license=LICENSE, credit=credit, changes=CHANGES)
    citation = dict(id='1', source_id=PID, title=TITLE, edition_label=e['location'],
                    page=n, page_unit='volume', quote=e['note'] or e['raw'],
                    span_start=e['span_start'], span_end=e['span_end'], source_url=url,
                    canvas_id=None, rights=LICENSE, attribution=attribution,
                    evidence_kind='published_transcription',
                    transcription_location=dict(file=v['file'], text_sha256=v['sha256'],
                                                location=e['location'], volume=n))
    notes = []
    if e['note']:
        notes.append(dict(id='1', definition_original=e['note'], definition_modern='',
                          source_label='注文（国語研翻字）', ocr_status='not_applicable',
                          review_status='source_transcription', modernization_status='not_created',
                          extraction_status='structured_import', citations=[citation]))
    fields = [dict(label=k, value=e[f]) for k, f in
              [('所在', 'location'), ('見出し語', 'heading'), ('注文', 'annotation')]]
    source = dict(**attribution, dataset='kwrs', snapshot_date=lock['snapshot_date'],
                  entry_url=url, note_status='present' if notes else 'not_in_dataset',
                  derived_headword=not e['heading'], readings=[], fields=fields, citations=[citation])
    forms = [dict(text=e['headword'], type='headword'), dict(text=key, type='source_entry_id')]
    if e['heading'] and e['heading'] != e['headword']:
        forms.append(dict(text=e['heading'], type='variant'))
    return dict(id=str(int(digest(('ninjal:'+key).encode())[:15], 16)), headword=e['headword'],
                reading=None, part_of_speech=None, forms=forms, senses=notes, examples=[],
                original_text=e['raw'], extraction_id=key, artifact_id=identity,
                publication_status='source_transcription', source_transcription=source)
