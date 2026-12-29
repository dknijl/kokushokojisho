#pragma once
#include "model.h"
#include "pixels.h"
#include <map>

struct Line {
    int length = 0;
    vector<int> tokens;
    vector<mx::float16_t> hidden;
    vector<int> adapted;
};

struct Reader {
    std::map<int, PARSeq> models;
    Weights domain;
    vector<std::array<int, 5>> classes;
    vector<int> actions;
    float keep_offset = 0;

    vector<Line> recognize(const Scan& image, const vector<Box>& boxes,
                           bool short_prefix, bool adapt) const {
        vector<Line> lines(boxes.size());
        std::map<int, vector<size_t>> jobs;
        for (size_t i = 0; i < boxes.size(); ++i) {
            auto box = boxes[i];
            jobs[checked(lispect_call_first_size, box.w, box.h, short_prefix)].push_back(i);
        }
        // Lispect only routes retries to larger keys. std::map keeps their
        // insertion order within the original model batches.
        for (auto& [size, indices] : jobs) {
            if (!adapt) std::sort(indices.begin(), indices.end());
            int length = std::max(30, size - 1);
            const auto& model = models.at(length);
            int limit = length == 30 ? 192 : length == 50 ? 96 : 32;
            for (size_t first = 0; first < indices.size(); first += limit) {
                int n = std::min(size_t(limit), indices.size() - first);
                int plane = 24 * model.width;
                vector<uint8_t> pixels(n * plane);
                for (int i = 0; i < n; ++i)
                    image.resize(boxes[indices[first+i]], model.width, pixels.data() + i * plane);
                auto result = model.run(pixels, n, size);
                for (int i = 0; i < n; ++i) {
                    size_t id = indices[first+i];
                    auto tokens = result.ids.data<uint32_t>() + i * size;
                    auto prefix = result.prefix.data<uint32_t>() + i * (size - 1);
                    int count = std::find(tokens, tokens + size, 0u) - tokens;
                    bool ended = std::find(prefix, prefix + size-1, 0u) != prefix + size-1;
                    int retry_count = count;
                    if (!adapt && size > 10) {
                        for (int j = 0; j < count; ++j)
                            retry_count -= checked(lispect_call_skip_space, j ? tokens[j-1] : 0,
                                                   tokens[j], j+1 < count ? tokens[j+1] : 0);
                    }
                    if (int next = checked(lispect_call_retry_size, size, retry_count, ended)) {
                        jobs[next].push_back(id);
                        continue;
                    }
                    auto& line = lines[id];
                    line.length = length;
                    line.tokens.assign(tokens, tokens + count);
                    if (adapt) {
                        auto vec = result.hidden.data<mx::float16_t>() + i * size * 192;
                        line.hidden.assign(vec, vec + count * 192);
                    }
                }
            }
        }
        if (adapt) correct(boxes, lines);
        return lines;
    }

    // Recreate the v3 decoder's 602 features. Keep both neighbors within
    // the same line and preserve the float16 geometry rounding before scaling.
    void correct(const vector<Box>& boxes, vector<Line>& lines) const {
        vector<float> features;
        for (size_t i = 0; i < lines.size(); ++i) {
            const Line& line = lines[i];
            int n = line.tokens.size();
            if (!n) continue;
            double w = boxes[i].w, h = boxes[i].h;
            int size = line.length;
            std::array<double,5> sums{};
            for (int token : line.tokens)
                for (int k = 0; k < 5; ++k) sums[k] += classes.at(token)[k];
            auto scalar = [&](double v) {
                features.push_back(float(mx::float16_t(std::clamp(v, -4.0, 4.0))) * 4);
            };
            for (int j = 0; j < n; ++j) {
                for (int t : {0,-1,1}) {
                    int index = std::clamp(j + t, 0, n-1) * 192;
                    float scale = t == 0 ? 0.25f : 0.125f;
                    for (int k = 0; k < 192; ++k)
                        features.push_back(float(line.hidden[index+k]) * scale);
                }
                scalar(j/12.0); scalar((n-j)/12.0); scalar(double(j)/(n+1));
                scalar(j == 0); scalar(j+1 == n); scalar(n/12.0);
                scalar((w-40)/10); scalar((h-250)/300); scalar((h/n-35)/15);
                scalar(n*32/h); scalar(size == 30); scalar(size == 50);
                scalar(size == 100); scalar(w < 34); scalar(h < 100); scalar(h/w/6);
                for (auto v : classes.at(line.tokens[j])) scalar(v);
                for (auto sum : sums) scalar(sum/n);
            }
        }
        if (features.empty()) return;
        auto linear = [&](array x, const string& key) {
            return mx::addmm(domain.at(key+".bias"), x, mx::transpose(domain.at(key+".weight")));
        };
        array input(features.begin(), {int(features.size()/602),602}, mx::float32);
        auto logits = linear(gelu(linear(input, "hidden")), "out");
        vector<float> adjustment(256);
        adjustment[0] = keep_offset;
        auto ids = mx::argmax(logits + array(adjustment.begin(), {256}, mx::float32), 1);
        mx::eval(ids);
        auto next = ids.data<uint32_t>();
        for (auto& line : lines) {
            for (int token : line.tokens) {
                auto action = *next++;
                int kept = checked(lispect_call_adapt_token, token, classes.at(token)[0],
                                   action, actions.at(action));
                if (kept) line.adapted.push_back(kept);
            }
        }
    }
};
