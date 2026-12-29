#pragma once
#include "bridge.h"
#include <mlx/mlx.h>
#include <cmath>
#include <string>
#include <vector>

namespace mx = mlx::core;
using mx::array;
using std::string;
using std::vector;
using Weights = std::unordered_map<string, array>;

inline array gelu(const array& x) {
    // Match mlx.nn.gelu, including the half-precision scalar constants.
    static auto fn = mx::compile([](const vector<array>& inputs) {
        const auto& a = inputs.front();
        auto one = array(1, a.dtype());
        auto root = array(std::sqrt(2.f), a.dtype());
        return vector<array>{a * (one + mx::erf(a / root)) / array(2, a.dtype())};
    }, true);
    return fn({x}).front();
}

inline array attention(array q, array k, array v, int heads,
                       std::optional<array> mask = {}) {
    auto split_heads = [heads](array a) {
        auto x = mx::reshape(a, {a.shape(0), a.shape(1), heads, -1});
        return mx::transpose(x, {0, 2, 1, 3});
    };
    auto x = mx::fast::scaled_dot_product_attention(
        split_heads(q), split_heads(k), split_heads(v),
        1.0 / std::sqrt(q.shape(2) / heads), "", mask);
    return mx::reshape(mx::transpose(x, {0, 2, 1, 3}), q.shape());
}

struct Predictions {
    array ids, hidden, prefix;
};

class PARSeq {
    Weights w;

    array linear(array x, const string& key) const {
        return mx::addmm(w.at(key + ".bias"), x, w.at(key + ".matrix"));
    }

    array norm(array x, const string& key) const {
        return mx::fast::layer_norm(x, w.at(key + ".weight"), w.at(key + ".bias"),
                                    key.starts_with("encoder") ? 1e-6f : 1e-5f);
    }

    array encode(array images) const {
        auto kernel = mx::transpose(w.at("encoder.patch_embed.proj.weight"), {0, 2, 3, 1});
        auto patches = mx::conv2d(images, kernel, {4, 8});
        auto x = mx::reshape(patches, {images.shape(0), -1, 192})
                 + w.at("encoder.patch_embed.proj.bias") + w.at("encoder.pos_embed");
        for (int i = 0; i < 12; ++i) {
            auto p = "encoder.blocks." + std::to_string(i) + ".";
            auto qkv = mx::split(linear(norm(x, p + "norm1"), p + "attn.qkv"), 3, -1);
            x = x + linear(attention(qkv[0], qkv[1], qkv[2], 3), p + "attn.proj");
            auto y = linear(norm(x, p + "norm2"), p + "mlp.fc1");
            x = x + linear(gelu(y), p + "mlp.fc2");
        }
        return norm(x, "encoder.norm");
    }

    Predictions decode(array memory, int size) const {
        const string p = "decoder.layers.0.";
        int n = memory.shape(0);
        auto positions = [=](array x) {
            return mx::broadcast_to(mx::slice(x, {0,0,0}, {1,size,192}), {n,size,192});
        };
        auto pos = positions(w.at("positions"));
        auto queries = positions(w.at("queries"));
        auto cross = mx::split(linear(memory, p + "cross_attn.kv"), 2, -1);
        auto project = [&](array x, const string& name) {
            auto key = p + name + ".out_proj";
            return mx::addmm(w.at(key + ".bias"), x, mx::transpose(w.at(key + ".weight")));
        };
        auto token_kv = [&](array x) {
            return linear(norm(x, p + "norm_c"), p + "self_attn.kv");
        };
        auto step = [&](array kv, array q, array position, std::optional<array> mask = {}) {
            auto parts = mx::split(kv, 2, -1);
            auto y = attention(q, parts[0], parts[1], 6, mask);
            auto x = position + project(y, "self_attn");
            auto cq = linear(norm(x, p + "norm1"), p + "cross_attn.q");
            x = x + project(attention(cq, cross[0], cross[1], 6), "cross_attn");
            y = linear(norm(x, p + "norm2"), p + "linear1");
            return norm(x + linear(gelu(y), p + "linear2"), "decoder.norm");
        };
        auto label = [&](array hidden) { return mx::argmax(linear(hidden, "head"), -1); };
        auto embedding = w.at("embedding");
        auto bos = mx::take(embedding, embedding.shape(0) - 2, 0);
        auto kv = token_kv(mx::broadcast_to(bos, {n,1,192}));
        vector<array> tokens;
        for (int i = 0; i < size - 1; ++i) {
            auto at = [=](array a) { return mx::slice(a, {0,i,0}, {n,i+1,192}); };
            auto token = label(step(kv, at(queries), at(pos)));
            tokens.push_back(token);
            auto next = token_kv(mx::take(embedding, token, 0) + at(pos));
            kv = mx::concatenate({kv, next}, 1);
        }
        auto prefix = mx::concatenate(tokens, 1);
        auto visible = mx::cumsum(prefix == 0, 1) == 0;
        auto valid = mx::concatenate({mx::ones({n,1}, mx::bool_), visible}, 1);
        auto mask = mx::logical_not(mx::eye(size, size, 1, mx::bool_));
        auto hidden = step(kv, queries, pos,
                           mx::logical_and(mask, mx::reshape(valid, {n,1,1,size})));
        return {label(hidden), hidden, prefix};
    }

public:
    int width;
    PARSeq(const string& path, int width) : w(mx::load_safetensors(path).first), width(width) {
        vector<array> params;
        for (const auto& [key, value] : w) params.push_back(value);
        mx::eval(params);
    }

    Predictions run(const vector<uint8_t>& pixels, int n, int size) const {
        auto planes = array(pixels.begin(), {n,24,width,1}, mx::uint8);
        auto gray = mx::astype(planes, mx::float16) / array(127.5f, mx::float16)
                    - array(1, mx::float16);
        vector<array> memories;
        for (int start = 0; start < n;) {
            int end = checked(lispect_call_encoder_end, start, n, width);
            auto slice = mx::slice(gray, {start,0,0,0}, {end,24,width,1});
            auto encoded = encode(mx::broadcast_to(slice, {end-start,24,width,3}));
            mx::async_eval(encoded);
            memories.push_back(encoded);
            start = end;
        }
        auto result = decode(memories.size() == 1 ? memories[0] : mx::concatenate(memories, 0), size);
        mx::eval(result.ids, result.hidden, result.prefix);
        return result;
    }
};
