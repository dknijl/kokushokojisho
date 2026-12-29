"""Locate independently proposed Genkai text in existing OCR review packets."""

import argparse
from collections import Counter
from difflib import SequenceMatcher
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path


@lru_cache(maxsize=16384)
def significant(text):
    """Normalize spacing without normalizing historical character variants."""
    return ''.join(text.split())


def scoped_lines(card):
    """Keep physical breaks and duplicate OCR ranges visible in the review."""
    text = []
    positions = []
    previous = None
    for box in card['boxes']:
        raw = box['raw_text']
        if box['b'] - box['a'] != len(raw):
            raise ValueError(f"Cannot map original OCR positions for {card['g']['key']}")
        if previous is not None and box['a'] != previous:
            text.append('\n')
            positions.append(None)
        for i, character in enumerate(raw):
            if not character.isspace():
                text.append(character)
                positions.append((box, i))
        previous = box['b']
    return ''.join(text), positions


def find_sense(proposed, text, positions):
    """Return only a unique verbatim OCR span that touches a cited line."""
    sought = significant(proposed)
    if not sought:
        return dict(status='absent', text=proposed)
    beginning = text.find(sought)
    if beginning < 0:
        return dict(status='absent', text=proposed)
    if text.find(sought, beginning + 1) >= 0:
        return dict(status='ambiguous', text=proposed)
    matched = positions[beginning:beginning + len(sought)]
    if not matched or not all(matched) or not any(box['receipt'] for box, _ in matched):
        return dict(status='outside_cited_lines', text=proposed)
    parts = []
    for box, offset in matched:
        if not parts or parts[-1]['box'] != box['box']:
            parts.append(dict(box=box['box'], start=offset, end=offset + 1))
        else:
            parts[-1]['end'] = offset + 1
    lines = {box['box']: box for box, _ in matched}
    for part in parts:
        line = lines[part['box']]
        part['ocr'] = line['raw_text'][part['start']:part['end']]
        part['image_region'] = line['rect']
    assert significant(''.join(part['ocr'] for part in parts)) == sought
    return dict(status='unique_ocr_match', text=proposed, parts=parts)


def suggest_location(proposed, text, positions):
    """Show surviving OCR fragments for review, without supplying a transcription."""
    sought = significant(proposed)
    if len(sought) < 8:
        return []
    comparison = SequenceMatcher(None, sought, text, autojunk=False)
    blocks = [block for block in comparison.get_matching_blocks() if block.size >= 3]
    if not blocks or sum(block.size for block in blocks) * 2 < len(sought):
        return []
    boxes = {}
    for block in blocks:
        for point in positions[block.b:block.b + block.size]:
            if point is not None:
                box, _ = point
                boxes[box['box']] = box
    if not any(box['receipt'] for box in boxes.values()):
        return []
    return [dict(box=box['box'], image_region=box['rect']) for box in boxes.values()]


def hints(card, proposal):
    if (card['slot'], card['g']['key'], card['g']['page']) != (
            proposal['slot'], proposal['key'], proposal['page']):
        raise ValueError(f"Proposed transcript belongs to another review card: {proposal['key']}")
    text, positions = scoped_lines(card)
    senses = [sense if isinstance(sense, str) else sense['text'] for sense in proposal['senses']]
    located = [find_sense(sense, text, positions) for sense in senses]
    for result in located:
        if result['status'] == 'absent':
            result['location_hints'] = suggest_location(result['text'], text, positions)
    return dict(key=proposal['key'], page=proposal['page'], slot=proposal['slot'],
                image_sha256=card['image_sha256'], canvas=card['canvas'],
                indexed=card['g']['headword'], printed_heading=proposal['printed_heading'],
                senses=located,
                review_state='unreviewed')


def build(queue, packets):
    total = set()
    receipts = {}
    for page in map(json.loads, queue.read_bytes().splitlines()):
        raw = (packets / str(page['page']) / 'packets.json').read_bytes()
        cards = {row['slot']: row for row in json.loads(raw)}
        receipt = sha256(raw).hexdigest()
        for proposal in page['rows']:
            if proposal['key'] in total:
                raise ValueError(f"Duplicate candidate: {proposal['key']}")
            total.add(proposal['key'])
            witness = proposal['receipt']
            path = Path(witness['path'])
            if path not in receipts:
                receipts[path] = sha256(path.read_bytes()).hexdigest()
            if receipts[path] != witness['sha256']:
                raise ValueError(f'Cloud transcription receipt changed: {path}')
            yield dict(hints(cards[proposal['slot']], proposal), packet_sha256=receipt,
                       proposal_receipt=witness, cloud_reply_sha256=proposal.get('reply_sha256'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('queue', type=Path)
    parser.add_argument('packets', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    rows = list(build(args.queue, args.packets))
    with args.output.open('x') as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False) + '\n')
    states = Counter(sense['status'] for row in rows for sense in row['senses'])
    locations = sum(bool(sense.get('location_hints')) for row in rows for sense in row['senses'])
    print(json.dumps(dict(candidates=len(rows), senses=states, approximate_locations=locations), ensure_ascii=False))


if __name__ == '__main__':
    main()
