"""Bind exact, reciprocal OCR evidence to pinned NINJAL identities, never guess."""
import json
from collections import Counter, defaultdict
from pathlib import Path

from ..genkai_index import LOCK, parse_index
from ..storage import digest


def physical(entry):
    # 0634 is duplicated in the TSV. Retain the entire provider row as-is.
    if 'GENKAI:023603'<=entry['key']<='GENKAI:023646':
        loc=entry['row']['底本所在']
        if entry['row']['底本画像']!='https://dl.ndl.go.jp/pid/992954/1/392' or entry['page']!=392 or loc[:-1]!='0634':
            raise ValueError('Review the 0634 erratum for this edition')
        return {**entry,'page':396,'index_page':392,'printed_location':'0643'+loc[-1],
                'image_url':'https://dl.ndl.go.jp/pid/992954/1/396'}
    return entry


def load_catalog(profile):
    spec = profile.get('structured_index') or {}
    if (profile['dictionary'] != 'genkai' or profile['source_id'] != '992954' or
            spec.get('provider') != 'NINJAL' or spec.get('version') != '202510'):
        raise ValueError('Unsupported structured index binding profile')
    lock = json.loads(LOCK.read_bytes()); metadata = lock['files'][lock['table']]
    raw = (Path('data/raw/objects') / metadata['sha256']).read_bytes()
    if lock['version'] != '202510' or len(raw) != metadata['bytes'] or digest(raw) != metadata['sha256']:
        raise ValueError('Pinned NINJAL index checksum mismatch')
    text = raw.decode('utf-8'); entries = parse_index(text)
    if len(entries) != lock['rows']: raise ValueError('Incomplete pinned NINJAL index')
    for e in entries:
        p=e['row']['_provenance'];e['raw_tsv']=text[p['start']:p['end']]
    return {'version': lock['version'], 'sha256': metadata['sha256'], 'entries': [physical(e) for e in entries]}


def record_match_key(record):
    from .publication import reading_key
    fields = record['fields']
    readings = {reading_key(v['text'], 'genkai') for name in ('reading', 'historical_reading') for v in fields.get(name, [])}
    pos = fields.get('part_of_speech', [])
    head = fields['headword'][0]; spans = head['source_segments']
    if len(readings) != 1 or len(pos) != 1 or len(spans) != 1 or spans[0]['source_id'] != '992954': return None
    return (spans[0]['page'], next(iter(readings)), reading_key(head['text'],'genkai'), pos[0]['text'])


def printed_headwords(entry, image_sha256):
    """Return the printed sequence, preserving the order of the pinned index row."""
    heads=entry['headwords']
    if not image_sha256 or not isinstance(entry.get('page'),int):
        return heads
    path=Path('config/extraction/transcriptions')/f"992954-{entry['page']}-spellings.json"
    if not path.is_file():
        return heads
    spec=json.loads(path.read_bytes())
    pair=spec['entries'].get(entry['key'])
    if not pair:
        return heads
    indexed,printed=pair
    # Only allow the specific differences seen on the pinned scan. Keep
    # the NINJAL row unchanged and never normalize unrelated entries.
    changes = {('産','產'), ('緑','綠'), ('青','靑'), ('説','說'),
               ('圏','圈'), ('状','狀'), ('黒','黑'), ('唖','啞')}
    if (spec['source_id']!='992954' or spec['page']!=entry['page']
            or spec['image_sha256']!=image_sha256 or spec['status']!='ai_unreviewed'
            or not spec['note'] or indexed not in heads or indexed==printed
            or len(indexed)!=len(printed)
            or any(a!=b and (a,b) not in changes for a,b in zip(indexed,printed))):
        raise ValueError('Unverified Genkai image spelling')
    return [printed if head==indexed else head for head in heads]


def image_spellings(entry, image_sha256):
    """Index spellings plus facsimile spellings verified for this row and scan."""
    heads=entry['headwords']
    return [*heads,*(h for h in printed_headwords(entry,image_sha256) if h not in heads)]


