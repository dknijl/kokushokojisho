"""Separate reading aids for provisional, image-grounded Genkai senses."""
import json
from pathlib import Path

from .storage import canonical, digest


def apply_margin_receipts(section, ledger):
    """Overlay later releases on an in-memory section without changing the model record."""
    if not (section.name.startswith('genkai-') and section.name.endswith('-section.json')):
        return 0
    held = {r['record_sha256']: r for r in ledger.get('rows',[]) if r.get('publication_hold')}
    count = 0
    for path in sorted(section.parent.glob(section.name.removesuffix('section.json')+'margin-*.json')):
        receipt = json.loads(path.read_bytes())
        release = receipt['publication']
        row, = receipt['rows']
        previous = receipt['previous_id']
        target = release.get('redirects',{}).get(previous,previous)
        if target != previous:
            from .langextract.genkai_reconciliation import margin_spec
            key = row['index_id']
            spec = margin_spec(int(section.name.split('-')[1]),key)
            check = spec['checks'][key]
            if (release['redirects']!={previous:target} or target!=check.get('index_only_id')
                    or check['previous_id']!=previous or spec['run_id']!=receipt['run_id']
                    or check['next_opening']!=receipt['next_opening'] or row['record_sha256']!=check['record_sha256']):
                raise ValueError('Invalid margin redirect')
        old = held.pop(row['record_sha256'], None)
        if (not old or receipt['run_id'] != ledger['run_id'] or release['run_id'] != ledger['run_id']
                or release['status'] != 'published' or release['entries'] != 1 or release['errors']
                or bool(receipt.get('end_margins')) == bool(receipt.get('next_opening'))
                or release['entry_ids'] != [target]
                or row['entry_id'] != target or row['prior_hold'] != old['publication_hold']
                or row['prior_hold']['existing_ids'] != [previous]
                or any(row[k] != old[k] for k in ('index_id','transcription','boxes','start','end'))):
            raise ValueError('Invalid margin correction receipt')
        old.pop('publication_hold')
        old.update(row)
        summary = ledger['summary']
        summary['published'] += 1
        summary['published_senses'] += row['senses']
        summary['held'] -= 1
        summary['publication_holds'] -= 1
        count += 1
    return count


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
    joined = row['paradigm'].get('joined_lemma_ending',False)
    undivided = row['paradigm'].get('undivided_lemma', False)
    if (not isinstance(stem,str) or type(joined) is not bool or type(undivided) is not bool
            or (joined and undivided) or ((joined or undivided) and not printed)):
        raise ValueError('Invalid printed ending layout')
    if printed is not None:
        # うしろ-み-る prints ミル, while おど-ける prints ケル as one unit.
        pieces = row['quote'].partition('(')[0].split('-')
        suffix = [reading[len(stem):]] if joined else list(reading[len(stem):])
        # Scan 206 prints きる (着) and きれる without a divider, but starts
        # their conjugation columns with キル and レル respectively.
        if undivided:
            matches_layout = pieces == [reading]
        else:
            matches_layout = (stem and suffix and ''.join(pieces[:-len(suffix)]) == stem
                              and pieces[-len(suffix):] == suffix)
        if (not isinstance(printed, str) or len(printed) != 2 or not matches_layout
                or not all('ァ' <= c <= 'ヶ' for c in printed)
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
        if not row or not item['added_senses']:
            continue
        if 'previous_ocr_senses' in machine and not supplement:
            # Only annotate the new, fully cited LX senses. Never move a
            # modern explanation from one segmentation to another.
            old = machine['previous_ocr_senses']
            if (not old or any(s.get('definition_modern') for s in old)
                    or machine.get('index_binding', {}).get('entry_id') != key
                    or machine.get('review_status') != 'provisional'
                    or 'editorial_draft' in detail):
                raise ValueError('Conflicting draft on corrected OCR entry')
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
    return sorted([*folder.glob('genkai-*-section.json'), *folder.glob('genkai-*-entry-*.json'),
                   *folder.glob('genkai-*-split-*.json'), *folder.glob('genkai-*-margin-*.json')])


def append_continuation(senses, release, index):
    """Include the second source without counting a continuation as another sense."""
    page = release['citations'][-1]['page']
    draft = json.loads(Path(f'data/editorial/genkai-continuation-{page}.json').read_bytes())
    start, tail = release['citations']
    *unchanged, sense = senses
    if (release['status'] != 'verified' or release['review_status'] != 'provisional'
            or draft['status'] != 'ai_draft' or digest(canonical(draft)) != release['draft_sha256']
            or any(draft[k] != release[k] for k in ('entry_id','index_id','run_id','record_sha256'))
            or index != draft['index_id'] or page != sense['page'] + 1 or draft['page'] != page
            or (start['page'],start['source_url'],start['quote']) !=
               (sense['page'],sense['url'],sense['original'])
            or tail['quote'] != draft['original'] or sense['source_id'] != '992954'
            or any(c['source_id'] != sense['source_id'] or type(c['page']) is not int
                   or c['source_url'] != f"https://dl.ndl.go.jp/pid/992954/1/{c['page']}"
                   for c in (start, tail))):
        raise ValueError('Unverified continuation in modern reading aids')
    return [*unchanged, dict(sense, original=sense['original'] + tail['quote'],
                 modern=sense['modern'] + draft['modern'],
                 continuation=dict(page=page,url=tail['source_url'],quote=tail['quote']))]


def correction_receipts():
    corrections = {}
    for path in Path('docs/evidence').glob('genkai-drafts-*.json'):
        receipt = json.loads(path.read_bytes())
        if receipt['status'] != 'verified' or receipt['review_status'] != 'provisional':
            raise ValueError('Unverified draft release')
        for entry, item in receipt['entries'].items():
            if entry in corrections:
                raise ValueError('Duplicate draft correction')
            corrections[entry] = item
    return corrections


def released_drafts(ledger, corrections):
    release = ledger.get('publication') or {}
    included = dict(release.get('image_drafts', {}))
    for item in ledger.get('rows', []):
        entry = item.get('entry_id')
        if entry not in corrections:
            continue
        extra = corrections.pop(entry)
        if (entry in included or extra['run_id'] != ledger['run_id']
                or extra['record_sha256'] != item['record_sha256'] or entry not in release['entry_ids']):
            raise ValueError('Correction differs from the original release')
        included[entry] = extra['evidence']
    return included


def published_drafts():
    """Rebuild the reading-aid catalogue from published IDs, not proposed rows."""
    from .genkai_joined_drafts import published_joins
    yield from published_joins()
    corrections = correction_receipts()
    extensions = {}
    for path in Path('docs/evidence').glob('genkai-*-extension.json'):
        release = json.loads(path.read_bytes())
        if release['entry_id'] in extensions:
            raise ValueError('Duplicate continuation')
        extensions[release['entry_id']] = release
    for path in genkai_ledgers():
        ledger = json.loads(path.read_bytes())
        included = released_drafts(ledger, corrections)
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
    if corrections:
        raise ValueError('Unmatched corrected draft')
    if extensions:
        raise ValueError('Continuation without a published opening')
