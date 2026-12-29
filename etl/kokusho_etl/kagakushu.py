"""1617 下學集, NDL 2538644. OCR offsets are never offsets in a retyped text."""
import json
import re
import subprocess
from collections import Counter
from pathlib import Path

from .langextract.corpus import source_pages
from .providers import artifact, batch_for
from .storage import canonical, digest, save_immutable

PID = "2538644"
PROFILE = dict(source_id=PID, dictionary="kagakushu", volume="上下", examples=[])
FOLDER = Path("data/processed/kagakushu-2538644")
VERSION = "kagakushu-1617-v1"
BODY = range(8, 85)
DIMENSIONS = (7113, 5933)


def corpus():
    pages = source_pages(PROFILE)
    key, batch = batch_for(pages[0]["source"])
    manifest = json.loads(artifact(batch, "manifest.json"))
    meta = {m["label"]: m["value"] for m in manifest["metadata"]}
    if (digest(canonical(batch)) != key or batch["source"]["rights"] != "PDM"
            or batch["source"]["edition_label"] != "元和3"
            or meta["Publication Date"] != "元和3 [1617]" or meta["Title"] != "下學集 2巻"
            or meta["Persistent ID"] != "info:ndljp/pid/2538644"
            or [p["page"] for p in pages] != list(range(1, 88))):
        raise ValueError("Unexpected Kagakushu edition or coverage")
    for p, c in zip(pages, manifest["sequences"][0]["canvases"], strict=True):
        if (key != p["batch_id"] or c["@id"] != p["iiif_canvas_id"]
                or c["@id"] != f'https://dl.ndl.go.jp/api/iiif/{PID}/canvas/{p["page"]}'
                or (c["width"], c["height"]) != DIMENSIONS
                or (p["raw_text"].strip() and not p["line_regions"])):
            raise ValueError(f'Unverified OCR or canvas {p["id"]}')
    return pages, batch


def zone(n, x):
    # 8r and 35l are contents. 36r is a blank verso. The final spread
    # changes format halfway through 80. 84 also contains a dated colophon.
    if n not in BODY:
        return "front" if n < 8 else "back"
    if (n == 8 and x >= 2850) or (n == 35 and x < 4500) or (n == 36 and x >= 2850):
        return "outside_body"
    if n == 84 and x < 4500:
        return "colophon_or_blank"
    if n > 80 or (n == 80 and x < 3500):
        return "contrast"
    if n == 80 and x < 4050:
        return "end_title"
    return "上" if n <= 35 else "下"


def red_points(path):
    """Connected vermilion marks, in original canvas coordinates. No inferred glyph boxes."""
    import numpy as np

    raw = subprocess.check_output(["djpeg", "-scale", "1/4", "-rgb", str(path)])
    magic, dimensions, depth, pixels = raw.split(b"\n", 3)
    w, h = map(int, dimensions.split())
    if (magic, depth, w, h) != (b"P6", b"255", 1779, 1484):
        raise ValueError("Unexpected IIIF image size or color encoding")
    rgb = np.frombuffer(pixels, dtype=np.uint8).reshape(h, w, 3)
    red = rgb[:, :, 0].astype(np.int16)
    mask = (red >= 120) & (red-rgb[:, :, 1] >= 55) & (red-rgb[:, :, 2] >= 62)
    try:
        import cv2
    except ImportError:
        components = python_red_components(mask)
    else:
        # The existing extraction used eight-neighbour connectivity and
        # centres the bounding box, independent of the pixel centroid.
        _, _, stats, _ = cv2.connectedComponentsWithStats(mask.view(np.uint8), connectivity=8)
        components = stats[1:].tolist()
    marks = []
    for x, y, width, height, area in components:
        if (area >= 56 and 8 <= width <= 21 and 7 <= height <= 20
                and .65 <= width/height <= 1.7 and area >= .48*width*height):
            marks.append([(2*x+width)*2, (2*y+height)*2, area])
    return sorted(marks, key=lambda m: (-m[0], m[1]))


def python_red_components(mask):
    ys, xs = mask.nonzero()
    remaining = set(zip(xs.tolist(), ys.tolist()))
    while remaining:
        todo = [remaining.pop()]
        component = []
        while todo:
            x, y = todo.pop()
            component.append((x, y))
            for i in range(x-1, x+2):
                for j in range(y-1, y+2):
                    if (i, j) in remaining:
                        remaining.remove((i, j))
                        todo.append((i, j))
        if len(component) < 56:
            continue
        a, b = zip(*component)
        x, y = min(a), min(b)
        yield x, y, max(a)-x+1, max(b)-y+1, len(component)


