"""Build wide review sheets for still-empty Jirin entries, grouped by original page."""
import argparse
from bisect import bisect_left
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from html import escape
from io import BytesIO
import json
from pathlib import Path
import os
import re

from PIL import Image, ImageDraw

from kokusho_etl.storage import canonical, digest, save_immutable
from scripts.review_sources import checked_scan, review_pages, scan_crops

SOURCE = '863016'
ANCHOR = re.compile(r'^[(（{]?[ぁ-ゖァ-ヺ][^\[「〔【()]{0,30}[\[「〔【][^\]」〕】]{1,40}[\]」〕】]\(')


def pending_rows(rows, requested=None):
    # The current empty-definition export is authoritative. Old manifests
    # describe work attempted, including holds, not successful publication.
    pending = {}
    for row in rows:
        key = row['id']
        if requested is not None and key not in requested:
            continue
        if key in pending or row['heading']['source_id'] != SOURCE:
            raise ValueError(f'Duplicate or wrong source: {key}')
        if row.get('senses') or any(f['name'] == 'definition' for f in row['fields']):
            continue
        pending[key] = row
    return list(pending.values())


def source_images(roots, numbers):
    paths = {}
    for root in roots:
        for n in numbers - paths.keys():
            path = root / f'{n}.jpg'
            if path.is_file() and path.with_suffix('.iiif.json').is_file():
                paths[n] = path
        if len(paths) == len(numbers):
            break
    return paths


def body_window(row, text, tokens, starts, anchors):
    h = row['heading']
    start = h['span_end']
    if text[h['span_start']:start] != h['quote']:
        raise ValueError(f'Heading changed: {row["key"]}')
    at = bisect_left(anchors, start)
    if at == len(anchors):
        return 'next-heading'
    end = anchors[at]
    i = bisect_left(starts, start)
    tail = tokens[i:bisect_left(starts, end)]
    if not tail or text[start:tail[0][1]] not in ('', ' '):
        return 'ocr-start'
    start = tail[0][1]
    x, y, w, hgt = h['bbox']
    l, t, r, b = x, y, x+w, y+hgt
    spans = []
    for token in tail[:10]:
        _, a, z, (left, top, right, bottom) = token
        if z-start > 360 or z > end or (spans and text[spans[-1][2]:a] not in ('', ' ')):
            break
        l,t,r,b = min(l,left), min(t,top), max(r,right), max(b,bottom)
        box = [int(l)-10, int(t)-10, int(r)+10, int(b)+10]
        if min(box[:2]) < 0 or box[2]-box[0] > 960 or box[3]-box[1] > 2250:
            break
        spans.append(token)
        bounds = box
    if not spans:
        return 'wide'
    stop = spans[-1][2]
    return dict(row, body=text[start:stop], body_spans=spans, bounds=bounds,
                body_scope='full' if stop == end else 'first_visible_senses',
                ocr_terminal_punctuation='。' in text[start:stop],
                next_span=tokens[bisect_left(starts, end)])


def select(rows, roots):
    by_page = defaultdict(list)
    for row in rows:
        by_page[row['page']].append(row)
    images = source_images(roots, set(by_page))
    held = defaultdict(list)
    jobs = []
    for (_, n), page in review_pages((SOURCE,n) for n in by_page):
        text = page['raw_text']
        tokens = [[n,a,b,box] for a,b,*box in page['line_regions']]
        starts = [a for _,a,_,_ in tokens]
        anchors = [a for _,a,b,_ in tokens if ANCHOR.match(text[a:b])]
        cards = []
        for row in by_page[n]:
            heading = row['heading']
            if (heading['canvas_id'], heading['source_url'], heading['page']) != (
                    page['iiif_canvas_id'], page['source_url'], n):
                raise ValueError(f'Heading source changed: {row["key"]}')
            card = body_window(row, text, tokens, starts, anchors) if n in images else 'cache'
            if isinstance(card, str):
                held[card].append({k:row[k] for k in ('key','id','page','headword','reading')})
            else:
                cards.append(card)
        if cards:
            cards.sort(key=lambda c: (c['body'].count('〓'), abs(len(c['body'])-38)))
            jobs.append((images[n], page, tokens, cards))
    jobs.sort(key=lambda job: (-len(job[3]), job[1]['page']))
    return jobs, held


