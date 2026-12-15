"""Add verified NDL coordinate candidates to local Compose search, without replacing volumes."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from psycopg.types.json import Jsonb

from kokusho_etl.database import connect
from kokusho_etl.kagakushu_preview import preview_item
from kokusho_etl.langextract.baseline import project_predictions
from kokusho_etl.langextract.corpus import source_pages
from kokusho_etl.langextract.early import VOLUMES, check_layout
from kokusho_etl.langextract.publication import write_publication
from kokusho_etl.providers import batch_for
from kokusho_etl.storage import canonical, digest, load_json

ROOT = Path('data/processed')
EVIDENCE = Path('docs/evidence')
SETSUYO = '3439535'
IROHA = {pid: volume for volume, (_, pid) in VOLUMES.items()}
IMAGE_REPORT = 'f90392b7a0b57bcbe931f614a2c9cdef98f566bc6cacc3c3ed7c0f9c60fb03ae'


def location(pid, key):
    if pid == '2538644':
        return ROOT / 'kagakushu-2538644' / (key + '.json'), '上下', False
    if pid in IROHA:
        return ROOT / 'iroha_original' / (pid + '.json'), IROHA[pid], False
    if pid == SETSUYO:
        return ROOT / 'setsuyo_original/entries.jsonl', '本文', False
    volume, = [v for v in load_json(EVIDENCE / 'printed_hold_recovery.json')['volumes']
               if v['source_id'] == pid and v['artifact_id'] == key]
    return ROOT / 'printed_hold_recovery' / pid / (key + '.json'), volume['edition_label'], True


def setsuyo_fields(entries, pages):
    predicted, audit = project_predictions(entries, pages)
    if audit['issues']:
        raise ValueError('Unlocated Setsuyo fields')
    by_id = {p['id']: p for p in pages}
    holds = {}
    for row, entry in zip(predicted, entries, strict=True):
        entry['fields'] = {c['field']: [dict(text=c['quote'], source_segments=[
            dict(page_id=c['page_id'], char_start=c['start'], char_end=c['end'])])] for c in entry['citations']}
        if len(entry['fields']) != len(entry['citations']):
            raise ValueError('Repeated Setsuyo field')
        try:
            check_layout('setsuyo', row, by_id)
        except ValueError as error:
            holds[entry['id']] = str(error)
    return holds


def marker_evidence(entries):
    """Replay the pinned image extractor with all measured dots, including rejected dots."""
    from scripts import setsuyo_original as original
    raw = (original.ROOT / 'report.json').read_bytes()
    if digest(raw) != IMAGE_REPORT:
        raise ValueError('Unverified image measurement report')
    report = json.loads(raw)
    if (report['review_sha256'] != digest(original.REVIEW.read_bytes()) or
            report['editions'] != original.edition_check()):
        raise ValueError('Image ledger or edition changed')
    for name, sha in report['sha256'].items():
        if digest((original.ROOT / (name + '.jsonl')).read_bytes()) != sha:
            raise ValueError('Image measurements changed')
    review = {r['page']: r for r in map(json.loads, original.REVIEW.read_bytes().splitlines())}
    marks = defaultdict(dict)
    rejected = (original.ROOT / 'held.jsonl').read_bytes().splitlines()
    for row in [*entries, *map(json.loads, rejected)]:
        x, y, w, h = row['marker_bbox']
        center = x + w // 2, y + h // 2
        if center in marks[row['page']]:
            raise ValueError('Repeated red mark')
        marks[row['page']][center] = row['marker_bbox']
    reproduced = []
    for page, canvas in original.source_pages():
        n = page['page']
        if n in original.BODY:
            original.image_path(page, canvas, review[n]['sha256'])
            recovered, _, _ = original.extract(page, marks[n], review[n]['heads'])
            reproduced.extend(recovered)
    if reproduced != entries:
        raise ValueError('Image-bound extraction changed')
    return review


def prepare(report, images=False):
    pid, key = report['source_id'], report['artifact_id']
    path, volume, printed = location(pid, key)
    raw = path.read_bytes()
    if digest(raw) != key:
        raise ValueError(f'Artifact differs from tested input: {pid}')
    if pid == SETSUYO:
        data = load_json(path.with_name('report.json'))
        entries = [json.loads(line) for line in raw.splitlines()]
    else:
        data = json.loads(raw)
        entries = data['entries']
    numbers = sorted({e['page'] for e in entries})
    if (len(entries) != report['entries'] or not entries or
            (pid == SETSUYO and set(numbers) - (set(range(3, 107)) - {101})) or
            (pid == '3438234' and 3 in numbers) or
            (pid == '863016' and set(numbers).intersection({51, 52, 53}))):
        raise ValueError(f'Unexpected scope: {pid}')
    profile = dict(dictionary='iroha' if pid in IROHA else 'coordinate', source_id=pid,
                   volume=volume, examples=[])
    pages = source_pages(profile, numbers)
    by_page = {p['page']: p for p in pages}
    batch_id, batch = batch_for(pages[0]['source'])
    sha = batch['files']['fulltext.json']['sha256']
    if (data['batch_id'] != batch_id or pages[0]['source']['rights'] != 'PDM' or
            (pid != SETSUYO and (data['source_id'] != pid or data['artifact_sha256'] != sha))):
        raise ValueError(f'Wrong NDL source: {pid}')
    if images:
        review = marker_evidence(entries)
    held = setsuyo_fields(entries, pages) if pid == SETSUYO else {}
    items, used = [], set()
    for e in entries:
        item = preview_item(e, by_page[e['page']], key, printed=printed)
        if images and e['id'] in held:
            item['detail']['machine_extraction'].update(
                image_sha256=review[e['page']]['sha256'], red_mark=e['marker_bbox'],
                heading_method='setsuyo_image_marker', image_report_sha256=IMAGE_REPORT,
                ocr_layout_hold=held[e['id']])
        for c in e['citations']:
            positions = {(e['page'], i) for i in range(c['start'], c['end'])}
            if not positions.isdisjoint(used):
                raise ValueError(f'Overlapping evidence: {e["id"]}')
            used.update(positions)
        items.append((item, e['citations']))
    if images:
        items = [(i, c) for i, c in items if i['detail']['extraction_id'] in held]
    return dict(pid=pid, key=key, sha=sha, pages=pages, items=items,
                held={} if images else held, prior_holds=held if images else {})


def inputs(images=False):
    audit = load_json(EVIDENCE / 'kagakushu-api.json')
    if audit['status'] != 'passed' or len(audit['volumes']) != 11:
        raise ValueError('Expected the isolated API acceptance record')
    volumes = [prepare(r, images) for r in audit['volumes'] if not images or r['source_id'] == SETSUYO]
    details = [item['detail'] for v in volumes for item, _ in v['items']]
    for field in ('id', 'extraction_id'):
        if len({d[field] for d in details}) != len(details):
            raise ValueError(f'Duplicate {field}')
    return volumes


def verify_sources(conn, volumes):
    sources = {r['id']: r for r in conn.execute('SELECT id,artifact_sha256,detail FROM published.ocr_sources')}
    expected = {}
    for v in volumes:
        source = sources[v['pid']]
        if source['artifact_sha256'] != v['sha'] or source['detail']['rights']['label'] != 'PDM':
            raise ValueError('Different OCR release')
        for p in v['pages']:
            expected[p['id']] = (p['source_id'], p['page'], p['raw_text'], p['source_url'], p['iiif_canvas_id'])
    for row in conn.execute('SELECT * FROM published.ocr_pages WHERE id=ANY(%s)', (list(expected),)):
        if expected.pop(row['id']) != tuple(row[k] for k in ('source_id','page','raw_text','source_url','canvas_id')):
            raise ValueError('Different OCR page')
    if expected:
        raise ValueError('Missing local OCR pages')
    return sources


def conflicts(conn, volumes):
    ids = [int(i['detail']['id']) for v in volumes for i, _ in v['items']]
    keys = [i['detail']['extraction_id'] for v in volumes for i, _ in v['items']]
    collision = conn.execute("""SELECT 1 FROM published.entry_documents WHERE lexeme_id=ANY(%s)
        UNION ALL SELECT 1 FROM published.entry_redirects WHERE previous_id=ANY(%s)
        UNION ALL SELECT 1 FROM published.entry_details WHERE lexeme_id=ANY(%s)
        OR detail->>'extraction_id'=ANY(%s) LIMIT 1""", (ids, ids, ids, keys)).fetchone()
    if collision:
        raise ValueError('Existing dictionary identity, refusing replacement')
    conn.execute('CREATE TEMP TABLE pending_spans(pid text, page int, a int, b int, key text) ON COMMIT DROP')
    with conn.cursor().copy('COPY pending_spans FROM STDIN') as stream:
        for v in volumes:
            for item, citations in v['items']:
                for c in citations:
                    stream.write_row((v['pid'], c['page'], c['start'], c['end'], item['detail']['extraction_id']))
    conn.execute('ANALYZE pending_spans')
    rows = conn.execute("""WITH prior AS (
        SELECT lexeme_id,detail FROM published.entry_details
        WHERE coalesce(detail#>>'{senses,0,citations,0,source_id}',
                       detail#>>'{machine_extraction,citations,0,source_id}')=ANY(%s)
    )
    SELECT DISTINCT key, lexeme_id FROM prior
    CROSS JOIN LATERAL jsonb_array_elements(jsonb_path_query_array(detail,'$.senses[*].citations[*]')
      || coalesce(detail#>'{machine_extraction,citations}', '[]'::jsonb)) c
    JOIN pending_spans s ON s.pid=c->>'source_id' AND s.page=(c->>'page')::int
       AND s.a < (c->>'span_end')::int AND (c->>'span_start')::int < s.b
    ORDER BY key, lexeme_id""", ([v['pid'] for v in volumes],))
    found = defaultdict(list)
    for row in rows:
        found[row['key']].append(str(row['lexeme_id']))
    return found


def plan(volumes, overlaps):
    items, records = [], []
    for v in volumes:
        ids, holds = [], dict(v['held'])
        for item, _ in v['items']:
            d = item['detail']
            key = d['extraction_id']
            if key in overlaps:
                holds[key] = 'existing_citation:' + ','.join(overlaps[key])
            if key not in holds:
                items.append(item)
                ids.append(d['id'])
        records.append(dict(source_id=v['pid'], artifact_id=v['key'], entry_ids=ids, holds=holds))
    identity = digest(canonical(dict(records=records, details=[i['detail'] for i in items])))
    return identity, records, items


def verify_search(conn, items):
    expected = {int(i['detail']['id']): i['detail'] for i in items}
    for row in conn.execute("""SELECT d.lexeme_id,d.detail FROM published.entry_details d
        JOIN published.entry_documents e USING(lexeme_id) WHERE d.lexeme_id=ANY(%s)
        AND e.headword=d.detail->>'headword'
        AND EXISTS (SELECT 1 FROM published.lookup_forms f WHERE f.lexeme_id=d.lexeme_id
            AND f.form_type='headword' AND f.surface=e.headword AND f.match_key=published.word_key(e.headword))""",
        (list(expected),)):
        if expected.pop(row['lexeme_id']) != row['detail']:
            raise ValueError('Published entry changed')
    if expected:
        raise ValueError(f'Missing search records: {len(expected)}')


def apply(conn, identity, records, items, sources, prefix):
    write_publication(conn, items, dict(id=identity, parameters=dict(profile=dict(dictionary='coordinate'))))
    for r in records:
        pid = r['source_id']
        row = conn.execute('SELECT detail FROM published.sources WHERE id=%s', (int(pid),)).fetchone()
        card = row['detail'] if row else dict(sources[pid]['detail'], quality=None, entry_count=0,
                                              modern_entry_count=0, publication_status='provisional')
        card['entry_count'] += len(r['entry_ids'])
        notice = ' NDLのPDM資料から位置情報を用いて機械抽出した未校正の項目を含みます。'
        if notice not in card['processing_notice']:
            card['processing_notice'] += notice
        conn.execute("""INSERT INTO published.sources VALUES (%s,%s)
            ON CONFLICT(id) DO UPDATE SET detail=EXCLUDED.detail""", (int(pid), Jsonb(card)))
        conn.execute('INSERT INTO published.provisional_releases VALUES(%s,%s,%s)',
                     (prefix + pid, identity, Jsonb(r)))
    versions = conn.execute('SELECT source_id,artifact_id FROM published.provisional_releases ORDER BY source_id').fetchall()
    conn.execute("""UPDATE published.release_info SET detail=detail||jsonb_build_object(
        'version',%s::text,'published_at',now(),'entry_count',(SELECT count(*) FROM published.entry_details),
        'sense_count',(SELECT sum(jsonb_array_length(detail->'senses')) FROM published.entry_details),
        'example_count',(SELECT count(*) FROM published.example_documents),
        'sources',(SELECT jsonb_agg(id::text) FROM published.sources)) WHERE singleton""", (digest(canonical(versions)),))
    verify_search(conn, items)


def run(expected=None, images=False):
    policy = load_json(Path('data/editorial/publication-policy.json'))
    if policy.get('mode') != 'provisional' or policy.get('authorized_by') != 'user':
        raise ValueError('Provisional import authorization required')
    volumes = inputs(images)
    prefix = 'image-marker:' if images else 'coordinate:'
    with connect(publisher=True) as conn:
        if conn.info.host != 'db' or conn.info.dbname != 'kokusho':
            raise ValueError('Expected local Compose database')
        conn.execute("SET LOCAL lock_timeout = '90s'")
        if expected is not None:
            conn.execute('SELECT pg_advisory_xact_lock(724019)')
        sources = verify_sources(conn, volumes)
        if images:
            base = conn.execute('SELECT detail FROM published.provisional_releases WHERE source_id=%s',
                                ('coordinate:' + SETSUYO,)).fetchone()
            if not base or base['detail']['holds'] != volumes[0]['prior_holds']:
                raise ValueError('Expected the matching Setsuyo layout holds')
        prior = {r['source_id']: r for r in conn.execute(
            "SELECT * FROM published.provisional_releases WHERE source_id LIKE %s", (prefix + '%',))}
        if prior:
            overlaps = {k: reason.split(':', 1)[1].split(',') for r in prior.values()
                        for k, reason in r['detail']['holds'].items() if reason.startswith('existing_citation:')}
        else:
            overlaps = conflicts(conn, volumes)
        identity, records, items = plan(volumes, overlaps)
        if expected is not None and identity != expected:
            raise ValueError('Preview changed, inspect again')
        status = 'preview'
        if prior:
            for record in records:
                row = prior[prefix + record['source_id']]
                if row['artifact_id'] != identity or row['detail'] != record:
                    raise ValueError('Incomplete or changed coordinate release')
            verify_search(conn, items)
            status = 'verified'
        elif expected is not None:
            apply(conn, identity, records, items, sources, prefix)
            status = 'imported'
    return dict(status=status, preview=identity, entries=len(items), senses=sum(len(i['detail']['senses']) for i in items),
                volumes=[dict(source_id=r['source_id'], artifact_id=r['artifact_id'], entries=len(r['entry_ids']),
                              held=Counter(x.split(':')[0] for x in r['holds'].values())) for r in records])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', metavar='PREVIEW_SHA256')
    parser.add_argument('--setsuyo-images', action='store_true', help='Resolve only previously held headings with pinned red marks')
    args = parser.parse_args()
    print(json.dumps(run(args.apply, args.setsuyo_images), indent=2))
