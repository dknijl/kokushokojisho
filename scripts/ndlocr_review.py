"""Compare local OCR runs against the project's AI transcriptions after inference."""
import argparse
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from html import escape
import json
from pathlib import Path
if __package__:
    from .ndlocr_fusion import combine, letters, load_rules
else:
    from ndlocr_fusion import combine, letters, load_rules

from kokusho_etl.storage import digest, load_json
from kokusho_etl.langextract.printed_layout import CONFIG

ROOT = Path('data/processed/ndlocr')
BOOKS = {'992954': ('genkai', '言海'), '863016': ('jirin', '辞林')}
FIELDS = ('original', 'ndlocr', 'proposal')


def propose(original, reading, distance):
    if original == reading:
        return original
    a, b = letters(original), letters(reading)
    if '〓' not in reading and len(b) > len(a) >= 5 and 4 * distance(a, b) <= len(a):
        return reading
    if '〓' not in original:
        return original

    # Repair only aligned missing glyphs. Do not copy neighboring substitutions.
    result = list(original)
    for tag, i, j, k, end in SequenceMatcher(None, original, reading, autojunk=False).get_opcodes():
        if tag == 'replace' and j - i == end - k <= 3:
            for offset in range(j - i):
                if original[i + offset] == '〓' and reading[k + offset].isalpha():
                    result[i + offset] = reading[k + offset]
    return ''.join(result)


def page_text(lines, field):
    tiers = []
    cursor = 0
    for line in lines:
        if type(line['tier']) is not int or line['tier'] < 0:
            raise ValueError('Invalid print tier')
        if line['tier'] == len(tiers):
            if tiers:
                cursor += 1
            tiers.append([])
        if line['tier'] != len(tiers) - 1:
            raise ValueError('Unexpected print tier order')
        end = cursor + len(line['original'])
        if (type(line['start']) is not int or type(line['end']) is not int
                or end == cursor or (line['start'], line['end']) != (cursor, end)):
            raise ValueError('Line offset mismatch')
        cursor = end
        tiers[-1].append(line[field])
    return '\n'.join(''.join(tier) for tier in tiers)


def separate_side_readings(lines):
    """Build an optional Genkai body view. Keep all raw readings and their original offsets."""
    columns = defaultdict(list)
    for row in lines:
        x, y, w, h = row['input_xywh']
        if w >= 36:
            columns[row['tier']].append((x+w, y, w, h, row['start']))
    links = []
    for row in lines:
        x, y, w, h = row['input_xywh']
        row['body'] = row['ndlocr']
        row['combined_body'] = row['combined']
        if w > 32:
            continue
        # The small vertical reading runs along the right of a taller body
        # column. Keep uncertain and multiply anchored boxes in the body.
        anchors = [start for edge,top,width,height,start in columns[row['tier']]
                   if abs(x-edge) <= 10 and 100*w <= 72*width and 13*h <= 10*height
                   and top-15 <= y and y+h <= top+height+15]
        if len(anchors) == 1:
            links.append(dict(start=row['start'],anchor_start=anchors[0],reading=row['ndlocr']))
            row['body'] = row['combined_body'] = ''
    return links


def samples(lines, groups, counts):
    """Only score entries bounded by complete regions in the original coordinate system."""
    starts = {line['start']: i for i, line in enumerate(lines)}
    ends = {line['end']: i + 1 for i, line in enumerate(lines)}
    for group in groups:
        for entry in group:
            if entry.get('hold'):
                counts['held'] += 1
                continue
            spans = entry['ranges'] if 'ranges' in entry else [entry['range']]
            if (not spans or any(type(a) is not int or type(b) is not int or not 0 <= a < b
                                 for a,b in spans)
                    or any(b > c for (_,b),(c,_) in zip(spans,spans[1:]))):
                raise ValueError('Expected ordered, non-overlapping OCR ranges')
            if any(a not in starts or b not in ends for a, b in spans):
                counts['partial'] += 1
                continue
            selected = [line for a, b in spans for line in lines[starts[a]:ends[b]]]
            reference = letters(entry['quote'])
            yield reference, selected


