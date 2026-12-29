"""Render reading-order context around existing Genkai review packets."""

import argparse
from collections import defaultdict
import json
from pathlib import Path
from time import perf_counter

from PIL import Image, ImageDraw

from kokusho_etl.genkai_scans import next_spread
from kokusho_etl.langextract.corpus import load_profile, source_pages
from kokusho_etl.langextract.printed_layout import CONFIG, reviewed_boxes
from kokusho_etl.storage import digest, load_json
from scripts.genkai_locations import estimate
from scripts.genkai_review_sheets import crop_bounds


def plan_context(cards, pages, layout, following):
    bands = {}
    locations = {}
    for number, page in pages.items():
        key = str(number)
        leaves = layout["spreads"].get(key) or estimate(page["line_regions"])
        bands[number], _ = reviewed_boxes(page, leaves, layout.get("box_order", {}).get(key))
        locations[number] = {
            box: (tier, ordinal)
            for tier, band in enumerate(bands[number])
            for ordinal, box in enumerate(band)
        }

    targets = defaultdict(list)
    holds = []
    for card in cards:
        number = card["g"]["page"]
        page = pages[number]
        if card["canvas"] != page["iiif_canvas_id"]:
            raise ValueError(f"Different Genkai canvas for slot {card['slot']}")
        anchors = defaultdict(list)
        for row in card["boxes"]:
            if not row["receipt"]:
                continue
            box = row["box"]
            start, end, *rect = page["line_regions"][box]
            if [start, end, rect, page["raw_text"][start:end]] != [
                row["a"], row["b"], row["rect"], row["raw_text"]
            ]:
                raise ValueError(f"Different Genkai OCR span for slot {card['slot']}, box {box}")
            if box in locations[number]:
                tier, ordinal = locations[number][box]
                anchors[tier].append(ordinal)

        if not anchors:
            holds.append({"slot": card["slot"], "page": number, "reason": "no_anchor_in_printed_tier"})
            continue
        last = max(anchors)
        rest = following
        for tier, band in enumerate(bands[number]):
            positions = anchors.get(tier, [])
            if tier < last:
                selected = band[min(positions):max(positions) + 1] if positions else []
            elif tier == last:
                stop = max(positions) + 1
                selected = band[min(positions):stop + rest]
                rest -= len(selected) - (stop - min(positions))
            else:
                selected = band[:rest]
                rest -= len(selected)
            if selected:
                targets[number].append((card, tier, selected))

        if rest:
            successor = next_spread(number)
            if successor not in pages:
                holds.append({"slot": card["slot"], "page": successor, "reason": "next_original_missing"})
                continue
            for tier, band in enumerate(bands[successor]):
                selected = band[:rest]
                rest -= len(selected)
                if selected:
                    targets[successor].append((card, tier, selected))
                if not rest:
                    break
    return targets, holds


def render(packet, output, *, following=18, slots=()):
    started = perf_counter()
    if following < 1:
        raise ValueError("Expected at least one following OCR box")
    source = Path("data/processed/genkai-992954")
    packet_bytes = packet.read_bytes()
    cards = [card for card in json.loads(packet_bytes) if not slots or card["slot"] in slots]
    if not cards or len({card["slot"] for card in cards}) != len(cards):
        raise ValueError("Expected distinct Genkai packet slots")
    if slots and set(slots) != {card["slot"] for card in cards}:
        raise ValueError("Missing requested Genkai packet slot")
    numbers = {card["g"]["page"] for card in cards}
    successors = {next_spread(n) for n in numbers}
    numbers.update(n for n in successors if (source / f"{n}.jpg").is_file())
    pages = {p["page"]: p for p in source_pages(load_profile("genkai"), sorted(numbers))}
    layout = load_json(CONFIG)["992954"]
    targets, holds = plan_context(cards, pages, layout, following)
    output.mkdir()
    records = []
    for number, windows in sorted(targets.items()):
        page = pages[number]
        path = source / f"{number}.jpg"
        image_sha = digest(path.read_bytes())
        receipt = load_json(path.with_suffix(".iiif.json"))
        if image_sha != layout["images"].get(str(number), image_sha) or (
            image_sha, page["iiif_canvas_id"], page["input_sha256"]
        ) != (
            receipt["sha256"], receipt["canvas"], receipt["ocr_sha256"]
        ):
            raise ValueError(f"Different Genkai image receipt for page {number}")
        with Image.open(path) as scan:
            for card, tier, boxes in windows:
                if number == card["g"]["page"] and card["image_sha256"] != image_sha:
                    raise ValueError(f"Different packet image for slot {card['slot']}")
                spans = [page["line_regions"][box] for box in boxes]
                bounds = crop_bounds([span[2:] for span in spans], scan.size)
                with scan.crop(bounds).convert("RGB") as crop:
                    checksum = digest(crop.tobytes())
                    preview = Image.new("RGB", (crop.width, crop.height + 22), "white")
                    preview.paste(crop, (0, 22))
                    ImageDraw.Draw(preview).text((6, 4), f"{card['slot']} / {number} / {tier + 1}", fill="black")
                    name = f"slot-{card['slot']}-{number}-{tier + 1}.jpg"
                    preview.save(output / name, quality=95)
                records.append(dict(
                    slot=card["slot"], key=card["g"]["index_id"], page=number, tier=tier, file=name,
                    bounds=bounds, rgb_sha256=checksum, image_sha256=image_sha,
                    ocr_sha256=page["input_sha256"], canvas=receipt["canvas"],
                    boxes=[dict(box=box, start=a, end=b, rect=rect, raw_text=page["raw_text"][a:b])
                           for box, (a, b, *rect) in zip(boxes, spans, strict=True)],
                ))
    result = dict(cards=records, holds=holds, packet_sha256=digest(packet_bytes),
                  following_boxes=following, seconds=perf_counter() - started)
    (output / "context.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packet", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--following", type=int, default=18)
    parser.add_argument("--slots", type=int, nargs="+", default=())
    result = render(**vars(parser.parse_args()))
    print(f"{len(result['cards'])} windows, {len(result['holds'])} holds, {result['seconds']:.3f}s")