def scan(p):
    n = p["page"]
    path = FOLDER / f"{n}.jpg"
    receipt = json.loads(path.with_suffix(".iiif.json").read_bytes())
    sha = digest(path.read_bytes())
    if receipt != dict(sha256=sha, canvas=p["iiif_canvas_id"], batch_id=p["batch_id"],
                       ocr_sha256=p["input_sha256"],
                       url=f"https://dl.ndl.go.jp/api/iiif/{PID}/R{n:07d}/full/full/0/default.jpg"):
        raise ValueError(f"Image receipt mismatch on {n}")
    return sha, red_points(path)


def citation(page, line):
    a, b, x, y, right, bottom = page["line_regions"][line]
    return dict(page_id=page["id"], page=page["page"], start=a, end=b,
                quote=page["raw_text"][a:b], bbox=[x, y, right-x, bottom-y],
                canvas_id=page["iiif_canvas_id"], source_url=page["source_url"], line=line)


def match_head(c, points):
    """One whole OCR box, one leading mark, no interior mark or pair of joined heads."""
    x, y, w, h = c["bbox"]
    token = c["quote"]
    if not (175 <= w <= 315 and 1 <= len(token) <= 4 and 164 <= h/len(token) <= 272
            and re.fullmatch(r"[㐀-䶿一-鿿々]+", token) and not token.endswith(("也", "門第"))):
        return None
    aligned = [i for i, (u, v, _) in enumerate(points) if abs(x+w/2-u) <= 90 and -95 <= v-y <= h-70]
    if len(aligned) == 1 and points[aligned[0]][1]-y <= 45:
        return aligned[0]
    return None


def candidates(p, marks):
    n = p["page"]
    points = [m for m in marks if 745 <= m[0] <= 6330 and 620 <= m[1] <= 4670
              and zone(n, m[0]) in ("上", "下", "contrast")]
    lines = [citation(p, i) for i in range(len(p["line_regions"]))]
    matches = {}
    for c in lines:
        x, y, w, h = c["bbox"]
        if zone(n, x+w/2) not in ("上", "下") or not 650 <= y < y+h <= 4810:
            continue
        index = match_head(c, points)
        if index is not None:
            matches.setdefault(index, []).append(c["line"])
    heads = {ids[0]: i for i, ids in matches.items() if len(ids) == 1}
    return lines, points, heads


def provisional_box(c):
    x, y, w, h = c["bbox"]
    t = c["quote"]
    return (740 <= x+w/2 <= 6350 and 650 <= y < y+h <= 4810
            and 170 <= w <= 310 and bool(re.fullmatch("[㐀-䶿一-鿿々]{1,4}", t))
            and 175 <= h/len(t) <= 271)


def validate_pair(head, right, left, offset=0):
    """A short double column, right first. Only 14/端午 has a pinned continuation."""
    x, y, w, h = head["bbox"]
    rx, ry, rw, rh = right["bbox"]
    lx, ly, lw, lh = left["bbox"]
    axis = x+w/2-offset
    top = y+h if not offset else 780
    if not (lx+lw/2 < axis < rx+rw/2 and 85 <= rx-lx <= 270
            and abs((rx+rw/2+lx+lw/2)/2-axis) <= 85
            and abs(ry-ly) <= 80 and abs(ry-top) <= 140
            and max(rw, lw) <= 205 and min(rh, lh) >= 90):
        raise ValueError(f"Unaligned gloss at {head['page_id']}/{head['line']}")


