; Each line owns one nibble in a batch of 16. A sum packs the results
; without carries. Lengths and edits count letters, numbers and missing glyphs.
(defun review-line ((slot i64) (present i64) (gaps i64) (source i64)
                    (reading i64) (edits i64) (changed i64)) i64
  (requires (and (and (<= 0 slot) (< slot 16))
                 (and (<= 0 edits) (<= edits 4294967295))))
  (let* ((marks (if (> changed 0) 1 0))
         (major (and (>= (* 4 edits) source) (>= (* 4 edits) reading)))
         (text (if (> edits 0) (if major 3 2) marks))
         (glyph (if (> gaps 0) 4 text))
         (blank (if (and (> source 0) (= reading 0)) 5 glyph))
         (level (if (= present 0) 6 blank)))
    (shl level (* 4 slot))))

(defthm isolated-slot ((slot i64) (p i64) (g i64) (s i64) (r i64) (e i64) (d i64))
  (requires (and (<= 0 slot) (< slot 16) (<= 0 e) (<= e 4294967295)))
  (let ((bits (review-line slot p g s r e d)))
    (and (= (logand bits (shl 15 (* 4 slot))) bits)
         (or (not (= bits 0))
             (and (not (= p 0)) (<= g 0) (= e 0) (<= d 0))))))
