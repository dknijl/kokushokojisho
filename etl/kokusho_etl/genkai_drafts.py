"""Separate reading aids for provisional, image-grounded Genkai senses."""
import json
from pathlib import Path

from .storage import canonical, digest


def image_drafts(page):
    path = Path('data/editorial') / f'genkai-image-{page}.json'
    if not path.exists():
        return {}
    data = json.loads(path.read_bytes())
    if (data['source_id'], data['page'], data['status']) != ('992954', page, 'ai_draft'):
        raise ValueError('Unexpected editorial source')
    return data


def inflections(row, reading, ref):
    if 'paradigm' not in row:
        return []
    stem = row['paradigm']['stem']
    endings = row['paradigm']['endings']
    printed = row['paradigm'].get('printed_lemma_ending')
    if printed is not None:
        # E.g. うしろ-み-る prints ミル in the conjugation table.
        pieces = row['quote'].partition('(')[0].split('-')
        if (not isinstance(printed, str) or len(printed) != 2 or not stem
                or not all('ァ' <= c <= 'ヶ' for c in printed)
                or ''.join(pieces[:-2]) != stem or pieces[-2:] != list(reading[len(stem):])
                or stem + ''.join(chr(ord(c)-96) for c in printed) != reading):
            raise ValueError('Unverified printed lemma ending')
    # A one-kana verb such as 得 (う) prints whole forms in the ending column.
    if (not isinstance(stem, str) or not reading.startswith(stem)
            or len(reading) != len(stem)+(2 if printed else 1)
            or not endings or len(set(endings)) != len(endings)
            or not all(e and all('ァ' <= c <= 'ヶ' for c in e) for e in endings)):
        raise ValueError('Invalid printed conjugation')
    return [dict(text=stem+''.join(chr(ord(c)-96) for c in ending), type='inflected',
                 conjugation='原辞書の活用表（画像判読・未校正）',
                 derivation=dict(**ref, stem=stem, printed_ending=ending,
                                 **({'printed_lemma_ending': printed} if printed else {}))) for ending in endings]


def add_drafts(items, page):
    spec = image_drafts(page['page'])
    if not spec:
        return
    for item in items:
        detail = item['detail']
        machine = detail['machine_extraction']
        supplement = machine.get('image_correction', {}).get('supplement')
        key = supplement or detail.get('headword_index', {}).get('entry_id')
        row = spec['entries'].get(key)
        if not row or not item['added_senses'] or ('previous_ocr_senses' in machine and not supplement):
            continue
        ref = machine.get('image_reference', {})
        if (spec['image_sha256'] != ref.get('image_sha256') or row['quote'] != machine['raw_text']
                or detail['publication_status'] != 'provisional' or not detail['senses']):
            raise ValueError('Image draft does not match the published source')
        for sense, note in zip(detail['senses'], row['senses'], strict=True):
            citation, = sense['citations']
            if (not note['modern'].strip() or sense['definition_modern']
                    or sense['modernization_status'] != 'not_created' or sense['review_status'] != 'provisional'
                    or citation['page'] != page['page'] or citation['source_id'] != spec['source_id']
                    or citation['evidence_kind'] != 'image_transcription_unreviewed'
                    or note['original'] != sense['definition_original'] or note['original'] != citation['quote']
                    or page['raw_text'][citation['span_start']:citation['span_end']] != note['original']):
                raise ValueError('Unverified Genkai draft citation')
            sense.update(definition_modern=note['modern'], modernization_status='ai_draft')
        evidence = dict(index_id=key, page=page['page'], source_id=spec['source_id'], status=spec['status'],
                        draft_sha256=digest(canonical(row)), image_sha256=ref['image_sha256'],
                        ocr_boxes=ref['ocr_boxes'])
        if supplement:
            evidence['supplement'] = evidence.pop('index_id')
        detail['editorial_draft'] = evidence
        item['inflections'] = inflections(row, detail['reading'], evidence)
        detail['forms'].extend(item['inflections'])


def genkai_ledgers():
    folder=Path('docs/evidence')
    return sorted([*folder.glob('genkai-*-section.json'), *folder.glob('genkai-*-entry-*.json')])


def append_continuation(senses, release, index):
    """Include the second source without counting a continuation as another sense."""
    page = release['citations'][-1]['page']
    draft = json.loads(Path(f'data/editorial/genkai-continuation-{page}.json').read_bytes())
    start, tail = release['citations']
    sense, = senses
    if (release['status'] != 'verified' or release['review_status'] != 'provisional'
            or draft['status'] != 'ai_draft' or digest(canonical(draft)) != release['draft_sha256']
            or any(draft[k] != release[k] for k in ('entry_id','index_id','run_id','record_sha256'))
            or index != draft['index_id'] or page != sense['page'] + 1 or draft['page'] != page
            or (start['page'],start['source_url'],start['quote']) !=
               (sense['page'],sense['url'],sense['original'])
            or tail['quote'] != draft['original'] or tail['source_id'] != sense['source_id']):
        raise ValueError('Unverified continuation in modern reading aids')
    return [dict(sense, original=sense['original'] + tail['quote'],
                 modern=sense['modern'] + draft['modern'],
                 continuation=dict(page=page,url=tail['source_url'],quote=tail['quote']))]


def published_drafts():
    """Rebuild the reading-aid catalogue from published IDs, not proposed rows."""
    extensions = {}
    for path in Path('docs/evidence').glob('genkai-*-extension.json'):
        release = json.loads(path.read_bytes())
        if release['entry_id'] in extensions:
            raise ValueError('Duplicate continuation')
        extensions[release['entry_id']] = release
    for path in genkai_ledgers():
        ledger = json.loads(path.read_bytes())
        release = ledger.get('publication') or {}
        included = release.get('image_drafts', {})
        if not included:
            continue
        published = {r['entry_id']: r for r in ledger['rows'] if r.get('entry_id')}
        for identifier, evidence in included.items():
            item = published[identifier]
            index = evidence['supplement' if item.get('supplement') else 'index_id']
            spec = image_drafts(evidence['page'])
            row = spec['entries'][index]
            if (row['quote'] != item['transcription'] or item['index_id'] != index
                    or evidence['draft_sha256'] != digest(canonical(row))
                    or evidence['image_sha256'] != spec['image_sha256']
                    or evidence['ocr_boxes'] != item['boxes'] or item['status'] != 'provisional'):
                raise ValueError('Reading aid differs from published evidence')
            senses = [dict(**s, url=ledger['source_url'], source_id=spec['source_id'], page=spec['page'])
                      for s in row['senses']]
            if identifier in extensions:
                senses = append_continuation(senses, extensions.pop(identifier), index)
            yield dict(id=identifier, key=index, reading=item['index_reading'], image_reference=evidence,
                       forms=[f['text'] for f in inflections(row, item['index_reading'], evidence)],
                       senses=senses)
    if extensions:
        raise ValueError('Continuation without a published opening')
