"""Batch original Genkai columns for vision review. Never infer that an unread cell was checked."""
import argparse
import json
from io import BytesIO
from pathlib import Path

from kokusho_etl.storage import canonical, digest, load_json, save_immutable
from scripts.scan_review import GENKAI, OUT, compile_review, read_plan, require


def packet_rows(item, images):
    """Only complete, separate columns with a likely standalone noun label."""
    if (item['pid'] != '992954' or item.get('overlaps') != {} or item.get('unlocated')
            or item.get('ai', {}).get('action') != 'hold' or item['reason'] == 'editorial_hold'
            or len(item['boxes']) != (4 if item['title'] else 3) or ';' in item['title']):
        return None
    if (not any(r['text'] == '(名)' for r in item['checks'][1]['readings'])
            or not any(r['text'].endswith('。') for r in item['checks'][-1]['readings'])
            or any(n != item['page'] for n, _ in item['boxes'])):
        return None
    image = images[f"992954/{item['page']}"]
    lines = [image['lines'][box] for _, box in item['boxes']]
    if (max(r[2] for r in lines) - min(r[0] for r in lines) > 125
            or lines[-1][3]-lines[0][1] > 820
            or any(not -10 <= b[1]-a[3] <= 48 for a, b in zip(lines, lines[1:]))):
        return None
    return lines


def sheets(version, output, limit):
    from PIL import Image, ImageDraw
    source = (OUT / f'v{version}.html').read_text()
    data, _ = json.JSONDecoder().raw_decode(source.split('const data=', 1)[1])
    require(data['plan'] == read_plan(version)[0] and data['ocr']['auto'], 'Build --auto first')
    manifest = dict(version=version, plan=data['plan'], sheets={}, cells={})
    pending = []
    for item in data['items']:
        lines = packet_rows(item, data['images'])
        if lines:
            pending.append((item, lines))
    pending.sort(key=lambda pair: (len(pair[0]['ai']['reasons']), pair[0]['page'], pair[0]['key']))
    pending = pending[:limit]
    require(pending, 'No eligible columns')
    for start in range(0, len(pending), 12):
        group = pending[start:start+12]
        sheet = Image.new('RGB', (160*len(group), 950), 'white')
        draw = ImageDraw.Draw(sheet)
        name = f'columns-{start:04}.png'
        for i, (item, lines) in enumerate(group):
            page = item['page']
            raw = (GENKAI / f'{page}.jpg').read_bytes()
            sha = data['images'][f'992954/{page}']['sha']
            require(digest(raw) == sha, 'Source image changed')
            left = (min(r[0] for r in lines)+max(r[2] for r in lines))//2 - 77
            top = lines[0][1]-40
            with Image.open(BytesIO(raw)) as image:
                sheet.paste(image.crop((left, top, left+154, top+915)), (i*160, 30))
            key = item['key']
            draw.text((i*160+5, 4), key, fill='black', font_size=16)
            manifest['cells'][key] = dict(sheet=name, column=i, page=page, sha=sha, receipt=item['receipt'],
                                          boxes=item['boxes'], lines=lines, readings=item['checks'][-1]['readings'])
        encoded = BytesIO()
        sheet.save(encoded, format='PNG', compress_level=2)
        save_immutable(output / name, encoded.getvalue())
        manifest['sheets'][name] = digest(encoded.getvalue())
    save_immutable(output / 'manifest.json', canonical(manifest))
    print(len(pending), 'columns', len(manifest['sheets']), 'sheets')


def pack(manifest_path, readings, output):
    manifest = load_json(manifest_path)
    version = manifest['version']
    plan, rows = read_plan(version)
    require(plan == manifest['plan'], 'Changed plan')
    by_key = {row['key']: row for row in rows}
    for name, sha in manifest['sheets'].items():
        require(Path(name).name == name and digest((manifest_path.parent/name).read_bytes()) == sha, 'Sheet changed')
    decisions = []
    seen = set()
    for row in readings.read_text().splitlines():
        key, kana, title, definition = row.split('\t')
        require(key not in seen, f'Duplicate reading: {key}')
        seen.add(key)
        cell = manifest['cells'][key]
        if (kana != by_key[key]['reading'] or title != by_key[key]['headword']
                or not definition.endswith('。') or any(c in definition for c in '〓�□')
                or definition not in [cell['lines'][-1][4], *(r['text'] for r in cell['readings'])]):
            print(key, 'hold: transcription needs another reading')
            continue
        quotes = [kana, '（名）'] + ([title] if title else []) + [definition]
        parts = [dict(page=p, box=i, sha=cell['sha'], xyxy=line[:4], ocr=line[4], quote=quote,
                      role='1' if j == len(quotes)-1 else 'H')
                 for j, ((p, i), line, quote) in enumerate(zip(cell['boxes'], cell['lines'], quotes, strict=True))]
        decisions.append(dict(key=key, sha=cell['sha'], receipt=cell['receipt'], action='transcribe',
                              inspected=True, inspected_by='AI vision', parts=parts,
                              note=f"AI原画像校訂。{cell['page']}コマの名詞表示と本文を原画像の欄で照合。人手未確認。",
                              sheet_sha256=manifest['sheets'][cell['sheet']], column=cell['column']))
    batch = dict(plan=plan, version=version, decisions=decisions)
    compile_review(batch)
    save_immutable(output, canonical(batch))
    print(len(decisions), 'transcriptions')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='mode', required=True)
    create = sub.add_parser('sheets')
    create.add_argument('version', type=int)
    create.add_argument('directory', type=Path)
    create.add_argument('--limit', type=int, default=180)
    collect = sub.add_parser('pack')
    collect.add_argument('manifest', type=Path)
    collect.add_argument('readings', type=Path, help='AI-read TSV: key, reading, heading (may be empty), definition')
    collect.add_argument('output', type=Path)
    args = parser.parse_args()
    if args.mode == 'sheets':
        sheets(args.version, args.directory, args.limit)
    else:
        pack(args.manifest, args.readings, args.output)


if __name__ == '__main__':
    main()