def bind(p, lines, i, fields, image, dot):
    """Keep the local order of each field, not provider order or synthetic character offsets."""
    n = p["page"]
    key = f"{n}:{i}"
    head = lines[i]
    cites = []
    values = {}

    def add(name, chunks):
        if not chunks or any("□" in c["quote"] for c in chunks):
            raise ValueError(f"Missing field text {key}")
        cites.extend(chunks)
        values[name] = [dict(text="".join(c["quote"] for c in chunks),
                             source_segments=[dict(page_id=c["page_id"], char_start=c["start"],
                                                   char_end=c["end"]) for c in chunks])]

    add("headword", [head])
    reading = None
    if key in fields["reading"]:
        kana = lines[fields["reading"][key]]
        x, y, w, h = head["bbox"]
        u, v, a, z = kana["bbox"]
        reading = kana["quote"]
        if not (re.fullmatch("[ァ-ヺヽヾー]{2,9}", reading) and 60 <= a <= 130
                and .3*w <= u+a/2-(x+w/2) <= w and -40 <= v-y <= 110 and -15 <= y+h-v-z <= 150):
            raise ValueError("Ambiguous kana " + key)
        add("reading", [kana])
    senses = []
    if key in fields["definition"]:
        gloss = [lines[j] for j in fields["definition"][key]]
        note = [lines[j] for j in fields["annotations"].get(key, [])]
        pair = gloss + note
        if key == "14:70":
            if [c["line"] for c in pair] != [74, 75, 71, 72]:
                raise ValueError("Unexpected column transition")
            validate_pair(head, *pair[2:], offset=410)
            pair = pair[:2]
        if len(pair) != 2:
            raise ValueError("Incomplete double column")
        validate_pair(head, *pair)
        add("definition", gloss)
        senses.append(dict(definition_original=values["definition"][0]["text"], citations=gloss))
        if note:
            add("annotations", note)
    if key in fields["examples"]:
        j, quote = fields["examples"][key]
        c = lines[j]
        if c["quote"].count(quote) != 1 or head["quote"] not in quote:
            raise ValueError("Missing or ambiguous example")
        validate_pair(head, lines[j-1], c)
        start = c["start"] + c["quote"].index(quote)
        add("examples", [dict(c, start=start, end=start+len(quote), quote=quote)])
    entry = dict(id=f"kagakushu:{p['id']}:{head['start']}", source_id=PID, page=n,
                 volume="上" if n <= 35 else "下", headword=head["quote"], reading=reading,
                 part_of_speech=None, original_text="\n".join(c["quote"] for c in cites),
                 fields=values, senses=senses, citations=cites,
                 status="machine_extracted", ocr_status="uncorrected", parser_version=VERSION,
                 heading_method="image_dot_and_ai_check" if image else "provisional_ocr_box")
    if image:
        entry.update(image_sha256=image, red_mark=dot)
    if key in fields["field_holds"]:
        indices, reason = fields["field_holds"][key]
        entry["field_hold"] = dict(reason=reason, citations=[lines[j] for j in indices])
    return entry


def contrast_notes(head, lines):
    """Preserve a paired-character comparison as a held unit, not a compound."""
    x, y, w, h = head["bbox"]
    out = []
    for prefix in "上下":
        possible = []
        for c in lines:
            u, v, a, b = c["bbox"]
            if (c["quote"].startswith(prefix) and 0 <= v-y-h <= 180 and b >= 300
                    and 0 < (u+a/2-x-w/2)*(1 if prefix == "上" else -1) < 185):
                possible.append(c)
        if len(possible) != 1:
            return []
        out += possible
    return out


