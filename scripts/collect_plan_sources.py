"""Acquire selected editions from PLAN.md, recording each actual outcome.

Run: ./scripts/compose run --rm --entrypoint python etl scripts/collect_plan_sources.py
This is an explicit finite acquisition job, not a recurring API service.
"""
import datetime as dt
import json
from pathlib import Path
import yaml
from kokusho_etl.providers import Downloader, fetch_source, source_config
from kokusho_etl.ocr import load_ocr
from kokusho_etl.storage import canonical, digest, save_immutable


# One selected edition per work; volumes remain individually attributable.
SELECTED = [
    ('言海', '992954'),
    ('大日本国語辞典', '1870620'), ('大日本国語辞典', '1870644'),
    ('大日本国語辞典', '1870670'), ('大日本国語辞典', '1870700'),
    ('大日本国語辞典', '1870727'),
    ('辞林', '863016'),
    *[('類聚名義抄', str(pid)) for pid in range(2586890, 2586902)],
    ('色葉字類抄', '3438233'), ('色葉字類抄', '3438234'), ('色葉字類抄', '3438235'),
    ('下學集', '2538644'), ('節用集', '3439535'),
]


def register_source(expected_title, pid, client):
    """Register only metadata-identified editions whose IIIF explicitly says PDM."""
    path = Path('data/sources.yml')
    config = yaml.safe_load(path.read_text())
    if any(s['external_id'] == pid and s['provider'] == 'ndl' for s in config['sources']):
        return source_config('ndl', pid)
    urls = {'metadata': f'https://lab.ndl.go.jp/dl/api/book/{pid}',
            'manifest': f'https://dl.ndl.go.jp/api/iiif/{pid}/manifest.json'}
    objects = {}
    for name, url in urls.items():
        content, record = client.get(url)
        save_immutable(Path('data/raw/objects') / record['sha256'], content)
        save_immutable(Path('data/raw/request_history') / digest(url.encode()) /
                       f'{digest(canonical(record))}.json', canonical(record))
        objects[name] = json.loads(content)
    meta, manifest = objects['metadata'], objects['manifest']
    if meta.get('id') != pid or expected_title not in meta.get('title', ''):
        raise ValueError('Book identity/title mismatch')
    if manifest.get('@id') != urls['manifest']:
        raise ValueError('IIIF identity mismatch')
    rights = [m.get('value') for m in manifest.get('metadata', [])
              if m.get('label') == 'Access Restrictions']
    if rights != ['PDM']:
        raise ValueError(f'Not verified PDM: {rights}')
    source = dict(provider='ndl', external_id=pid, title=meta['title'],
                  author=meta.get('responsibility'),
                  edition_label=' · '.join(str(meta.get(k) or '') for k in ('volume','publisher','published')).strip(' ·'),
                  publication_year_from=meta.get('publishyear'), publication_year_to=meta.get('publishyear'),
                  catalog_url=f'https://ndlsearch.ndl.go.jp/books/R100000039-I{pid}',
                  source_url=f'https://dl.ndl.go.jp/pid/{pid}', iiif_manifest_url=urls['manifest'],
                  rights='PDM', rights_url='https://lab.ndl.go.jp/service/tsugidigi/',
                  rights_status='approved', acquisition_status='metadata_verified',
                  quality_status='uncorrected_ocr', rights_review={
                      'reviewer':'Codex — official IIIF PDM and NDL terms checked',
                      'checked_at':dt.datetime.now(dt.timezone.utc).isoformat(),
                      'evidence_url':urls['manifest'], 'display':True,'transform':True,'redistribute':True,
                      'note':'加工表示と自由な二次利用の表示を保持。有限の資料取得。'})
    config['sources'].append(source)
    temporary = path.with_suffix('.yml.tmp')
    temporary.write_text(yaml.safe_dump(config,allow_unicode=True,sort_keys=False))
    temporary.replace(path)
    if source_config('ndl',pid) != source:
        raise ValueError('Source manifest write did not round-trip')
    return source


def main():
    evidence = Path('docs/evidence/source-acquisition.json')
    results = []
    client = Downloader()
    for title, pid in SELECTED:
        print(f'Checking {title} {pid}',flush=True)
        try:
            source = register_source(title,pid,client)
            batch = fetch_source(source)
            result = load_ocr(source)
            results.append(dict(title=title,id=pid,status='loaded',batch_id=batch,**result))
        except Exception as error:
            results.append(dict(title=title,id=pid,status='unavailable',error=f'{type(error).__name__}: {error}'))
        evidence.write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n')
        print(json.dumps(results[-1],ensure_ascii=False),flush=True)
    print(f'Loaded {sum(r["status"]=="loaded" for r in results)} of {len(results)} selected source volumes',flush=True)


if __name__ == '__main__':
    main()
