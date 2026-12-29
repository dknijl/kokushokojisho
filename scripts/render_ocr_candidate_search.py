"""Build an offline reader for a read-only snapshot of unreviewed OCR candidates."""
import argparse
import base64
from collections import Counter
import gzip
import json
from pathlib import Path
from urllib.parse import urlsplit


NAMES = {
    '992954': ('言海', '言海'),
    '863016': ('辞林', '辞林'),
    '1870620': ('大日本国語辞典', '巻一'),
    '1870644': ('大日本国語辞典', '巻二'),
    '1870670': ('大日本国語辞典', '巻三'),
    '1870700': ('大日本国語辞典', '巻四'),
    '1870727': ('大日本国語辞典', '巻五'),
    '3438233': ('色葉字類抄', '上巻'),
    '3438234': ('色葉字類抄', '中巻'),
    '3438235': ('色葉字類抄', '下巻'),
    '3439535': ('育徳財団本節用集', '育徳財団本節用集'),
    '2538644': ('下學集', '下學集'),
}


def read(path):
    records = []
    seen = set()
    counts = Counter()
    with path.open() as stream:
        for line in stream:
            row = json.loads(line)
            key = row['category'], row['source_id'], row['id']
            source = urlsplit(row['url'])
            if (key in seen or row['source_id'] not in NAMES or row['category'] not in ('headword', 'region')
                    or source.scheme != 'https' or source.netloc != 'dl.ndl.go.jp'
                    or source.path != f"/pid/{row['source_id']}/1/{row['page']}"):
                raise ValueError(f'Invalid or repeated OCR candidate: {key}')
            seen.add(key)
            counts[row['category'], NAMES[row['source_id']][0]] += 1
            records.append([row[k] for k in ('category', 'source_id', 'id', 'headword', 'reading',
                                             'body', 'page', 'label', 'url')])
    if not records or set(NAMES) - {r[1] for r in records}:
        raise ValueError('Missing a dictionary edition in the OCR search snapshot')
    return dict(names=NAMES, rows=records), counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('snapshot', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    data, counts = read(args.snapshot)
    payload = json.dumps(data, ensure_ascii=False, separators=(',', ':')).encode()
    compressed = base64.b64encode(gzip.compress(payload, compresslevel=6, mtime=0)).decode()
    template = Path(__file__).with_name('ocr_candidate_search.html').read_text()
    with args.output.open('x') as stream:
        stream.write(template.replace('<!-- SNAPSHOT -->', compressed))
    print(json.dumps([dict(category=category, dictionary=name, rows=n) for (category,name),n in counts.items()],
                     ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
