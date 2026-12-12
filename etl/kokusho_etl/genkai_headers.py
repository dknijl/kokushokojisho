"""Attach missing NINJAL meanings using the printed headers in retained NDL spans."""
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from .genkai_index import index_detail, prepare_index
from .provisional import public_detail
from .providers import source_config, batch_for, artifact
from .storage import canonical, digest


def _headers(entry, raw):
    reading = '[-－・·]?'.join(map(re.escape, entry['reading']))
    pos = re.escape(entry['part_of_speech'])
    prefix = rf'^[{{「]?{reading}(?:\({pos}\)|{pos})'
    for head in set(entry['headwords']):
        if not re.search('[一-龠]', head):
            continue
        match = re.match(prefix + r'[「【〔]?' + re.escape(head) + r'[」】〕]?', raw)
        if not match and not head.startswith('一'):
            match = re.match(prefix + '一' + re.escape(head) + r'[」】〕]?', raw)
        if match:
            yield entry['key'], head, match.end()


def _raw(row, text):
    spans = row['citations']
    if not spans:
        return
    start = end = spans[0]['start']
    for c in spans:
        if (c['page'] != row['page'] or c['start'] != end or not 0 <= end < c['end'] <= len(text)
                or text[end:c['end']] != c['quote']):
            return
        end = c['end']
    return text[start:end]


def match_headers(entries, legacy, frozen, pages):
    index = defaultdict(list)
    for e in entries:
        if e['part_of_speech']:
            index[e['page'], e['reading'], e['part_of_speech']].append(e)
    uses = Counter()
    results = []
    bound = set(frozen.values())
    for row in legacy:
        if row['source_id'] != '992954':
            continue
        raw = _raw(row, pages[row['page']])
        if not raw:
            continue
        same = index[row['page'], row['reading'], row['part_of_speech']]
        hits = [hit for entry in same for hit in _headers(entry, raw)]
        uses.update(key for key, _, _ in hits)
        if len(hits) != 1 or row['id'] in bound or row['headword'] != row['reading']:
            continue
        key, head, offset = hits[0]
        if key in frozen or len(row['senses']) != 1:
            continue
        definition = raw[offset:]
        if re.search(r'(.)\1{2,}|^[一]?ノノ|^(.)\2。$', definition):
            continue
        # No embedded headings, numbered senses, unfinished tails or conjectural joins.
        if not re.fullmatch(r'[ァ-ヺ一-龠々][ァ-ヺー一-龠々、ヽヾ。]{1,139}。', definition):
            continue
        if not row['senses'][0]['definition_original'].replace('\n','').endswith(definition):
            continue
        start = row['citations'][0]['start']
        results.append(dict(key=key, legacy_id=row['id'], page=row['page'], head=head, header=raw[:offset],
                            start=start+offset, end=start+len(raw), definition=definition))
    return [link for link in results if uses[link['key']] == 1]


def apply_drafts(links, drafts):
    by_key = {link['key']: link for link in links}
    for draft in drafts:
        link = by_key.get(draft['key'])
        if (not link or 'modern' in link or not draft['modern'].strip()
                or (link['head'],link['definition']) != (draft['head'],draft['definition'])):
            raise ValueError('Missing, duplicate or changed glossary evidence: ' + draft['key'])
        link['modern'] = draft['modern']


def prepare_links(prepared=None):
    lock, files, entries, bindings, legacy, report = prepared or prepare_index()
    _, batch = batch_for(source_config('ndl','992954'))
    pages = {r['page']:r['contents'] for r in json.loads(artifact(batch,'fulltext.json'))['list']}
    links = match_headers(entries, legacy['entries'], bindings, pages)
    drafts = [json.loads(line) for line in Path('data/editorial/genkai-headers.jsonl').read_text().splitlines()]
    apply_drafts(links, drafts)
    identity = digest(canonical([report['artifact_id'], report['ocr_artifact'], 'header-v1', links]))
    summary = dict(artifact_id=identity, index=report['artifact_id'], ocr=report['ocr_artifact'],
                   linked=len(links), modern=len(drafts), pages=len({l['page'] for l in links}))
    from .krm_import import source_canvases
    _, canvases = source_canvases([{'source_id':'992954','page':l['page']} for l in links])
    by_key = {e['key']:e for e in entries}
    old = {e['id']:e for e in legacy['entries']}
    source = {**legacy['source'], 'id':'992954', 'rights':{'label':'PDM','url':legacy['source']['rights_url']}}
    items = []
    for link in links:
        canvas = canvases['992954',link['page']]
        base = index_detail(by_key[link['key']],canvas,files[lock['table']],report['artifact_id'])
        prior = public_detail(old[link['legacy_id']],source,report['ocr_artifact'])
        for c in prior['senses'][0]['citations']:
            c['canvas_id'] = canvas
        items.append((base, prior, attach(base, prior, link, identity)))
    return summary, items


def attach(base, prior, link, identity):
    if base['senses'] or len(prior['senses']) != 1:
        raise ValueError('Unexpected preexisting sense')
    sense = prior['senses'][0]
    citation = dict(sense['citations'][0], span_start=link['start'], span_end=link['end'],
                    quote=link['definition'], evidence_kind='ndl_ocr', offset_unit='unicode_codepoint',
                    iiif_manifest_url='https://dl.ndl.go.jp/api/iiif/992954/manifest.json')
    # The first old box describes the heading, not the definition.
    citation.pop('bbox',None)
    modern = link.get('modern','')
    new_sense = dict(sense, definition_original=link['definition'], definition_modern=modern,
                     citations=[citation], modernization_status='ai_draft' if modern else 'not_created')
    evidence = dict(artifact_id=identity, policy='header-v1', legacy_entry_id=prior['id'],
                    legacy_extraction_id=prior['extraction_id'], legacy_artifact=prior['artifact_id'],
                    header=link['header'], matched_headword=link['head'])
    idx = dict(base['headword_index'], definition_status='linked_ocr', header_binding=evidence)
    return dict(base, headword_index=idx, publication_status='provisional', senses=[new_sense])