def index_spelling(entry, image_sha256, printed):
    """Recover the exact corresponding TSV spelling without reversing a normalization."""
    heads = printed_headwords(entry, image_sha256)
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
                pos = entry['fields'].get('part_of_speech',[])
                if len(pos)!=1:
                    continue
                key += (pos[0]['text'],)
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
    return (index.get('entry_id') == entry['key'] and index.get('version') == '202510' and
            detail.get('headword') in entry['headwords'] and detail.get('reading') == entry['reading'] and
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


def disambiguate_partitions(items,hold):
    """Require an independent, unambiguous move for each disjoint OCR homonym."""
    moves=defaultdict(list)
    for i in items:
        if ('redirect' in i and 'transfer' not in i['redirect'] and not i.get('disjoint_homonyms')
                and not i['detail'].get('machine_extraction',{}).get('index_binding',{}).get('ordered_pair')):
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


def publication_plan(records, existing, snapshot, catalog):
    from .genkai_misbindings import plan_repairs
    from .genkai_supplement import bind_supplement
    supplemental={(p['page'],s['start'],s['end']):(p,s) for p in snapshot['pages']
                  for s in p.get('lineage',{}).get('slots',[]) if s.get('supplement')}
    if not supplemental:
        return plan_repairs(_publication_plan, records, existing, snapshot, catalog)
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


def _publication_plan(records, existing, snapshot, catalog):
    from .publication import public_detail, extracted_senses, ocr_intersects, reading_key, entry_citations
    from .genkai_reconciliation import reviewed_overlap,partition_member,finalize_partitions,review_spec,finalize_transfers
    pages={p['page']:p for p in snapshot['pages']}
    withheld={n:review_spec(n).get('holds',{}) for n in pages}
    if (snapshot['parameters']['profile']['dictionary'] != 'genkai' or catalog['version'] != '202510'):
        raise ValueError('Structured index identity mismatch')
    index_by_key = {e['key']:e for e in catalog['entries']}; by_match = defaultdict(list)
    for e in catalog['entries']:
        if e['page'] not in pages:
            continue
        ref=pages[e['page']].get('lineage',{})
        for h in set(image_spellings(e,ref.get('image_sha256'))):
            by_match[(e['page'], e['reading'], h, e['part_of_speech'])].append(e['key'])
    candidates = {r['source_entry_key']: by_match.get(record_match_key(r), []) for r in records}
    from .genkai_homonyms import ordered_pairs, complete_pairs
    pairs = ordered_pairs(records, candidates, pages, index_by_key)
    uses = Counter(k for keys in candidates.values() for k in keys)
    public_by_key = defaultdict(list)
    for d in existing:
        if 'headword_index' in d: public_by_key[d['headword_index']['entry_id']].append(d)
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
        printed=record_match_key(record)[2]
        if printed not in entry['headwords']:
            ref=page['lineage']
            span,=record['source_segments']
            if (record.get('image_reference',{}).get('image_sha256')!=ref['image_sha256']
                    or not any(s['index_id']==entry['key'] and s['headword']==printed and not s['hold']
                               and (s['start'],s['end'])==(span['char_start'],span['char_end'])
                               for s in ref['slots'])):
                hold(record,'unverified_image_spelling'); continue
        audit = reviewed_overlap(base,record,entry,page) if base['senses'] and not prior else None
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
                reading_key(other.get('reading'), 'genkai') == entry['reading'] and
                other.get('part_of_speech') == entry['part_of_speech'] and
                any(c['source_id']=='992954' and c['page']==entry['page'] for c in entry_citations(other)))
            intersects=ocr_intersects(other, record, page_texts, '992954')
            if same_word and not intersects:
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
                check = reviewed_overlap(other,record,entry,page)
                if not check:
                    check=partition_member(other,record,entry,page)
                if check and not redirect and not prior and not base['senses'] and 'headword_index' not in other:
                    redirect = check
                else:
                    overlaps.append(other['id'])
        separate=redirect and not pair and 'transfer' not in redirect and (
            'parts' in redirect or (disjoint and redirect.get('disjoint_homonyms')==sorted(disjoint)))
        # Two separate OCR rows can share the exact same spelling, reading
        # and POS. Defer just the pinned sibling to complete_pairs, which
        # checks the reciprocal move and rejects either missing half.
        sibling = (pair and 'single_donor' not in pair and redirect
                   and len(disjoint) == 1 and redirect.get('disjoint_homonyms') == disjoint)
        if not separate and not sibling:
            overlaps+=disjoint
        receiving=redirect and 'transfer' in redirect and redirect['transfer']['keys'][1]==entry['key']
        if overlaps and not receiving:
            hold(record, 'existing_publication_conflict', overlaps); continue
        detail = public_detail(record, snapshot, base)
        # Only two whole, individually pinned corrections may move alongside
        # an ordered pair. complete_pairs rejects a missing or shared donor.
        if pair and (overlaps or (redirect and ('transfer' in redirect or 'parts' in redirect))):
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
        if printed not in entry['headwords']:
            detail['machine_extraction']['index_binding'].update(
                policy='reviewed_image_spelling_v1',
                index_spelling=index_spelling(entry,page['lineage']['image_sha256'],printed),
                image_sha256=page['lineage']['image_sha256'])
        if pair:
            detail['machine_extraction']['index_binding'].update(
                policy='same_tier_image_order_pair_v1', ordered_pair=pair)
        accepted.append({'record':record, 'detail':detail, 'bound':True, 'added_senses':added_senses})
        if redirect:
            accepted[-1]['partition' if 'parts' in redirect else 'redirect'] = redirect
            if separate and disjoint:
                accepted[-1]['disjoint_homonyms']=disjoint
        if receiving:
            accepted[-1]['overlaps']=overlaps
    migrated=finalize_transfers(accepted,hold)
    accepted = finalize_partitions(disambiguate_partitions(migrated,hold),hold)
    return complete_pairs(accepted,pairs,hold), errors