def widen(card, size, tokens):
    l,t,r,b = card['bounds']
    box = [max(0,l-290), max(0,t-5), min(size[0],r+255), min(size[1],b+160)]
    h = card['heading']
    known = {(a,b) for _,a,b,_ in card['body_spans']}
    known.add((h['span_start'], h['span_end']))
    for piece in tokens:
        _,a,b,(left,top,right,bottom) = piece
        if ((a,b) not in known and box[0] <= left < right <= box[2]
                and box[1] <= top < bottom <= box[3]):
            card['body_spans'].append(piece)
    card['bounds'] = box


def render_page(job, output):
    path, page, tokens, cards = job
    text = page['raw_text']
    results = []
    with checked_scan(path, page['iiif_canvas_id'], page['input_sha256']) as (image, raw, sha):
        for card in cards:
            widen(card, image.size, tokens)
        crops = scan_crops(image, raw, [c['bounds'] for c in cards])
        for card, tile in zip(cards, crops, strict=True):
            slot = card['slot']
            dest = output / f'wide-{slot}.png'
            buf = BytesIO()
            tile.save(buf, format='PNG', compress_level=2)
            encoded = buf.getvalue()
            save_immutable(dest, encoded)
            card.update(image=str(path), sha=sha, crop=dest.name, crop_sha=digest(encoded))
            parts = [[i,text[a:b]] for i,(_,a,b,_) in enumerate(card['body_spans'])]
            tile.thumbnail((420,745))
            results.append((card, [slot,card['headword'],parts], tile))
    return results


def write_json(path, value):
    save_immutable(path, (json.dumps(value, ensure_ascii=False)+'\n').encode())


