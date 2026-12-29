"""Verified crop scheduling for fresh Metal recognition. No predictions are retained."""

import ctypes
from functools import lru_cache
from pathlib import Path


def encoder_schedule(enabled):
    """Use Lispect when built locally. Benchmarks can force either path."""
    source = Path(__file__).resolve().with_name('ocr_inference.lisp')
    library = source.parents[1] / '.runtime/ocr-inference.so'
    if enabled is False or (enabled is None and not library.exists()):
        return None
    if not library.is_file() or library.stat().st_mtime_ns < source.stat().st_mtime_ns:
        raise RuntimeError('Rebuild the Metal encoder schedule with make ocr-inference')
    next_end = ctypes.CDLL(str(library)).lispect_call_encoder_end
    word = ctypes.c_int64
    next_end.argtypes = [word, word, word, ctypes.POINTER(word)]
    next_end.restype = ctypes.c_int

    @lru_cache(maxsize=192)
    def plan(count, width):
        # Only slice boundaries are reusable. No images or activations enter this cache.
        cuts = []
        start = 0
        end = word()
        while start < count:
            status = next_end(start, count, width, ctypes.byref(end))
            if status or not start < end.value <= count:
                raise ValueError('Invalid Lispect encoder schedule')
            cuts.append(slice(start, end.value))
            start = end.value
        return tuple(cuts)

    return plan
