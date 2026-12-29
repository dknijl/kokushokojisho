; Common operations. Native tensors are managed values just like other nodes.
(defmacro times (i limit body)
  `(progn (fold (,i 0 ,limit) (#:acc 0) ,body 0) (progn)))
(defun pair ((a node) (b node)) node
  (let ((r (node ""))) (push! r a) (push! r b) r))
(defun triple ((a node) (b node) (c node)) node
  (let ((r (pair a b))) (push! r c) r))
(defun val ((xs node) (i i64)) i64 (integer (tag (at xs i))))
(defun number ((i i64)) node (node (decimal i)))
(defun flag ((b bool)) i64 (if b 1 0))
(defun minimum ((a i64) (b i64)) i64 (if (< a b) a b))
(defun maximum ((a i64) (b i64)) i64 (if (> a b) a b))
(defun append-text ((xs node) (s str)) unit (push! xs (node s)))
(defun field ((obj node) (key str)) str (json-text (json-get obj key)))
(defun nth-int ((obj node) (index i64)) i64 (json-int-at obj index))

(defun linear ((w node) (x node) (key str)) node
  (mx-addmm (mx-weight w (cat key ".bias")) x (mx-weight w (cat key ".matrix"))))
(defun project ((w node) (x node) (key str)) node
  (mx-addmm (mx-weight w (cat key ".bias")) x
    (mx-transpose (mx-weight w (cat key ".weight")) '(1 0))))
(defun norm ((w node) (x node) (key str)) node
  (mx-layer-norm x (mx-weight w (cat key ".weight")) (mx-weight w (cat key ".bias"))
    (if (= (slice key 0 7) "encoder") 1000000 100000)))
(defun heads ((x node) (n i64)) node
  (mx-transpose (mx-reshape x (list (mx-dim x 0) (mx-dim x 1) n -1)) '(0 2 1 3)))
(defun attend ((q node) (k node) (v node) (n i64) (mask node)) node
  (let* ((scale (/ (mx-dim q 2) n))
         (a (heads q n)) (b (heads k n)) (c (heads v n))
         (y (if (= (tag mask) "none") (mx-sdpa a b c scale)
                (mx-masked-sdpa a b c scale mask))))
    (mx-reshape (mx-transpose y '(0 2 1 3)) (list (mx-dim q 0) (mx-dim q 1) -1))))
(defun block ((w node) (x node) (i i64)) node
  (let* ((p (cat "encoder.blocks." (cat (decimal i) ".")))
         (qkv (linear w (norm w x (cat p "norm1")) (cat p "attn.qkv")))
         (y (attend (mx-slice qkv 2 0 192) (mx-slice qkv 2 192 384)
                    (mx-slice qkv 2 384 576) 3 (node "none")))
         (h (mx-add x (linear w y (cat p "attn.proj"))))
         (z (linear w (norm w h (cat p "norm2")) (cat p "mlp.fc1"))))
    (mx-add h (linear w (mx-gelu z) (cat p "mlp.fc2")))))
(defun encode ((w node) (gray node) (width i64)) node
  (let* ((n (mx-dim gray 0))
         (rgb (mx-broadcast gray (list n 24 width 3)))
         (kernel (mx-transpose (mx-weight w "encoder.patch_embed.proj.weight") '(0 2 3 1)))
         (patches (mx-reshape (mx-conv2d rgb kernel 4 8) (list n -1 192)))
         (bias (mx-weight w "encoder.patch_embed.proj.bias"))
         (x (mx-add (mx-add patches bias) (mx-weight w "encoder.pos_embed"))))
    (norm w (fold (i 0 12) (state x) (block w state i)) "encoder.norm")))
(defun encoder ((model node)) (fn (node) node)
  (let* ((w (at model 0)) (width (integer (tag model))))
    (lambda ((pixels node)) node (encode w pixels width))))
(defun encode-batch ((worker (fn (node) node)) (pixels node) (n i64) (width i64)) node
  (let* ((raw (mx-array pixels (list n 24 width 1)))
         (gray (mx-offset (mx-divide (mx-cast raw "f16") 255 2) -1 1))
         (pieces (node "")) (cursor (number 0)))
    (while (< (integer (tag cursor)) n)
      (let* ((start (integer (tag cursor))) (end (encoder-end start n width))
             (piece (mx-compiled worker (mx-slice gray 0 start end))))
        (mx-submit piece)
        (push! pieces piece)
        (set-tag! cursor (decimal end))))
    (if (= (size pieces) 1) (at pieces 0) (mx-concat pieces 0))))

; One autoregressive pass followed by masked refinement.
(defun token-kv ((w node) (x node)) node
  (linear w (norm w x "decoder.layers.0.norm_c") "decoder.layers.0.self_attn.kv"))
(defun attend-kv ((q node) (kv node) (mask node)) node
  (attend q (mx-slice kv 2 0 192) (mx-slice kv 2 192 384) 6 mask))
(defun step ((w node) (cross node) (kv node) (q node) (pos node) (mask node)) node
  (let* ((y (attend-kv q kv mask))
         (x (mx-add pos (project w y "decoder.layers.0.self_attn.out_proj")))
         (cq (linear w (norm w x "decoder.layers.0.norm1") "decoder.layers.0.cross_attn.q"))
         (c (attend-kv cq cross (node "none")))
         (z (mx-add x (project w c "decoder.layers.0.cross_attn.out_proj")))
         (ff (linear w (norm w z "decoder.layers.0.norm2") "decoder.layers.0.linear1")))
    (norm w (mx-add z (linear w (mx-gelu ff) "decoder.layers.0.linear2")) "decoder.norm")))
(defun label ((w node) (hidden node)) node (mx-argmax (linear w hidden "head") -1))
(defun decode ((w node) (memory node) (limit i64)) node
  (let* ((n (mx-dim memory 0)) (dims (list n limit 192))
         (pos (mx-broadcast (mx-slice (mx-weight w "positions") 1 0 limit) dims))
         (q (mx-broadcast (mx-slice (mx-weight w "queries") 1 0 limit) dims))
         (cross (linear w memory "decoder.layers.0.cross_attn.kv"))
         (table (mx-weight w "embedding")) (bos (- (mx-dim table 0) 2))
         (init (token-kv w (mx-broadcast (mx-slice table 0 bos (+ bos 1)) (list n 1 192))))
         (tokens (node "")) (none (node "none"))
         (kv (fold (i 0 (- limit 1)) (state init)
               (let* ((p (mx-slice pos 1 i (+ i 1))) (query (mx-slice q 1 i (+ i 1)))
                      (id (label w (step w cross state query p none)))
                      (next (token-kv w (mx-add (mx-take table id 0) p))))
                 (push! tokens id)
                 (mx-concat (pair state next) 1))))
         (prefix (mx-concat tokens 1))
         (visible (mx-is-zero (mx-cumsum (mx-is-zero prefix) 1)))
         (valid (mx-concat (pair (mx-ones-bool (list n 1)) visible) 1))
         (mask (mx-mask-and (mx-eye-mask limit 1) (mx-reshape valid (list n 1 1 limit))))
         (hidden (step w cross kv q pos mask))
         (outputs (triple (label w hidden) hidden prefix)))
    (mx-eval outputs) outputs))
