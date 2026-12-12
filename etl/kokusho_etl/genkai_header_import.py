"""Publish validated links to existing evidence without creating new lexemes."""
import json
from pathlib import Path

from psycopg.types.json import Jsonb

from .database import connect
from .genkai_headers import prepare_links
from .storage import canonical, digest


def stage_links(conn, items):
    conn.execute("""CREATE TEMP TABLE header_links(id bigint PRIMARY KEY, prior_id bigint UNIQUE,
                    original jsonb, prior jsonb, updated jsonb, summary text, terms text) ON COMMIT DROP""")
    with conn.cursor().copy('COPY header_links FROM STDIN') as copy:
        for base, prior, updated in items:
            sense = updated['senses'][0]
            original, modern = sense['definition_original'], sense['definition_modern']
            copy.write_row((int(base['id']),int(prior['id']),Jsonb(base),Jsonb(prior),Jsonb(updated),
                            modern or original, original + ('\n'+modern if modern else '')))


def verify_current(conn, replay):
    mismatch = conn.execute("""SELECT h.id, h.prior_id FROM header_links h
        LEFT JOIN published.entry_details i ON i.lexeme_id=h.id
        LEFT JOIN published.entry_details p ON p.lexeme_id=h.prior_id
        LEFT JOIN published.entry_documents d ON d.lexeme_id=h.id
        WHERE p.detail IS DISTINCT FROM h.prior OR d.lexeme_id IS NULL OR
              i.detail IS DISTINCT FROM (CASE WHEN %s THEN h.updated ELSE h.original END)
              OR (%s AND (d.summary IS DISTINCT FROM h.summary OR right(d.search_text,length(h.terms))<>h.terms))
        LIMIT 1""",(replay,replay)).fetchone()
    if mismatch:
        raise ValueError(f'Changed or missing published Genkai record: {mismatch}')


def update_public(conn, report):
    conn.execute("""UPDATE published.entry_details d SET detail=h.updated
                    FROM header_links h WHERE d.lexeme_id=h.id""")
    conn.execute("""UPDATE published.entry_documents d SET summary=h.summary,
                    search_text=d.search_text||chr(10)||h.terms FROM header_links h WHERE d.lexeme_id=h.id""")
    card = conn.execute('SELECT detail FROM published.sources WHERE id=992954 FOR UPDATE').fetchone()['detail']
    card['index_linked_count'] += report['linked']
    card['index_only_count'] -= report['linked']
    card['unlinked_ocr_count'] -= report['linked']
    card['modern_entry_count'] = card.get('modern_entry_count',0) + report['modern']
    card['header_bound_count'] = report['linked']
    card['processing_notice'] = (
        f"国語研『言海』見出し索引 {card['index_entry_count']:,}件（CC BY 4.0）のうち"
        f" {card['index_linked_count']:,}件をNDLの未校正OCR語義に対応付けました。"
        f"このうち {report['linked']:,}件は原文冒頭の読み・品詞・表記を照合しました。"
        "索引自体に語義は含まれません。現代語の説明は未校正のAI説明案です。")
    conn.execute('UPDATE published.sources SET detail=%s WHERE id=992954',(Jsonb(card),))
    conn.execute("""INSERT INTO published.provisional_releases VALUES('genkai-headers',%s,%s)""",
                 (report['artifact_id'], Jsonb(report)))
    versions = conn.execute('SELECT source_id,artifact_id FROM published.provisional_releases ORDER BY source_id').fetchall()
    conn.execute("""UPDATE published.release_info SET detail=detail||jsonb_build_object(
                    'version',%s::text,'published_at',now(),
                    'sense_count',(SELECT sum(jsonb_array_length(detail->'senses')) FROM published.entry_details))
                    WHERE singleton""",(digest(canonical(versions)),))


def import_headers(publish=False):
    report, items = prepare_links()
    if not publish:
        return dict(report,status='dry_run')
    policy = json.loads(Path('data/editorial/publication-policy.json').read_text())
    if policy.get('mode') != 'provisional' or policy.get('authorized_by') != 'user':
        raise ValueError('Provisional publication policy required')
    with connect(publisher=True) as conn:
        conn.execute('SELECT pg_advisory_xact_lock(724019)')
        versions = {r['source_id']:r['artifact_id'] for r in conn.execute(
            'SELECT source_id,artifact_id FROM published.provisional_releases').fetchall()}
        if versions.get('ninjal-genkai') != report['index'] or versions.get('992954') != report['ocr']:
            raise ValueError('Unexpected index or OCR release')
        replay = 'genkai-headers' in versions
        if replay and versions['genkai-headers'] != report['artifact_id']:
            raise ValueError('Reconcile existing header links first')
        stage_links(conn, items)
        verify_current(conn, replay)
        if not replay:
            update_public(conn, report)
            verify_current(conn, True)
    return dict(report,status='unchanged' if replay else 'published')
