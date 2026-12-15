"""Publish a held pair from an immutable, already-staged image extraction."""
import json
from pathlib import Path

from ..storage import canonical, digest
from .genkai_misbindings import parts


def split_spec(page, previous_id):
    if not previous_id.isascii() or not previous_id.isdecimal():
        raise ValueError('Invalid legacy ID')
    path = Path('config/extraction') / f'genkai-{page}-split-{previous_id}.json'
    spec = json.loads(path.read_bytes())
    group, = spec['misbindings']
    if (not group.get('indexed_split') or group['previous_id'] != previous_id
            or 'neighbor' in group or 'held_source' in group or spec['checks']
            or spec['page'] != page or spec['source_id'] != '992954'):
        raise ValueError('Invalid indexed split')
    return spec


def select_held(snapshot, release, spec):
    page, = snapshot['pages']
    group, = spec['misbindings']
    prior = group['previous_id']
    if (spec != split_spec(page['page'], prior) or release['status'] != 'published'
            or snapshot['parameters']['profile']['dictionary'] != 'genkai'
            or release['run_id'] != snapshot['parameters']['run_id']
            or snapshot['id'] != release['import_id'] or spec['run_id'] != release['run_id']
            or prior in release['entry_ids']):
        raise ValueError('Different source release')
    held = {e['source_entry_key'] for e in release['errors']
            if e['reason'] == 'existing_publication_conflict' and e['existing_ids'] == [prior]}
    records = [r for r in snapshot['records'] if r['source_entry_key'] in held]
    if (len(held) != 2 or [r['record_sha256'] for r in records] !=
            [pin['record_sha256'] for pin in parts(group)]):
        raise ValueError('Both original held predictions are required')
    return dict(snapshot, records=records, split_review=spec)


def check_targets(items, errors, spec):
    group, = spec['misbindings']
    if errors or len(items) != 2:
        raise ValueError('Incomplete split')
    for item, pin in zip(items, parts(group), strict=True):
        detail = item['detail']
        if (not item['bound'] or 'redirect' in item
                or detail['headword_index']['entry_id'] != pin['index_id']
                or detail['machine_extraction']['record_sha256'] != pin['record_sha256']
                or detail['machine_extraction']['run_id'] != spec['run_id']):
            raise ValueError('Changed split target')
    first, second = (i['detail'] for i in items)
    if group.get('assigned_last'):
        first, second = second, first
    machine = first['machine_extraction']
    if (first['id'] != group['previous_id'] or first['id'] == second['id']
            or not machine.get('previous_ocr_senses')
            or 'previous_ocr_senses' in second['machine_extraction']
            or machine['image_correction']['audit_sha256'] != digest(canonical(spec))
            or machine['image_correction']['misbinding'] != group):
        raise ValueError('Invalid indexed split receipt')
