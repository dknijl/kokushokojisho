"""Optional native operations. Unsupported inputs use the Python implementation."""
import ctypes as ct
from functools import cache
import json
from pathlib import Path


class Line(ct.Structure):
    _fields_ = [('start', ct.c_size_t), ('length', ct.c_size_t)]


@cache
def library():
    path = Path(__file__).resolve().parents[1] / '.runtime/editorial-native.dylib'
    try:
        lib = ct.CDLL(str(path))
        lib.editorial_select.argtypes = [ct.c_char_p, ct.c_size_t, ct.POINTER(ct.c_uint64),
                                         ct.c_size_t, ct.POINTER(Line), ct.c_size_t, ct.c_size_t]
        lib.editorial_select.restype = ct.c_int64
        return lib
    except (OSError, AttributeError):
        return None


def selected_rows(path, keys, workers):
    lib = library()
    if not lib or not keys or path.stat().st_size > 128 << 20:
        return None
    packed = []
    for source, page in keys:
        if (not isinstance(source, str) or not source.isascii() or not source.isdecimal()
                or len(source) > 9 or source.startswith('0') or type(page) is not int
                or not 0 <= page < 2**32):
            return None
        packed.append(int(source) << 32 | page)
    raw = path.read_bytes()
    query = (ct.c_uint64 * len(packed))(*sorted(packed))
    results = (Line * len(query))()
    n = lib.editorial_select(raw, len(raw), query, len(query), results, len(results), workers)
    if n < 0:
        return None
    return (json.loads(raw[row.start:row.start+row.length]) for row in results[:n])


@cache
def _encoder():
    from PIL import Image, features
    if not library() or 'zlib_ng' not in features.get_supported_features():
        return None
    libs = list((Path(Image.__file__).parent / '.dylibs').glob('libz.*zlib-ng.dylib'))
    if len(libs) != 1:
        return None
    try:
        fn = library().editorial_deflate
        fn.argtypes = [ct.c_void_p, ct.c_char_p, ct.c_size_t, ct.c_int, ct.c_void_p, ct.c_uint]
        return fn, ct.CDLL(str(libs[0]))
    except (OSError, AttributeError):
        return None


def encode_sheet(sheet):
    import struct
    import zlib
    encoder = _encoder()
    if not encoder or sheet.mode != 'RGB' or sheet.width * sheet.height > 40000000:
        return None
    fn, lib = encoder
    raw = sheet.tobytes()
    dst = bytearray(len(raw) + sheet.height + len(raw)//100 + 1024)
    buf = (ct.c_ubyte * len(dst)).from_buffer(dst)
    size = fn(lib._handle, raw, len(raw), 3*sheet.width, buf, len(dst))
    if not size:
        return None
    data = bytearray(b'\x89PNG\r\n\x1a\n')

    def chunk(tag, payload):
        data.extend(struct.pack('>I', len(payload)))
        data.extend(tag)
        data.extend(payload)
        data.extend(struct.pack('>I', zlib.crc32(payload, zlib.crc32(tag))))

    chunk(b'IHDR', struct.pack('>IIBBBBB', *sheet.size, 8, 2, 0, 0, 0))
    for pos in range(0, size, 65536):
        chunk(b'IDAT', memoryview(dst)[pos:min(pos+65536, size)])
    chunk(b'IEND', b'')
    return data


def verify_hashes(files, workers):
    """Return None when the platform library is unavailable or a read fails."""
    import os
    lib = library()
    if not lib or not hasattr(lib, 'editorial_hash_files'):
        return None
    fn = lib.editorial_hash_files
    fn.argtypes = [ct.POINTER(ct.c_char_p), ct.c_size_t, ct.c_size_t, ct.c_void_p]
    names = [os.fsencode(path) for path, _ in files]
    if any(b'\x00' in name for name in names):
        raise ValueError('Invalid file name')
    paths = (ct.c_char_p * len(names))(*names)
    out = ct.create_string_buffer(32 * len(names))
    if not fn(paths, len(names), workers, out):
        return None
    return all(out[32*i:32*(i+1)].hex() == sha for i, (_, sha) in enumerate(files))
