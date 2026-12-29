; The encoder processes each crop independently. Schedule contiguous slices
; of a decoder batch, keeping at most 2304 patches live per encoder call.
; Each image has six rows of width/8 patches. Absorb a small tail when it fits.
(defun encoder-end ((start i64) (count i64) (width i64)) i64
  (requires (and (and (<= 0 start) (< start count))
                 (and (<= count 192)
                      (or (= width 256) (or (= width 384) (= width 768))))))
  (ensures (and (and (< start result) (<= result count))
                (<= (* (- result start) width) 3072)))
  (let* ((limit (if (= width 768) 4 8))
         (remaining (- count start)))
    (if (<= (* remaining width) 3072) count (+ start limit))))
