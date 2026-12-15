"""Supplement lookup for already published Genkai joins without rewriting their receipts."""
import json
from pathlib import Path

from .genkai_drafts import inflections
from .genkai_joined_drafts import RECEIPT, reviewed_joins
from .genkai_scans import next_spread
from .langextract.corpus import load_profile, source_pages
from .storage import canonical, digest

EDITORIAL = Path('data/editorial')
EVIDENCE = RECEIPT.parent


def derive(pin, record, row, page):
    part = record['image_reference']['parts'][0]
    span = part['ocr_ranges'][0]
    reading, = record['fields']['reading']
    pos, = record['fields']['part_of_speech']
    kana = pin['reading']
    box = pin['box']
    start, end, *rect = page['line_regions'][box]
    if (pin['index_id'] != row['index_id'] or kana != reading['text']
            or not pos['text'].startswith(('形・', '自動・', '他動・'))
            or kana.replace('-', '') != row['reading']
            or not (row['page'] == pin['page'] == page['page'] == part['page'])
            or pin['image_sha256'] != part['image_sha256']
            or page['input_sha256'] != part['ocr_sha256'] or page['source_id'] != '992954'
            or part['source_url'] != page['source_url'] or part['canvas'] != page['iiif_canvas_id']
            or (box, start, end) != (span['box'], span['char_start'], span['char_end'])
            or rect != pin['xyxy'] or page['raw_text'][start:end] != pin['ocr']
            or not part['ocr'].startswith(pin['ocr'])):
        raise ValueError('Changed joined inflection evidence')
    # The printed column repeats endings shared between grammatical functions.
    stem, sep, lemma = kana.rpartition('-')
    endings = pin['printed_endings']
    if (not sep or len(lemma) not in (1, 2) or not isinstance(endings, list)
            or not all(isinstance(e, str) and e and all('ァ' <= c <= 'ヶ' for c in e) for e in endings)):
        raise ValueError('Invalid printed endings')
    lemma_kata = ''.join(chr(ord(c) + 96) for c in lemma)
    paradigm = dict(stem=stem.replace('-', ''), endings=list(dict.fromkeys(e for e in endings if e != lemma_kata)))
    if len(lemma) == 2:
        paradigm.update(printed_lemma_ending=lemma_kata, joined_lemma_ending=True)
    ref = dict(**pin, source_id='992954', source_url=part['source_url'], canvas=part['canvas'],
               ocr_sha256=part['ocr_sha256'], char_start=start, char_end=end, status='ai_draft',
               record_sha256=row['record_sha256'])
    return inflections(dict(quote=row['quote'], paradigm=paradigm), row['reading'], ref)


def prepare(path):
    data = json.loads(path.read_bytes())
    if data['status'] != 'ai_draft' or data['source_id'] != '992954' or not data['entries']:
        raise ValueError('Wrong source or status for printed endings')
    entries = {}
    profile = load_profile('genkai')
    for pin in data['entries']:
        n = pin['page']
        release = f'genkai-joined-{n}-{next_spread(n)}'
        (record, pub, row), = reviewed_joins(release)
        entry = row['entry_id']
        draft = json.loads((EVIDENCE / (release + '.json')).read_bytes())['entries'][entry]
        if (entry in entries or draft['record_sha256'] != row['record_sha256']
                or draft['run_id'] != pub['run_id']):
            raise ValueError('Unverified or duplicate joined draft')
        page, = source_pages(profile, [n])
        entries[entry] = dict(detail_sha256=draft['detail_sha256'], import_id=pub['import_id'],
                              forms=derive(pin, record, row, page))
    return dict(release=path.stem, review_status='provisional', entries=entries)


def published_forms():
    result = {}
    for receipt in sorted(EVIDENCE.glob('genkai-endings-*.json')):
        report = prepare(EDITORIAL / receipt.name)
        if report != json.loads(receipt.read_bytes()) or result.keys() & report['entries'].keys():
            raise ValueError('Changed or repeated joined forms')
        result.update(report['entries'])
    return result


def verify_detail(detail, item):
    if (digest(canonical(detail)) != item['detail_sha256'] or detail['publication_status'] != 'provisional'
            or detail['machine_extraction']['import_id'] != item['import_id']
            or not detail['senses'] or any(s['review_status'] != 'provisional'
            or s['modernization_status'] != 'ai_draft' for s in detail['senses'])):
        raise ValueError('Joined definition or approval changed')


def verify_forms(conn, report):
    actual = conn.execute("""SELECT lexeme_id::text AS id, surface, conjugation, provenance
        FROM published.lookup_forms WHERE lexeme_id=ANY(%s) AND form_type='inflected'
        AND match_key=published.word_key(surface) AND provenance->>'release'=%s""",
        ([int(k) for k in report['entries']], report['release'])).fetchall()
    expected = [dict(id=k, surface=f['text'], conjugation=f['conjugation'],
                     provenance=dict(release=report['release'], import_id=item['import_id'],
                                     derivation=f['derivation']))
                for k, item in report['entries'].items() for f in item['forms']]
    if sorted(map(canonical, actual)) != sorted(map(canonical, expected)):
        raise ValueError('Changed registered endings')