def render(jobs, output):
    slot = 0
    for _,_,_,cards in jobs:
        for card in cards:
            slot += 1
            card['slot'] = slot
    with ThreadPoolExecutor(max_workers=3) as pool:
        results = [item for group in pool.map(lambda job: render_page(job, output), jobs) for item in group]
    for start in range(0, len(results), 6):
        group = results[start:start+6]
        w = max(tile.width for _,_,tile in group)+8
        h = max(tile.height for _,_,tile in group)+23
        sheet = Image.new('RGB',(3*w, ((len(group)+2)//3)*h),'white')
        draw = ImageDraw.Draw(sheet)
        for j,(card,_,tile) in enumerate(group):
            x,y = j%3*w, j//3*h
            draw.text((x+4,y+2), str(card['slot']), fill='black')
            sheet.paste(tile, (x,y+19))
        buf = BytesIO()
        sheet.save(buf, format='JPEG', quality=94)
        save_immutable(output/f'wide-sheet-{start//6}.jpg', buf.getvalue())
    write_json(output/'wide-fragments.json', [parts for _,parts,_ in results])
    manifest = [card for card,_,_ in results]
    write_json(output/'manifest.json', manifest)
    return manifest


def verify_crops(work, cards):
    """Check the reviewed pixels against current sources, once per page per transaction."""
    grouped = defaultdict(list)
    for card in cards:
        grouped[card['page']].append(card)
    pages = {}
    for (_, n), page in review_pages((SOURCE,n) for n in grouped):
        group = grouped[n]
        path = Path(group[0]['image'])
        with checked_scan(path, page['iiif_canvas_id'], page['input_sha256']) as (image, raw, sha):
            crops = scan_crops(image, raw, [c['bounds'] for c in group])
            for card, crop in zip(group, crops, strict=True):
                if (Path(card['image']) != path or card['sha'] != sha
                        or Path(card['crop']).name != card['crop']):
                    raise ValueError(f'Source changed: {card["key"]}')
                encoded = (work/card['crop']).read_bytes()
                with Image.open(BytesIO(encoded)) as saved:
                    if (digest(encoded) != card['crop_sha'] or saved.size != crop.size
                            or saved.convert('RGB').tobytes() != crop.tobytes()):
                        raise ValueError(f'Crop changed: {card["key"]}')
        pages[SOURCE,n] = dict(text=page['raw_text'], sha256=page['input_sha256'],
                               url=page['source_url'], canvas=page['iiif_canvas_id'])
    return pages


def proposals_for(work, definitions, holds):
    """Validate every selected slot against current source pixels and OCR before writing."""
    raw_manifest = (work/'manifest.json').read_bytes()
    cards = json.loads(raw_manifest)
    rows = {r['slot']: r for r in cards}
    if (len(rows) != len(cards) or not definitions or definitions.keys() | holds.keys() != rows.keys()
            or not definitions.keys().isdisjoint(holds)):
        raise ValueError('Expected one decision or hold per reviewed slot')
    pages = verify_crops(work, [rows[slot] for slot in definitions])
    proposals = []
    for slot, groups in definitions.items():
        candidate = rows[slot]
        n = candidate['page']
        page = pages[SOURCE, n]
        bounds = candidate['bounds']
        if not groups or any(not group for group in groups):
            raise ValueError(f'Empty definition at slot {slot}')

        def segment(position,printed=None,source_text=None):
            number,start,end,box=position
            if number != n or not 0 <= start < end <= len(page['text']):
                raise ValueError('OCR position outside its page')
            raw=page['text'][start:end]
            l,t,r,b=map(int,box)
            if source_text is not None:
                if raw.count(source_text) != 1:
                    raise ValueError('Ambiguous source text')
                offset=raw.index(source_text)
                step=(b-t)/len(raw)
                t,b=round(t+step*offset),round(t+step*(offset+len(source_text)))
                start,end=start+offset,start+offset+len(source_text)
                raw=source_text
                if page['text'][start:end] != raw:
                    raise ValueError('Source text differs from OCR')
            x,y,w,h=bounds
            if not (x<=l<r<=w and y<=t<b<=h):
                raise ValueError('Source segment outside the inspected crop')
            cite=dict(source_id=SOURCE,page=n,raw_text=raw,char_start=start,char_end=end,source_url=page['url'],
                      iiif_canvas_id=page['canvas'],volume='',image_region=[l,t,r-l,b-t],evidence_kind='ndl_ocr')
            if printed is not None and printed!=raw:
                cite.update(raw_text=printed,char_start=0,char_end=len(printed),evidence_kind='image_transcription_unreviewed',
                           ocr_ranges=[dict(char_start=start,char_end=end,raw_text=raw)])
            return cite

        anchor=candidate['heading']
        l,t,w,h=anchor['bbox']
        heading=segment([n,anchor['span_start'],anchor['span_end'],[l,t,l+w,t+h]])
        if heading['raw_text'] != anchor['quote']:
            raise ValueError('Heading differs from OCR')
        fields = []
        for group in groups:
            if any(type(i) is not int or not 0 <= i < len(candidate['body_spans']) for i,*_ in group):
                raise ValueError('Unrecognized OCR fragment number')
            body = [segment(candidate['body_spans'][i], *source) for i,*source in group]
            fields.append(dict(text=''.join(s['raw_text'] for s in body),source_segments=body))
        row=dict(source_id=SOURCE,key=candidate['key'],page=n,raw_ocr_sha256=page['sha256'],
                 fields=dict(headword=[dict(text=candidate['headword'],source_segments=[heading])],definition=fields))
        proposals.append((candidate,row))
    identity = digest(canonical(dict(manifest=digest(raw_manifest), rows=proposals, holds=holds)))
    return proposals, identity


def write_index(output, queue):
    """Keep the index small. Full-resolution crops stay beside each manifest."""
    groups = defaultdict(list)
    for item in queue:
        groups[item['folder']].append(item)
    parts = [f"""<!doctype html><html lang="ja"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>辞林の再校訂</title><style>
body{{max-width:64rem;margin:auto;padding:2rem 5%;background:#f9f7f0;color:#222;font:16px/1.7 system-ui}}
a{{color:#075c62}} nav a{{display:inline-block;margin:0 1.2rem .5rem 0}}
details{{border-top:1px solid #c9c8bc;padding:.65rem 0}} summary{{cursor:pointer}}
img{{max-width:100%;height:auto}} small{{color:#555}} h2{{margin-top:2em}}
</style><h1>辞林の再校訂</h1><p>作成時の対象は{len(queue)}項、{len(groups)}組です。
各組で番号は1から始まります。項目を開くと原寸画像へのリンクとOCRの引用候補を確認できます。
登録前に最新の公開状態と原画像を照合してください。</p><nav>"""]
    for i, group in enumerate(groups, 1):
        parts.append(f'<a href="#b{i}">第{i}組（{len(groups[group])}項）</a>')
    parts.append('</nav>')
    for i, (group, items) in enumerate(groups.items(), 1):
        fragments = json.loads((output/group/'wide-fragments.json').read_bytes())
        parts.append(f'<h2 id="b{i}">第{i}組</h2><a href="{group}/manifest.json">出典と座標</a>　')
        for n in range((len(items)+5)//6):
            parts.append(f'<a href="{group}/wide-sheet-{n}.jpg">一覧{n+1}</a>　')
        for item, (slot, head, spans) in zip(items, fragments, strict=True):
            crop = f'{group}/wide-{slot}.png'
            parts.append(f'<details><summary>{slot}　{escape(head)}　<small>{item["page"]}コマ'
                         f' · {escape(item["key"])}</small></summary>'
                         f'<a href="{crop}"><img loading="lazy" src="{crop}" alt="原画像の切り出し"></a>')
            parts.append('<br>'.join(f'{k}　{escape(text)}' for k,text in spans))
            parts.append('</details>')
    save_immutable(output/'index.html', ('\n'.join(parts)+'</html>').encode())


def attach_publisher(folder, template):
    """Retain the local transaction wrapper and give each batch its own decisions."""
    wrapper = (template/'publish_fields.py').read_bytes()
    connection = (template/'local_db.py').resolve(strict=True)
    if b'from scripts.jirin_recheck import proposals_for' not in wrapper:
        raise ValueError('The selected publisher lacks shared crop and OCR verification')
    save_immutable(folder/'publish_fields.py', wrapper)
    link = folder/'local_db.py'
    if not link.exists():
        link.symlink_to(os.path.relpath(connection, folder.resolve()))
    if link.resolve() != connection:
        raise ValueError('Different local database adapter already present')


def prepare(rows, base, output, requested=None, batch_size=None, *, limit=None, publisher=None):
    roots = [base/'scans'/SOURCE]
    roots.extend(sorted((Path.home()/'temp/dot/kojimaru').glob('jirin-prefetch-*/scans/863016'), reverse=True))
    pending = pending_rows(rows, requested)
    jobs, held = select(pending, roots)
    if limit is not None:
        # Preserve whole pages where possible, retaining overflow explicitly.
        chosen = []
        remaining = limit
        for path, page, tokens, cards in jobs:
            take = min(remaining, len(cards))
            if take:
                chosen.append((path, page, tokens, cards[:take]))
                remaining -= take
            for card in cards[take:]:
                held['next-batch'].append({k: card[k] for k in ('id','key','headword','reading','page')})
        jobs = chosen
    if (output/'manifest.json').exists() or (output/'queue.json').exists():
        raise FileExistsError(f'Choose a new review folder: {output}')
    output.mkdir(parents=True, exist_ok=True)
    batches = []
    for job in jobs:
        if not batches or (batch_size and sum(len(x[3]) for x in batches[-1])+len(job[3]) > batch_size):
            batches.append([])
        batches[-1].append(job)
    queue = []
    for index, group in enumerate(batches, 1):
        folder = output/f'batch-{index:02d}' if batch_size else output
        folder.mkdir(exist_ok=True)
        manifest = render(group, folder)
        if publisher:
            attach_publisher(folder, publisher)
        queue.extend(dict(id=c['id'], key=c['key'], page=c['page'], headword=c['headword'],
                          slot=c['slot'], folder=str(folder.relative_to(output))) for c in manifest)
    if len(queue)+sum(map(len,held.values())) != len(pending):
        raise ValueError('Incomplete review queue')
    write_json(output/'triage.json', held)
    write_index(output, queue)
    write_json(output/'queue.json', queue)
    return dict(queued=len(queue), pages=len(jobs), batches=len(batches),
                held={k:len(v) for k,v in held.items()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('live', type=Path, help='Current empty-definition rows in JSONL format')
    parser.add_argument('output', type=Path)
    parser.add_argument('--publisher', type=Path, help='Existing local review folder with the shared publisher')
    parser.add_argument('--base', type=Path, help='Parent of the shared scans directory')
    parser.add_argument('--triage', type=Path, help='Requeue the former seen group')
    parser.add_argument('--batch-size', type=int, default=24)
    args = parser.parse_args()
    if args.batch_size < 1:
        parser.error('Expected a positive batch size')
    requested = None
    if args.triage:
        requested = {r['id'] for r in json.loads(args.triage.read_bytes())['seen']}
    with args.live.open() as stream:
        print(prepare(list(map(json.loads, stream)), args.base or args.output.parent, args.output,
                      requested, args.batch_size, publisher=args.publisher))


if __name__ == '__main__':
    main()
