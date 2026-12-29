(defun assets ((name str)) str (cat ".runtime/ocr-native/" name))
(defun weights ((pin node)) node (mx-load (assets (field pin "name")) (field pin "sha")))
(defun reader ((spec node) (adapt bool)) node
  (let* ((models (json-get spec "models")) (out (node "")) (keys (triple (number 30) (number 50) (number 100))))
    (times i 3
      (let* ((pin (json-get models (tag (at keys i)))) (model (node (field pin "width"))))
        (push! model (weights pin)) (push! out model)))
    (when adapt (push! out (weights (json-get spec "domain"))))
    out))

; Line nodes hold the source index, input rectangle, tokens, feature row and
; corrected reading. The work lists refer to the same nodes in reading order.
(defun lines-for ((rows node)) node
  (let ((lines (node "")))
    (times i (json-size rows)
      (let* ((box (json-get (json-at rows i) "input_xywh")) (line (number i)))
        (times j 4 (push! line (number (nth-int box j))))
        (push! lines line)))
    lines))
(defun crops ((image node) (group node) (start i64) (n i64) (width i64)) node
  (let* ((pixels (mx-buffer "u8" (* n width 24))) (boxes (node "")))
    (times j n
      (let* ((line (at group (+ start j))) (box (node ""))
             (rotate (> (* (val line 3) 5) (* (val line 2) 4))))
        (times k 4 (push! box (at line k)))
        (push! box (number (flag rotate)))
        (push! boxes box)))
    (jpeg-blit-batch! image pixels boxes width 24)
    pixels))
(defun tokens-for ((ids node) (offset i64) (limit i64)) node
  (let ((tokens (number (maximum 30 (- limit 1)))))
    (while (and (< (size tokens) limit) (/= (mx-item ids (+ offset (size tokens))) 0))
      (push! tokens (number (mx-item ids (+ offset (size tokens))))))
    tokens))
(defun ended ((prefix node) (i i64) (limit i64)) bool
  (fold (j 0 (- limit 1)) (found false)
    (or found (= (mx-item prefix (+ (* i (- limit 1)) j)) 0))))
(defun retry-count ((tokens node)) i64
  (fold (j 0 (size tokens)) (n 0)
    (let* ((left (if (= j 0) 0 (val tokens (- j 1))))
           (right (if (= (+ j 1) (size tokens)) 0 (val tokens (+ j 1)))))
      (+ n (- 1 (skip-space left (val tokens j) right))))))
(defun run-group ((worker (fn (node) node)) (model node) (image node) (group node) (retry node) (limit i64) (adapt bool)) unit
  (let* ((width (integer (tag model))) (params (at model 0))
         (cap (if (= limit 101) 32 (if (= limit 51) 96 192))))
    (times batch (/ (+ (size group) (- cap 1)) cap)
      (let* ((start (* batch cap)) (n (minimum cap (- (size group) start)))
             (input (crops image group start n width))
             (out (decode params (encode-batch worker input n width) limit)))
        (times i n
          (let* ((line (at group (+ start i)))
                 (tokens (tokens-for (at out 0) (* i limit) limit))
                 (count (if (or adapt (= limit 10)) (size tokens) (retry-count tokens)))
                 (done (or (/= limit 10) (ended (at out 2) i limit)))
                 (next (retry-size limit count (flag done))))
            (if (> next 0)
              (push! retry line)
              (progn
                (push! line tokens)
                (when adapt
                  (push! line (at out 1))
                  (push! line (number (* i limit 192)))
                  (push! line (node "")))))))))))
(defun recognize ((small (fn (node) node)) (medium (fn (node) node)) (large (fn (node) node))
                  (reader node) (image node) (lines node) (short bool) (adapt bool)) unit
  (let* ((fast (node "")) (full (node "")) (long (node "")) (extra (node "")))
    (times i (size lines)
      (let* ((line (at lines i)) (first (first-size (val line 2) (val line 3) (flag short))))
        (if (= first 10) (push! fast line) (when adapt (push! full line)))))
    (run-group small (at reader 0) image fast full 10 adapt)
    ; The earlier reader processes all remaining lines in source order.
    (let ((normal (if adapt full
                    (fold (i 0 (size lines)) (pending (node ""))
                      (when (= (size (at lines i)) 4) (push! pending (at lines i))) pending))))
      (run-group small (at reader 0) image normal long 31 adapt))
    (run-group medium (at reader 1) image long extra 51 adapt)
    (run-group large (at reader 2) image extra (node "") 101 adapt)))
