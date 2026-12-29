; PARSeq routes. 10 is the speculative prefix of the 30-character model.
; A zero successor commits the reading. Every other edge increases size.
(defun first-size ((width i64) (height i64) (short i64)) i64
  (requires (and (> width 0) (<= width 65535)))
  (if (and (= short 1) (< height (* 5 width))) 10 31))

(defun retry-size ((n i64) (tokens i64) (greedy-ended i64)) i64
  (requires (and (and (>= tokens 0) (<= tokens n))
                 (or (or (= n 10) (= n 31)) (or (= n 51) (= n 101)))))
  (ensures (or (= result 0) (> result n)))
  (if (= n 10)
      (if (and (= greedy-ended 1) (< tokens 10)) 0 31)
      (if (and (= n 31) (>= tokens 25)) 51
          (if (and (= n 51) (>= tokens 45)) 101 0))))

; Genkai v3 only edits eligible tokens. Action zero copies, one deletes.
(defun adapt-token ((token i64) (eligible i64) (action i64) (mapped i64)) i64
  (ensures (or (= result token) (= result mapped)))
  (if (or (= eligible 0) (= action 0)) token mapped))

; The v2 retry threshold uses the displayed character count. These token
; numbers are checked against the pinned vocabulary when the reader loads.
(defun skip-space ((before i64) (token i64) (after i64)) i64
  (if (and (= token 1) (or (or (= before 208) (= before 209))
                           (or (= after 208) (= after 209)))) 1 0))