def score(lines, groups, distance, engine='lite'):
    counts = Counter()
    fields = (*FIELDS, 'combined') if lines and 'combined' in lines[0] else FIELDS
    if lines and 'unadapted' in lines[0]:
        fields = ('unadapted','ndlocr')
    if lines and 'body' in lines[0]:
        fields = (*fields, 'body', 'combined_body')
    for reference, selected in samples(lines, groups, counts):
        counts['entries'] += 1
        counts['characters'] += len(reference)
        errors = {}
        for key in fields:
            hypothesis = letters(''.join(line[key] for line in selected))
            errors[key] = distance(reference, hypothesis)
            counts[key] += errors[key]
        delta = (errors['ndlocr'] - errors['unadapted'] if 'unadapted' in errors
                 else errors['proposal'] - errors['original'])
        counts['better' if delta < 0 else 'worse' if delta > 0 else 'equal'] += 1
        if 'combined' in errors:
            change = errors['combined'] - errors['ndlocr']
            outcome = 'better' if change < 0 else 'worse' if change > 0 else 'equal'
            counts[f'combined_vs_{engine}_{outcome}'] += 1
        if 'body' in errors:
            delta = errors['body'] - errors['ndlocr']
            counts['body_better' if delta < 0 else 'body_worse' if delta > 0 else 'body_equal'] += 1
    return counts


def reference_groups(page, dictionary):
    source = Path('config/extraction') / f"{dictionary}-{page['page']}-section.json"
    if not source.exists():
        return []
    section = load_json(source)
    if any(section['profile'][k] != page[k] for k in ('source_id', 'page', 'image_sha256', 'ocr_sha256')):
        raise ValueError(f'Reference does not match the OCR source: {source}')
    return section['groups']


def evaluate(page, dictionary, distance):
    return score(page['lines'], reference_groups(page,dictionary), distance,
                 'metal' if page.get('recognizer') == 'PARSeq-MLX' else 'lite')


def percent(counts, field):
    if not counts['characters']:
        return '—'
    return f"{counts[field] / counts['characters']:.2%}"


def render_page(page, counts, title, folder, prefix, engine):
    n = page['page']
    lines = page['lines']
    if engine == 'Metal-v3':
        stem = f"{prefix}{page['source_id']}/{n}"
        differences = [r for r in lines if r['unadapted'] != r['ndlocr']]
        rows = ''.join(
            f"<tr><td>{r['start']}</td><td>{escape(r['unadapted'])}</td>"
            f"<td>{escape(r['ndlocr']) or '〈空欄〉'}</td></tr>" for r in differences)
        return f"""<details id="{engine}-{page['source_id']}-{n}">
        <summary>{title} · {n}　{len(differences)} 行の差分　{counts['entries']} 項目を比較　
        画像認識 {percent(counts,'unadapted')} → 言海用の補正後 {percent(counts,'ndlocr')}</summary>
        <p>補正で傍注や活用形が省かれることがあります。空欄を含む変更箇所を原画像と照合してください。</p>
        <p><a href="../{folder}/{n}.jpg">原画像</a>　<a href="{stem}.unadapted.txt">補正前全文</a>　
        <a href="{stem}.txt">補正後全文</a>　<a href="{stem}.json">全行と座標</a>　
        <a href="{escape(page['url'])}">国立国会図書館</a></p>
        <table><thead><tr><th>元の位置</th><th>補正前</th><th>言海用の補正後</th></tr></thead>
        <tbody>{rows}</tbody></table></details>"""
    differences = [row for row in lines if row['original'] != row['ndlocr']]
    combined = bool(lines and 'combined' in lines[0])
    extra = '<th>統合案</th>' if combined else ''
    rate = ' → ' + percent(counts,'combined') if combined else ''
    link = (f'<a href="{prefix}{page["source_id"]}/{n}.combined.txt">統合案全文</a>'
            if combined else '')
    rows = ''.join(
        f"""<tr><td>{line['start']}</td><td>{escape(line['original'])}</td>
        <td>{escape(line['ndlocr'])}</td>
        <td>{escape(line['proposal']) if line['original'] != line['proposal'] else ''}</td>
        {('<td>' + escape(line['combined']) + '</td>') if combined else ''}</tr>"""
        for line in differences)
    stem = f"{prefix}{page['source_id']}/{n}"
    if lines and 'body' in lines[0]:
        link += (f'　<a href="{stem}.body.txt">本文案 {percent(counts,"body")}</a>'
                 f'　<a href="{stem}.combined-body.txt">統合本文案 {percent(counts,"combined_body")}</a>'
                 f'　<a href="{stem}.side.json">傍注候補と位置</a>')
    return f"""<details id="{engine}-{page['source_id']}-{n}">
    <summary>{title} · {n}　{len(differences)} 行の差分　{counts['entries']} 項目を比較　
    {percent(counts, 'original')} → {percent(counts, 'ndlocr')} → {percent(counts, 'proposal')}{rate}</summary>
    <p><a href="../{folder}/{n}.jpg">原画像</a>　<a href="{stem}.txt">{engine} 全文</a>　
    <a href="{stem}.review.txt">照合案全文</a> {link}　<a href="{stem}.json">全行と座標</a>　
    <a href="{escape(page['url'])}">国立国会図書館</a></p>
    <table><thead><tr><th>元の位置</th><th>取得済み OCR</th><th>{engine}</th><th>照合案</th>{extra}</tr></thead>
    <tbody>{rows}</tbody></table></details>"""


