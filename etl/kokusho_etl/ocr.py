"""Load complete, attributable NDL OCR pages without claiming editorial approval."""
import json
from psycopg.types.json import Jsonb
from .database import connect
from .providers import artifact, batch_for, check_rights, safe_url


def prepare_pages(source, fulltext, manifest):
    """Reject mixed identities or incomplete canvas coverage before any DB write."""
    pid = source['external_id']
    if source['provider'] != 'ndl':
        raise ValueError('This OCR adapter accepts NDL sources only')
    canvases = manifest['sequences'][0]['canvases']
    by_page = {int(c['label']): safe_url(c['@id']) for c in canvases}
    if set(by_page) != set(range(1,len(canvases)+1)) or len(by_page) != len(canvases):
        raise ValueError('Non-contiguous or duplicate IIIF page labels')
    pages = []
    seen = set()
    for row in fulltext['list']:
        number = row['page']
        if (type(number) is not int or number < 1 or number in seen
                or row['book'] != pid or row['id'] != f'{pid}_{number}'
                or number not in by_page or not isinstance(row['contents'], str)):
            raise ValueError('OCR page identity, text or canvas mismatch')
        seen.add(number)
        pages.append((row['id'], pid, number, row['contents'],
                      safe_url(f'https://dl.ndl.go.jp/pid/{pid}/1/{number}'), by_page[number]))
    if not pages or seen != set(by_page):
        raise ValueError('OCR does not cover every IIIF canvas; source remains unmodified')
    return pages


def load_ocr(source):
    """Atomically replace one complete source from its immutable, checked assets."""
    check_rights(source)
    batch_id, batch = batch_for(source)
    check_rights(batch['source'])
    manifest = json.loads(artifact(batch, 'manifest.json'))
    if manifest.get('@id') != source['iiif_manifest_url']:
        raise ValueError('Manifest identity mismatch')
    restrictions = [m.get('value') for m in manifest.get('metadata', [])
                    if m.get('label') == 'Access Restrictions']
    if source['rights'] != 'PDM' or restrictions != ['PDM']:
        raise ValueError('OCR publication currently supports verified PDM sources only')
    pages = prepare_pages(source, json.loads(artifact(batch, 'fulltext.json')), manifest)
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
        conn.execute('DELETE FROM published.ocr_pages WHERE source_id=%s',(source['external_id'],))
        with conn.cursor().copy('COPY published.ocr_pages(id,source_id,page,raw_text,source_url,canvas_id) FROM STDIN') as copy:
            for page in pages:
                copy.write_row(page)
    return {'source_id':source['external_id'],'pages':len(pages),'artifact_sha256':sha}
