"""Load complete, attributable NDL OCR pages without claiming editorial approval."""
import json
import re
from psycopg.rows import tuple_row
from psycopg.types.json import Jsonb
from .database import connect
from .storage import canonical, digest
from .providers import artifact, batch_for, check_rights, safe_url


def prepare_pages(source, fulltext, manifest):
    """Reject mixed identities or incomplete canvas coverage before any DB write."""
    pid = source['external_id']
    if source['provider'] != 'ndl' or not isinstance(pid, str) or not re.fullmatch('[1-9][0-9]*', pid):
        raise ValueError('This OCR adapter accepts NDL sources only')
    sequence, = manifest['sequences']
    canvases = sequence['canvases']
    by_page = {}
    for canvas in canvases:
        label = canvas['label']
        if not re.fullmatch('[1-9][0-9]*', str(label)):
            raise ValueError('Invalid IIIF page label')
        n = int(label)
        if n in by_page or not 1 <= n <= len(canvases):
            raise ValueError('Non-contiguous or duplicate IIIF page labels')
        if canvas['@id'] != f'https://dl.ndl.go.jp/api/iiif/{pid}/canvas/{n}':
            raise ValueError('IIIF canvas identity mismatch')
        by_page[n] = canvas['@id']
    pages = []
    for row in fulltext['list']:
        number = row['page']
        if (type(number) is not int or number not in by_page
                or row['book'] != pid or row['id'] != f'{pid}_{number}'
                or not isinstance(row['contents'], str)):
            raise ValueError('OCR page identity, text or canvas mismatch')
        pages.append((row['id'], pid, number, row['contents'],
                      f'https://dl.ndl.go.jp/pid/{pid}/1/{number}', by_page.pop(number)))
    if not pages or by_page:
        raise ValueError('OCR does not cover every IIIF canvas; source remains unmodified')
    return pages


def checked_batch(source):
    check_rights(source)
    batch_id, batch = batch_for(source)
    check_rights(batch['source'])
    if source['rights'] != 'PDM' or batch['source']['rights'] != 'PDM':
        raise ValueError('Expected verified PDM sources')
    if source['iiif_manifest_url'] != batch['source']['iiif_manifest_url']:
        raise ValueError('Manifest identity mismatch')
    if digest(canonical(batch)) != batch_id:
        raise ValueError('OCR batch identity mismatch')
    return batch_id, batch


def read_ocr(batch):
    source = batch['source']
    manifest = json.loads(artifact(batch, 'manifest.json'))
    if manifest.get('@id') != source['iiif_manifest_url']:
        raise ValueError('Manifest identity mismatch')
    restrictions = [m.get('value') for m in manifest.get('metadata', [])
                    if m.get('label') == 'Access Restrictions']
    if restrictions != ['PDM']:
        raise ValueError('OCR publication currently supports verified PDM sources only')
    fulltext = json.loads(artifact(batch, 'fulltext.json'))
    return manifest, fulltext['list'], prepare_pages(source, fulltext, manifest)


def load_ocr(source):
    """Atomically replace one complete source from its immutable, checked assets."""
    batch_id, batch = checked_batch(source)
    manifest, _, pages = read_ocr(batch)
    sha = batch['files']['fulltext.json']['sha256']
    detail = {key: source.get(key) for key in ('title','author','edition_label','provider',
              'external_id','source_url','catalog_url','iiif_manifest_url')}
    for key in ('source_url','catalog_url','iiif_manifest_url'):
        safe_url(detail[key])
    detail.update(id=source['external_id'], page_count=len(pages),
                  text_page_count=sum(bool(p[3].strip()) for p in pages),
                  rights={'label':source['rights'],'url':safe_url(source['rights_url'])},
                  license_url='https://creativecommons.org/publicdomain/mark/1.0/deed.ja',
                  rights_evidence_url=safe_url(source['iiif_manifest_url']),
                  iiif_terms_url=safe_url(manifest['license']),
                  rights_checked_at=source['rights_review']['checked_at'],
                  ocr_status='uncorrected', artifact_sha256=sha, batch_id=batch_id,
                  processing_notice='NDLのOCR本文をコマ単位で検索できるよう加工しています。未校正のため誤読・脱字・読み順の乱れがあります。現代語の説明ではありません。国立国会図書館による編集ではありません。PDM資料は自由に二次利用できます。')
    with connect(publisher=True) as conn:
        conn.execute('SELECT pg_advisory_xact_lock(724019)')
        conn.execute('''INSERT INTO published.ocr_sources(id,detail,artifact_sha256) VALUES(%s,%s,%s)
          ON CONFLICT(id) DO UPDATE SET detail=EXCLUDED.detail,
          artifact_sha256=EXCLUDED.artifact_sha256,loaded_at=now()''',
          (source['external_id'],Jsonb(detail),sha))
        # Compare every column, including text. A matching receipt alone cannot
        # detect missing or damaged rows. Keep unchanged PGroonga entries intact.
        with conn.cursor(row_factory=tuple_row) as cursor:
            cursor.execute("""SELECT id,source_id,page,raw_text,source_url,canvas_id
                              FROM published.ocr_pages WHERE source_id=%s""", (detail['id'],))
            old = set(cursor)
            changed = [row for row in pages if row not in old]
            stale = [row[2] for row in old.difference(pages)]
            if stale:
                cursor.execute('DELETE FROM published.ocr_pages WHERE source_id=%s AND page=ANY(%s)',
                               (detail['id'], stale))
            if changed:
                with cursor.copy('COPY published.ocr_pages(id,source_id,page,raw_text,source_url,canvas_id) FROM STDIN') as copy:
                    for page in changed:
                        copy.write_row(page)
    return {'source_id':source['external_id'],'pages':len(pages),'artifact_sha256':sha}