def review(path, layout, distance, prefix, engine):
    page = load_json(path)
    pid, n = page['source_id'], str(page['page'])
    if path != ROOT / prefix / pid / f'{n}.json' or layout['images'][n] != page['image_sha256']:
        raise ValueError(f'Image or page mismatch: {path}')
    lines = page['lines']
    original = page_text(lines, 'original')
    if digest(original.encode()) != page['ordered_sha256']:
        raise ValueError(f'Ordered source text changed: {path}')
    outputs = [('ndlocr', '.txt'), ('proposal', '.review.txt')]
    if engine in ('Lite','Metal','Metal-v2') and pid == '992954':
        from rapidfuzz.distance import Levenshtein
        rules = load_rules(page)
        for line in lines:
            line['combined'] = combine(line['original'],line['ndlocr'],rules,Levenshtein.opcodes,line['input_xywh'])
        outputs.append(('combined','.combined.txt'))
        if engine == 'Metal-v2':
            side = separate_side_readings(lines)
            path.with_suffix('.side.json').write_text(
                json.dumps(side,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
            outputs.extend([('body','.body.txt'), ('combined_body','.combined-body.txt')])
    if engine == 'Metal-v3':
        outputs = [('ndlocr','.txt'),('unadapted','.unadapted.txt')]
        before, after = 'unadapted', 'ndlocr'
    else:
        for line in lines:
            line['proposal'] = propose(line['original'], line['ndlocr'], distance)
        before, after = 'original', 'proposal'
    dictionary, title = BOOKS[pid]
    counts = evaluate(page, dictionary, distance)
    counts.update(pages=1, lines=len(lines),
                  changes=sum(row[before] != row[after] for row in lines))
    for field, ext in outputs:
        path.with_suffix(ext).write_text(page_text(lines, field) + '\n', encoding='utf-8')
    signature = (page['image_sha256'], page['ocr_sha256'], page['ordered_sha256'],
                 [(row['start'], row['end'], row['input_xywh']) for row in lines])
    return counts, signature, render_page(page, counts, title, layout['folder'], prefix, engine)


def paired_results(cli, lite):
    a, signature = cli
    b, other = lite
    if signature != other or any(a[k] != b[k] for k in ('entries', 'characters', 'original')):
        raise ValueError('Cannot compare OCR runs on different regions or references')
    return Counter(pages=1, scored_pages=int(a['characters'] > 0),
                   entries=a['entries'], characters=a['characters'],
                   original=a['original'], cli=a['ndlocr'], lite=b['ndlocr'],
                   lite_wins=int(b['ndlocr'] < a['ndlocr']),
                   cli_wins=int(a['ndlocr'] < b['ndlocr']))


def prediction_files(folder):
    """The same directory may also contain generated N.side.json review files."""
    return sorted((p for p in folder.glob('*.json') if p.stem.isascii() and p.stem.isdecimal()),
                  key=lambda p: int(p.stem), reverse=True)


def main():
    from rapidfuzz.distance import Levenshtein
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--summary', type=Path, default=ROOT / 'summary.json')
    args = parser.parse_args()
    layouts = load_json(CONFIG)
    report = ['''<!doctype html><html lang="ja"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>NDLOCR 原画像との照合</title>
    <style>body{font:16px/1.75 system-ui,sans-serif;max-width:76rem;margin:3rem auto;
    padding:0 1rem;color:#1f2933}a{color:#006254}details{border-top:1px solid #ddd}
    summary{padding:.65rem;cursor:pointer}details[open] summary{background:#e7f2ed}
    table{border-collapse:collapse;width:100%;margin-bottom:1rem}th,td{padding:.55rem;
    border-bottom:1px solid #ddd;text-align:left;vertical-align:top;overflow-wrap:anywhere}
    th:first-child{width:5rem}td:last-child{background:#f3f8f5}</style>
    <h1>NDLOCR　原画像との照合</h1>
    <p>未校正の照合案です。各コマを開くと、行ごとの差分と全文へのリンクを確認できます。
    照合案が空欄の行は取得済み OCR を残しました。
    位置は取得済み OCR を段順に並べた本文の先頭から数えた文字数です。</p>
    <p>各コマの数値は AI 翻刻との文字誤り率です。Metal-v3 は画像だけを使った補正の前後を比較します。
    ほかの方式では、取得済み OCR → 再認識 → 照合案 → 統合案の順に示します。
    統合案の学習には言海219〜350コマの翻刻を使用しました。
    本文案では、右側の小さな文字を傍注候補として分けました。全文にはすべての行が残っています。
    保留項目と行の途中で区切られた項目を除き、文字と数字と〓を比較しました。
    「—」は比較対象がないコマです。</p>''']
    totals = defaultdict(Counter)
    paired_pages = {}
    comparisons = []
    for pid, (_, title) in BOOKS.items():
        runs = defaultdict(dict)
        for engine, prefix in [('Metal-v3','metal-v3/'), ('Metal-v2','metal-v2/'), ('Metal','metal/'),
                               ('Lite', 'lite/'), ('CLI', '')]:
            paths = prediction_files(ROOT / prefix / pid)
            if paths:
                report.append(f'<h2>{title} · NDLOCR {engine}</h2>')
            for path in paths:
                counts, signature, html = review(path, layouts[pid], Levenshtein.distance, prefix, engine)
                report.append(html)
                totals[f'{pid}_{engine}'].update(counts)
                runs[engine][path.stem] = counts, signature
        shared = runs['CLI'].keys() & runs['Lite'].keys()
        if shared:
            paired_pages[pid] = sorted(map(int, shared))
            summary = totals[f'{pid}_paired']
            for n in shared:
                pair = paired_results(runs['CLI'][n], runs['Lite'][n])
                summary.update(pair)
                if pid == '992954':
                    totals['genkai_pilot' if 207 <= int(n) <= 218 else 'genkai_other'].update(pair)
            comparisons.append(f"""<tr><td>{title}</td><td>{len(shared)}</td>
                <td>{summary['entries']}</td><td>{percent(summary, 'original')}</td>
                <td>{percent(summary, 'cli')}</td><td>{percent(summary, 'lite')}</td></tr>""")
    if comparisons:
        report.insert(1, """<h2>同じ領域での比較</h2><table><thead><tr><th>資料</th>
        <th>コマ数</th><th>項目数</th><th>取得済み OCR</th><th>CLI</th><th>Lite</th>
        </tr></thead><tbody>""" + ''.join(comparisons) + '</tbody></table>')
    if not totals:
        parser.error('No local NDLOCR results')
    (ROOT / 'index.html').write_text('\n'.join(report) + '</html>\n', encoding='utf-8')
    result = dict(totals, paired_pages=paired_pages)
    args.summary.write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
    print(args.summary.read_text())


if __name__ == '__main__':
    main()
