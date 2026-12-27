// RGB PNG row filters in the order used by Pillow at compression level 2.
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <vector>
#include <dlfcn.h>
#include <zlib.h>

using Byte = unsigned char;

static void filter_rows(Byte *out, const Byte *src, int stride, int height) {
    std::vector<Byte> zero(stride, 0), delta(3 * stride);
    const Byte *up = zero.data();
    for (int y = 0; y < height; ++y) {
        unsigned none = 0, above = 0, left = 0, paeth = 0;
        auto sub = delta.data();
        auto vertical = sub + stride;
        auto predicted = vertical + stride;
        for (int i = 0; i < stride; ++i) {
            int a = i < 3 ? 0 : src[i-3];
            int b = up[i], c = i < 3 ? 0 : up[i-3];
            int da = abs(b-c), db = abs(a-c), dc = abs(a+b-2*c);
            int predictor = da <= db && da <= dc ? a : db <= dc ? b : c;
            sub[i] = src[i] - a;
            vertical[i] = src[i] - b;
            predicted[i] = src[i] - predictor;
            none += abs(int8_t(src[i]));
            above += abs(int8_t(vertical[i]));
            left += abs(int8_t(sub[i]));
            paeth += abs(int8_t(predicted[i]));
        }
        const Byte *best = src;
        *out = 0;
        if (above < none) { best = vertical; none = above; *out = 2; }
        if (left < none) { best = sub; none = left; *out = 1; }
        if (paeth < none) { best = predicted; *out = 4; }
        memcpy(out + 1, best, stride);
        up = src;
        src += stride;
        out += stride + 1;
    }
}

// Resolve the same zlib-ng implementation that produced the reference images.
extern "C" int editorial_deflate(void *lib, const Byte *src, size_t length, int stride,
                                  Byte *dst, unsigned capacity) noexcept {
    if (!lib || stride <= 0 || stride > 1000000 || length % stride || length > (128u << 20)) return 0;
    auto init = reinterpret_cast<decltype(&deflateInit2_)>(dlsym(lib, "deflateInit2_"));
    auto encode = reinterpret_cast<decltype(&deflate)>(dlsym(lib, "deflate"));
    auto finish = reinterpret_cast<decltype(&deflateEnd)>(dlsym(lib, "deflateEnd"));
    if (!init || !encode || !finish) return 0;
    try {
        int height = length / stride;
        std::vector<Byte> rows(length + height);
        filter_rows(rows.data(), src, stride, height);
        z_stream z = {};
        if (init(&z, 2, Z_DEFLATED, 15, 9, Z_FILTERED, ZLIB_VERSION, sizeof(z)) != Z_OK) return 0;
        z.next_in = rows.data();
        z.avail_in = rows.size();
        z.next_out = dst;
        z.avail_out = capacity;
        int status = encode(&z, Z_FINISH);
        finish(&z);
        return status == Z_STREAM_END ? int(z.total_out) : 0;
    } catch (...) { return 0; }
}
