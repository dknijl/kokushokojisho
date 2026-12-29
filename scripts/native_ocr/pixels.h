#pragma once
#include "bridge.h"
#include <turbojpeg.h>
#include <algorithm>
#include <cmath>
#include <memory>
#include <vector>

struct Box {
    int x, y, w, h;
};

struct Sample {
    int a, b, fraction;
};

// Match the two ARM INTER_LINEAR paths used to train the decoder.
inline std::vector<Sample> axis(int source, int target, bool horizontal, bool wide) {
    std::vector<Sample> ret(target);
    const float scale = float(source) / target;
    for (int i = 0; i < target; ++i) {
        float pos = std::fma(float(i), scale, 0.5f * scale - 0.5f);
        int a = horizontal && !wide ? int(pos) : int(std::floor(pos));
        int fraction = wide ? 128 - int((a + 1 - pos) * 128)
                            : 2048 - int((a + 1 - pos) * 2048 + 0.5f);
        ret[i] = {std::clamp(a, 0, source-1), std::clamp(a+1, 0, source-1), fraction};
    }
    return ret;
}

class Scan {
    int width, height;
    std::vector<uint8_t> gray;
public:
    explicit Scan(const std::string& jpeg) {
        std::unique_ptr<void, decltype(&tj3Destroy)> handle(tj3Init(TJINIT_DECOMPRESS), tj3Destroy);
        auto h = handle.get();
        auto bytes = reinterpret_cast<const uint8_t*>(jpeg.data());
        if (!h || tj3DecompressHeader(h, bytes, jpeg.size())) throw std::runtime_error("Bad JPEG");
        width = tj3Get(h, TJPARAM_JPEGWIDTH);
        height = tj3Get(h, TJPARAM_JPEGHEIGHT);
        if (width <= 0 || height <= 0 || int64_t(width) * height > 100000000)
            throw std::runtime_error("Invalid scan dimensions");
        gray.resize(width * height);
        if (tj3Decompress8(h, bytes, jpeg.size(), gray.data(), width, TJPF_GRAY))
            throw std::runtime_error(tj3GetErrorStr(h));
    }

    void resize(Box box, int target, uint8_t* dst) const {
        auto [x,y,w,h] = box;
        if (x < 0 || y < 0 || w <= 0 || h <= 0 || x > width - w || y > height - h)
            throw std::runtime_error("Out-of-bounds crop");
        bool rotate = h > 0.8 * w;
        int cols = rotate ? h : w, rows = rotate ? w : h;
        bool wide = cols > 2 * target || rows > 48 || (cols <= target && rows <= 24) || cols < 16;
        auto xs = axis(cols, target, true, wide);
        auto ys = axis(rows, 24, false, wide);
        const uint8_t* base = gray.data() + y * width + x + (rotate ? w - 1 : 0);
        int dx = rotate ? width : 1;
        int dy = rotate ? -1 : width;
        for (auto row : ys) {
            auto top = base + row.a * dy;
            auto bottom = base + row.b * dy;
            for (auto col : xs) {
                int a = col.a * dx, b = col.b * dx;
                *dst++ = checked(wide ? lispect_call_resize_wide : lispect_call_resize_pixel,
                                 top[a], top[b], bottom[a],
                                 bottom[b], col.fraction, row.fraction);
            }
        }
    }
};
