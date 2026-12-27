"""Optional partial JPEG decoding with the libturbojpeg 3 API."""
import ctypes as ct
from functools import cache

from PIL import Image


# Values from turbojpeg.h (libturbojpeg 3).
TJINIT_DECOMPRESS = 1
TJPF_RGBX = 2
TJPARAM_JPEGWIDTH, TJPARAM_JPEGHEIGHT, TJPARAM_PRECISION = 5, 6, 7
TJPARAM_LOSSLESS = 15


class Region(ct.Structure):
    _fields_ = [(name, ct.c_int) for name in ('x', 'y', 'w', 'h')]


@cache
def _library():
    for name in ('/opt/homebrew/opt/jpeg-turbo/lib/libturbojpeg.dylib', 'libturbojpeg.so.0'):
        try:
            lib = ct.CDLL(name)
            lib.tj3Init.argtypes = [ct.c_int]
            lib.tj3Init.restype = ct.c_void_p
            lib.tj3Destroy.argtypes = [ct.c_void_p]
            lib.tj3Destroy.restype = None
            header = [ct.c_void_p, ct.c_char_p, ct.c_size_t]
            lib.tj3DecompressHeader.argtypes = header
            lib.tj3Get.argtypes = [ct.c_void_p, ct.c_int]
            lib.tj3SetCroppingRegion.argtypes = [ct.c_void_p, Region]
            lib.tj3Decompress8.argtypes = header + [ct.c_void_p, ct.c_int, ct.c_int]
            return lib
        except (OSError, AttributeError):
            continue
    return None


def decode_region(raw, size, boxes):
    """Return an RGBX view plus its page origin, or None for Pillow fallback."""
    lib = _library()
    if not lib:
        return None
    width, height = size
    # Leave neighbours for chroma interpolation and align to a whole MCU.
    left = max(0, (min(b[0] for b in boxes) - 2) // 32 * 32)
    top = max(0, (min(b[1] for b in boxes) - 2) // 32 * 32)
    right = min(width, max(b[2] for b in boxes) + 32)
    bottom = min(height, max(b[3] for b in boxes) + 32)
    w, h = right - left, bottom - top
    if w*h >= width*height*0.8:
        return None
    handle = lib.tj3Init(TJINIT_DECOMPRESS)
    if not handle:
        return None
    try:
        if lib.tj3DecompressHeader(handle, raw, len(raw)):
            return None
        # Check the decoder's own dimensions before passing a destination buffer.
        if (lib.tj3Get(handle, TJPARAM_JPEGWIDTH) != width
                or lib.tj3Get(handle, TJPARAM_JPEGHEIGHT) != height
                or lib.tj3Get(handle, TJPARAM_PRECISION) != 8
                or lib.tj3Get(handle, TJPARAM_LOSSLESS) != 0):
            return None
        if lib.tj3SetCroppingRegion(handle, Region(left, top, w, h)):
            return None
        pixels = bytearray(w*h*4)
        buf = (ct.c_ubyte * len(pixels)).from_buffer(pixels)
        if lib.tj3Decompress8(handle, raw, len(raw), buf, w*4, TJPF_RGBX):
            return None
        return Image.frombuffer('RGBX', (w, h), pixels, 'raw', 'RGBX', 0, 1), left, top
    finally:
        lib.tj3Destroy(handle)