def parse_page(p, review, approved, fields, notes):
    n = p["page"]
    image, marks = scan(p) if review else (None, [])
    lines, points, matches = candidates(p, marks)
    reasons = {}
    if review:
        if approved or review["sha256"] != image:
            raise ValueError("Conflicting image review")
        approved = review["accept"]
        reasons = review["hold"]
        if (set(approved) & set(reasons) or set(approved) | set(reasons) != set(map(str, matches))
                or not all(reasons.values())):
            raise ValueError("Missing or duplicate image decisions")
    entries, holds, ledger = [], [], []
    assigned = {}
    for k, quote in approved.items():
        i = int(k)
        c = lines[i]
        x, _, w, _ = c["bbox"]
        if (c["quote"] != quote or zone(n, x+w/2) not in ("上", "下")
                or (not review and not provisional_box(c)) or f"{n}:{i}" in notes):
            raise ValueError(f"Unverified head {n}:{i}")
        e = bind(p, lines, i, fields, image, points[matches[i]] if review else None)
        for cite in e["citations"]:
            if (cite["line"] in assigned or p["raw_text"][cite["start"]:cite["end"]] != cite["quote"]):
                raise ValueError("Reused or misquoted OCR line")
            assigned[cite["line"]] = e["id"]
        entries.append(e)
    for c in lines:
        x, y, w, h = c["bbox"]
        area = zone(n, x+w/2)
        i = c["line"]
        reason = None
        pair = []
        if i in assigned:
            role = "used"
        elif area in ("上", "下", "contrast"):
            role = "unassigned"
            if area == "contrast":
                if 160 <= w <= 355 and 330 <= h <= 615 and not c["quote"].startswith(("上", "下")):
                    pair = contrast_notes(c, lines)
                    reason = "contrast_pair_requires_glyph_review"
            elif str(i) in reasons:
                reason = reasons[str(i)]
            elif f"{n}:{i}" in notes:
                reason = notes[f"{n}:{i}"]
            elif provisional_box(c):
                reason = "no_verified_mark_or_ambiguous_heading" if review else "uncertain_character_or_boundary"
            elif w >= 185 and h >= 330:
                reason = "merged_or_mixed_ocr_box"
            if reason:
                role = "held"
                holds.append(dict(reason=reason, citation=c, paired_notes=pair))
        else:
            role = "outside"
        ledger.append(dict(region=area, role=role, entry=assigned.get(i), citation=c))
    counts = Counter(r["role"] for r in ledger)
    if counts["held"] != len(holds) or sum(counts.values()) != len(p["line_regions"]):
        raise ValueError("Unaccounted OCR region")
    summary = dict(page=n, ocr_sha256=p["input_sha256"], image_sha256=image,
                   regions=len(lines), roles=dict(counts), entries=len(entries),
                   definitions=sum(len(e["senses"]) for e in entries),
                   red_points=len(points), marked_candidates=len(matches),
                   unresolved=len(holds), paired_notes=sum(bool(h["paired_notes"]) for h in holds))
    return entries, holds, dict(summary=summary, ledger=ledger, marks=points)


def extract():
    pages, batch = corpus()
    config = {name: json.loads(Path(f"config/extraction/kagakushu-{name}.json").read_bytes())
              for name in ("upper", "lower", "end", "ocr", "fields")}
    reviews = {int(k): v for name in ("upper", "lower", "end") for k, v in config[name].items()}
    ocr = config["ocr"]
    selected = {int(k): v for k, v in ocr["provisional_heads"].items()}
    if (set(reviews) != {8, 14, 35, 36, 50, 75, 80, 84}
            or set(selected) != set(range(8, 81))-set(reviews)
            or ocr["ocr_sha256"] != batch["files"]["fulltext.json"]["sha256"]):
        raise ValueError("Incomplete or stale edition decisions")
    entries, holds, audit = [], [], []
    for p in pages:
        n = p["page"]
        e, h, a = parse_page(p, reviews.get(n), selected.get(n, {}), config["fields"], ocr["hold_notes"])
        entries.extend(e)
        holds.extend(h)
        audit.append(a)
    keys = {f"{e['page']}:{e['citations'][0]['line']}" for e in entries}
    if len(keys) != len(entries) or any(set(mapping)-keys for mapping in config["fields"].values()):
        raise ValueError("Duplicate or unbound fields")
    result = dict(source_id=PID, source=batch["source"], batch_id=pages[0]["batch_id"],
                  artifact_sha256=ocr["ocr_sha256"], manifest_sha256=batch["files"]["manifest.json"]["sha256"],
                  parser_version=VERSION, parser_sha256=digest(Path(__file__).read_bytes()),
                  config_sha256=digest(canonical(config)), pages=audit, entries=entries, unresolved=holds)
    raw = canonical(result)
    identity = digest(raw)
    save_immutable(FOLDER / (identity+".json"), raw)
    return dict({k: v for k, v in result.items() if k not in ("source", "entries", "unresolved", "pages")},
                artifact_id=identity, page_count=len(audit), entries=len(entries), held_boxes=len(holds),
                unprocessed_pages=[], readings=sum(bool(e["reading"]) for e in entries),
                definitions=sum(len(e["senses"]) for e in entries),
                examples=sum("examples" in e["fields"] for e in entries),
                field_holds=sum("field_hold" in e for e in entries),
                by_method=dict(Counter(e["heading_method"] for e in entries)),
                by_volume=dict(Counter(e["volume"] for e in entries)),
                pages=[a["summary"] for a in audit])


if __name__ == "__main__":
    print(json.dumps(extract(), ensure_ascii=False, indent=2))
