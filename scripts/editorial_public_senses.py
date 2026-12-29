"""Match published sense evidence to OCR ranges and provide lexical references."""

from bisect import bisect_left, bisect_right
from collections import defaultdict
from itertools import accumulate
import unicodedata

from scripts.editorial_packets import rows


KATAKANA_TO_HIRAGANA = {code: code - 96 for code in range(ord('ァ'), ord('ヶ') + 1)}


def words(headword, reading):
    headword = unicodedata.normalize('NFKC', headword or '')
    reading = unicodedata.normalize('NFKC', reading or '')
    return headword, reading.translate(KATAKANA_TO_HIRAGANA)


def index_public_senses(path, pages):
    ranges = defaultdict(list)
    lexical = defaultdict(dict)
    skipped = 0
    for row in rows(path):
        key = row['source_id'], row['page']
        raw_page = pages.get(key)
        a, b = row['start'], row['end']
        if (not raw_page or not 0 <= a < b <= len(raw_page['text'])
                or raw_page['text'][a:b] != row['raw']):
            skipped += 1
            continue
        ranges[key].append(row)
        pair = words(row['headword'], row['reading'])
        if all(pair):
            lexical[pair].setdefault((row['entry_id'],row['sense_id']),row)
    intervals = {}
    for key, records in ranges.items():
        records.sort(key=lambda row: (row['start'],row['end']))
        intervals[key] = ([row['start'] for row in records],
                          list(accumulate((row['end'] for row in records), max)), records)
    return intervals, lexical, skipped


def covered_sense(intervals, source, claims):
    """Require a single published sense to cover all OCR intervals exactly by source."""
    matched = None
    for page, start, end, _ in claims:
        interval = intervals.get((source,page))
        if interval is None:
            return None
        starts, furthest_ends, records = interval
        stop = bisect_right(starts, start)
        # Any earlier prefix whose furthest end falls short cannot cover this range.
        first = bisect_left(furthest_ends, end, 0, stop)
        covering = {(r['entry_id'],r['sense_id']):[r] for r in records[first:stop]
                    if r['end'] >= end}
        if matched is None:
            matched = covering
        else:
            matched = {key:value + covering[key] for key,value in matched.items() if key in covering}
        if not matched:
            return None
    if matched and len(matched)==1:
        citations, = matched.values()
        return dict(citations[0], covered_source_ranges=[{key:r[key] for key in ('page','start','end','raw','printed')}
                                                        for r in citations])


def comparable_senses(lexical, row):
    """Same headword and reading from another edition are reference material only."""
    if not row['headword'] or not row['reading']:
        return []
    pair = words(row['headword'],row['reading'])
    matches = lexical.get(pair)
    if not matches:
        return []
    return [ref for ref in matches.values() if ref['source_id']!=row['source_id']]
