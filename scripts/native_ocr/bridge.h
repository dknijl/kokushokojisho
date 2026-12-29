#pragma once
#include <cstdint>
#include <stdexcept>

// Lispect's checked scalar C ABI. A failed precondition must stop the run.
extern "C" {
int lispect_call_encoder_end(int64_t, int64_t, int64_t, int64_t*);
int lispect_call_skip_space(int64_t, int64_t, int64_t, int64_t*);
int lispect_call_first_size(int64_t, int64_t, int64_t, int64_t*);
int lispect_call_retry_size(int64_t, int64_t, int64_t, int64_t*);
int lispect_call_resize_wide(int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t*);
int lispect_call_resize_pixel(int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t*);
int lispect_call_adapt_token(int64_t, int64_t, int64_t, int64_t, int64_t*);
int lispect_call_review_line(int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t*);
}

template <typename F, typename... Args>
inline int checked(F fn, Args... args) {
    int64_t out;
    if (fn(args..., &out)) throw std::runtime_error("Lispect contract failure");
    return static_cast<int>(out);
}
