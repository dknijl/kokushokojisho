(defthm complete-prefix ((len i64) (ended i64))
  (requires (and (<= 0 len) (<= len 10)))
  (= (= (retry-size 10 len ended) 0) (and (= ended 1) (< len 10))))

; Match INTER_LINEAR's uint8 separable rounding at each intermediate shift.
; The host supplies four unsigned bytes and two 11-bit fractional coordinates.
(defun resize-pixel ((a i64) (b i64) (c i64) (d i64) (x i64) (y i64)) i64
  (let* ((u (- 2048 x)) (v (- 2048 y))
         (top (shr (+ (* u a) (* x b)) 4))
         (bottom (shr (+ (* u c) (* x d)) 4)))
    ; The pinned ARM reader extrapolates the first column when upscaling.
    ; Narrow to signed 16 bits before the final saturated rounding.
    (let* ((t16 (shr (shl top 48) 48)) (b16 (shr (shl bottom 48) 48))
           (val (shr (+ (+ (shr (* v t16) 16) (shr (* y b16) 16)) 2) 2)))
      (if (< val 0) 0 (if (> val 255) 255 val)))))

; Wide scaling ratios round vertically and then horizontally at 7 bits.
(defun resize-wide ((a i64) (b i64) (c i64) (d i64) (x i64) (y i64)) i64
  (let* ((v (- 128 y))
         (left (shr (+ (+ (* v a) (* y c)) 64) 7))
         (right (shr (+ (+ (* v b) (* y d)) 64) 7)))
    (shr (+ (+ (* (- 128 x) left) (* x right)) 64) 7)))
