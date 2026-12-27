// Optional macOS acceleration for editorial packet selection and verification.
#include <simdjson.h>
#include <dispatch/dispatch.h>
#include <algorithm>
#include <cstdint>
#include <cstring>
#include <string_view>
#include <vector>

#include <CommonCrypto/CommonDigest.h>
#include <atomic>
#include <cerrno>
#include <fcntl.h>
#include <unistd.h>

struct Line { size_t start, length; };

static bool matches(simdjson::dom::parser &parser, const char *line, size_t length,
                    const uint64_t *keys, size_t count) {
    simdjson::dom::element row = parser.parse(line, length);
    // Match json.loads semantics if an export contains repeated field names.
    std::string_view source;
    uint64_t page = UINT64_MAX;
    simdjson::dom::object fields = row.get_object();
    for (auto field : fields) {
        if (field.key == "source_id") source = field.value.get_string();
        if (field.key == "page") page = field.value.get_uint64();
    }
    // Only use the fast path for the decimal identifiers in the OCR export.
    if (source.empty() || source.size() > 9 || source.front() == '0' || page > UINT32_MAX)
        throw std::invalid_argument("unsupported key");
    uint64_t id = 0;
    for (char c : source) {
        if (c < '0' || c > '9') throw std::invalid_argument("unsupported source");
        id = id * 10 + (c - '0');
    }
    return std::binary_search(keys, keys + count, (id << 32) | page);
}

// A negative result asks the caller to use the original JSONL reader.
extern "C" int64_t editorial_select(const char *data, size_t size, const uint64_t *keys,
                                    size_t count, Line *out, size_t capacity, size_t workers) noexcept {
    try {
        // Split only at line boundaries. Each range owns its parser and result list.
        const size_t jobs = std::clamp<size_t>(workers, 1, 1 + size / (1 << 20));
        std::vector<size_t> offsets(jobs + 1);
        offsets.back() = size;
        for (size_t i = 1; i < jobs; ++i) {
            size_t pos = size * i / jobs;
            auto end = static_cast<const char *>(memchr(data + pos, '\n', size - pos));
            offsets[i] = end ? end - data + 1 : size;
        }
        struct Batch { std::vector<Line> lines; bool failed = false; };
        std::vector<Batch> batches(jobs);
        auto results = batches.data();
        auto starts = offsets.data();
        dispatch_apply(jobs, DISPATCH_APPLY_AUTO, ^(size_t i) {
            auto &batch = results[i];
            try {
                simdjson::dom::parser parser;
                size_t stop = starts[i+1];
                for (size_t pos = starts[i]; pos < stop;) {
                    auto end = static_cast<const char *>(memchr(data + pos, '\n', stop - pos));
                    size_t length = (end ? end - data : stop) - pos;
                    if (matches(parser, data + pos, length, keys, count))
                        batch.lines.push_back({pos, length});
                    pos += length + 1;
                }
            } catch (...) { batch.failed = true; }
        });
        size_t n = 0;
        for (auto &batch : batches) {
            if (batch.failed || batch.lines.size() > capacity - n) return -1;
            std::copy(batch.lines.begin(), batch.lines.end(), out + n);
            n += batch.lines.size();
        }
        return n;
    } catch (...) { return -1; }
}

static bool hash_file(const char *path, unsigned char *out) {
    int fd = open(path, O_RDONLY | O_CLOEXEC);
    if (fd == -1) return false;
    CC_SHA256_CTX ctx;
    CC_SHA256_Init(&ctx);
    unsigned char buf[64 * 1024];
    ssize_t n;
    for (;;) {
        n = read(fd, buf, sizeof(buf));
        if (n < 0 && errno == EINTR) continue;
        if (n <= 0) break;
        CC_SHA256_Update(&ctx, buf, static_cast<CC_LONG>(n));
    }
    close(fd);
    if (n < 0) return false;
    return CC_SHA256_Final(out, &ctx) == 1;
}

// Return the full digests in input order. The caller compares all 32 bytes.
extern "C" int editorial_hash_files(const char *const *paths, size_t count,
                                     size_t workers, unsigned char *out) {
    if (!workers) return 0;
    std::atomic_size_t next{0};
    std::atomic_bool ok{true};
    auto cursor = &next;
    auto status = &ok;
    dispatch_apply(std::min(count, workers), DISPATCH_APPLY_AUTO, ^(size_t) {
        for (;;) {
            size_t i = cursor->fetch_add(1);
            if (i >= count) break;
            if (!hash_file(paths[i], out + i * CC_SHA256_DIGEST_LENGTH)) status->store(false);
        }
    });
    return ok.load();
}
