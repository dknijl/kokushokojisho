"""Rank Genkai OCR disagreements on a verified spread with the Lispect batch ABI."""

from array import array
import ctypes as c
from functools import lru_cache
from pathlib import Path

if __package__:
    from .ndlocr_fusion import letters
else:
    from ndlocr_fusion import letters

try:
    from rapidfuzz.distance.Levenshtein import distance
except ModuleNotFoundError:
    # Tier review also runs in the base ETL environment without RapidFuzz.
    if __package__:
        from .genkai_locations import edit_row
    else:
        from genkai_locations import edit_row

    def distance(a, b):
        return edit_row(a, b)[-1]

LIBRARY = Path(__file__).resolve().parents[1] / '.runtime/ocr-check.so'
LABELS = ('agree', 'marks', 'text', 'major', 'gap', 'blank', 'missing')
FIELDS = 7
BATCH = 16


@lru_cache(maxsize=1)
def kernel():
    source = Path(__file__).with_suffix('.lisp')
    if not LIBRARY.is_file() or LIBRARY.stat().st_mtime_ns < source.stat().st_mtime_ns:
        raise RuntimeError('Build the OCR checker with make ocr-check')
    fn = c.CDLL(str(LIBRARY)).lispect_sum_review_line
    fn.argtypes = [c.c_size_t, c.c_void_p, c.c_size_t, c.POINTER(c.c_uint64)]
    fn.restype = c.c_int
    return fn


def features(original, reading):
    a, b = letters(original), letters(reading or '')
    gap = any(g in original or g in (reading or '') for g in ('〓', '�'))
    return (int(reading is not None), int(gap), len(a), len(b),
            distance(a, b) if a != b else 0, int(original != reading))


def levels(records):
    """Decode sixteen independent four-bit results per native call."""
    if records.typecode != 'I' or records.itemsize != 4 or len(records) % FIELDS:
        raise ValueError('Expected seven uint32 fields per OCR line')
    check = kernel()
    data = (c.c_uint32 * len(records)).from_buffer(records)
    stride = FIELDS * records.itemsize
    result = c.c_uint64()
    count = len(records) // FIELDS
    for start in range(0, count, BATCH):
        size = min(BATCH, count - start)
        status = check(size, c.byref(data, start * stride), size * stride, c.byref(result))
        if status:
            raise ValueError(f'Lispect OCR check failed with status {status}')
        bits = result.value
        for _ in range(size):
            yield bits & 15
            bits >>= 4


class LineChecks:
    """Keep original offsets and independent OCR, even if fusion hides a change."""

    def __init__(self, page, readings, combined=None):
        self.page = page['page']
        self.rows = []
        self.records = array('I')
        for i, (row, region) in enumerate(zip(page['printed_layout']['mapping'],
                                              page['line_regions'], strict=True)):
            start = row['start']
            original = page['raw_text'][start:row['end']]
            reading = readings.get(start)
            values = features(original, reading)
            self.records.extend((i % BATCH, *values))
            boxes = ','.join(map(str, row['ocr_boxes']))
            rect = ','.join(map(str, region[2:]))
            text = (f"tier={row['tier']} [{start}] boxes={boxes} xyxy={rect} "
                    f"NDL={original!r} OCR={reading!r}")
            if combined is not None and start in combined:
                text += f' combined={combined[start]!r}'
            self.rows.append((row['tier'], text))

    def report(self, tier=None):
        groups = [[] for _ in LABELS]
        for level, (band, text) in zip(levels(self.records), self.rows, strict=True):
            if tier is None or band == tier:
                groups[level].append(text)
        counts = ' '.join(f'{LABELS[i]}={len(groups[i])}' for i in reversed(range(len(groups))))
        lines = [f'Genkai {self.page} {counts}']
        for i in range(len(groups) - 1, 0, -1):
            lines.extend(f'{LABELS[i]} {text}' for text in groups[i])
        return '\n'.join(lines)
