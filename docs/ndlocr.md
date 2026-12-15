# Local NDLOCR for printed dictionaries

Run from the repository root. The reader and database continue to use the original NDL text and original offsets. These commands generate separate, unreviewed readings for comparison. They use the local scans, manifests, provider OCR and inspected spreads in [printed-layout.json](../config/extraction/printed-layout.json). The supported books are Genkai (`992954`) and Jirin (`863016`).

## Fresh OCR on Metal

On Apple silicon, install the Lite environment below, then add the Metal dependencies and run the following commands from a session with GPU access.

```sh
uv pip install --python .runtime/lite-env/bin/python onnx==1.17.0 mlx==0.32.4 mlx-metal==0.32.4
.runtime/lite-env/bin/python scripts/ndlocr.py genkai 401 --engine metal
.runtime/lite-env/bin/python scripts/ndlocr_review.py
```

The Metal engine rereads every JPEG and recognizes every crop on each invocation. It never loads a preview or skips a completed page. It uses the existing verified line boxes and layout order. The recognizer uses the pixels and crop dimensions. Layout detection is outside this benchmark. A single invocation can process multiple spreads with the same model weights.

### Genkai image-only transcription, Metal v3

`--engine metal` selects the Genkai decoder for inspected Genkai scans. Jirin continues to use Metal v2. Run the commands above, then open `data/processed/ndlocr/index.html` to see every change. The v3 output directory is `data/processed/ndlocr/metal-v3/992954/`.

| File for spread 401 | Contents |
| --- | --- |
| `401.txt` | Image-only dictionary transcription |
| `401.unadapted.txt` | Full base recognizer reading before the Genkai corrections |
| `401.json` | Both readings per line, provider text for comparison, original offsets, crops and model identities |

Images and verified box geometry are the only recognition inputs. No prior predictions, provider readings, page-specific dictionary entries or reference quotes enter the model. The pipeline still requires the NDL source objects to establish layout, validate provenance and retain original offsets. The recognizer does not detect the layout of an arbitrary new book.

The [domain decoder](../scripts/ndlocr_domain.py) uses the current character's neural features, the adjacent positions in the same crop, character classes and crop geometry. Each token can be copied, substituted or omitted. This follows the reference transcription conventions, which can omit genuine side readings and inflections. Use the unadapted text and the image to check missing material. The HTML view shows omitted lines too.

**Image-only character error was 4.54%** on 146 Genkai spreads from 354 through 500 excluding 404. The [evaluation record](evidence/ndlocr-metal-v3.json) covers 52,401 freshly recognized lines. The scoring protocol was unchanged. It counted 15,055 Levenshtein edits across 331,479 reference characters in 9,659 complete entries and excluded 403 held entries. Empty predictions remained in the comparison. The references are AI transcriptions, so the score measures agreement with them. The target applies to the aggregate sample. Individual spreads can exceed 5%.

The same pass produced 30,595 edits before the Genkai correction. The decoder improved 4,876 entries, tied on 4,481 and worsened 302. It changed 8,548 lines. For 2,925 of those, the output contained no scored characters where the base model had predicted some. Both outputs remain available. The earlier v2 all-line score was 30,604 edits (9.23%).

### Reproduce the evaluation and training

```sh
.runtime/lite-env/bin/python scripts/evaluate_ndlocr.py --metal
.runtime/lite-env/bin/python scripts/benchmark_fresh_ocr.py metal --pipeline
.runtime/lite-env/bin/python scripts/benchmark_fresh_ocr.py metal-v2 --pipeline
```

[Training](../scripts/train_genkai_ocr.py) uses 238 earlier spreads for the new decoder, with 15 additional spreads for development. The [manifest](../config/extraction/genkai-metal-v3.json) records those splits, the v2 base calibration hash, the decoder weights hash and the character IDs. The development split applies to this additional decoder. The earlier v2 calibration used some of those development pages. The 146 evaluation pages were excluded from fitting both stages.

To rebuild the weights in a new directory from the earlier scans, run the following command. It generates fresh image features in memory, aligns them with earlier reference entries, trains for nine epochs on 639,765 tokens per epoch and writes a new manifest and weights. It does not replace the installed files.

```sh
.runtime/lite-env/bin/python scripts/train_genkai_ocr.py .runtime/genkai-decoder-rebuild
```

### Speed of fresh recognition

All timings include JPEG decoding, crops, GPU completion, retries and text decoding. The models stay loaded across images. Startup, source verification, reference scoring and output writes are outside the timer. The earlier CPU median was 2,942 ms per spread. The 500× target would require 5.9 ms per spread.

Metal v3 starts crops shorter than five times their width with a ten-position decoding pass. Both greedy and refined outputs must reach the end marker. Otherwise the entire crop runs at the usual sequence length. The larger models still handle long readings. Every crop gets a fresh prediction.

| Matched sample on Apple M6 | Metal v2 | Metal v3 |
| --- | ---: | ---: |
| Single-spread median, alternating order over 26 measurements per engine | 363 ms | 336 ms |
| Pipelined median, four passes of 13 spreads per engine | 222 ms | 216 ms |
| Pipelined mean, same runs | 220 ms | 238 ms |
| Edits per pass, 29,485 reference characters | 2,665 | 1,310 |

The median improvement was modest and varied with load. The v3 mean was slower in the 13-spread batch comparison. The two complete v3 evaluation passes had median intervals of 197 and 353 ms per spread. Both returned the same error counts. The v2 full pass measured 382 ms. Use the paired results for comparisons and the complete runs for accuracy.

### Previous Metal v2 workflow

Earlier output remains in `data/processed/ndlocr/metal-v2/`. The read-ahead workflow retains its existing decoder and its separate preview files. The following details apply to v2.

The [MLX adapter](../scripts/ndlocr_metal.py) decodes grayscale JPEGs and feeds the same intensity into all three model channels. Each decoder step projects just the new token. The sequence state is discarded after that batch. On multi-spread runs one worker decodes the next JPEG while Metal recognizes the current spread. No prediction crosses a batch boundary. The earlier `metal/` directory remains readable.

### Fresh timings on 15 December 2026

These [per-spread results](evidence/ndlocr-metal-v2.json) measure Genkai on an Apple M6. All v2 runs read the JPEGs and include crop preparation, all model passes, GPU synchronization, text decoding and row construction. They exclude initial model loading, source metadata checks, scoring and file writes. The recognizer uses verified provider boxes for layout, with no previous text predictions as input.

| Measurement | Previous Metal | Metal v2 |
| --- | ---: | ---: |
| Single spread, median of 26 alternating measurements per engine | 297 ms | 267 ms |
| Time per spread in three 13-spread runs, median | 296 ms | 227 ms with JPEG overlap |
| Errors in the 13-spread timing sample, 29,485 characters | 2,761 | 2,665 |

The single-spread test alternated engines on each scan and reversed the order on the second pass. The multi-spread test rotated the order of the previous engine, v2 without overlap and v2 with overlap. System load affected results. In the rotated test the v2 serial median was 415 ms and its individual run medians ranged from 238 to 445 ms. The overlapped run medians ranged from 220 to 241 ms. Use the alternating test for a single JPEG and the overlapped measurement for throughput. The [earlier CPU median](evidence/ndlocr-fresh.json) was 2,942 ms per spread. A 500× improvement would require 5.9 ms, below even the 18 ms measured for grayscale JPEG decoding alone.

### Accuracy on held-out Genkai spreads

| Output | Earlier Metal edits | Metal v2 edits | Metal v2 character error rate |
| --- | ---: | ---: | ---: |
| All lines, image only | 31,010 | 30,604 | 9.23% |
| All lines, combined with provider text | 28,125 | 26,590 | 8.02% |
| Main text, image only | — | 26,671 | 8.05% |
| Main text, combined with provider text | — | 22,892 | 6.91% |

All 52,401 lines were recognized afresh. The comparison uses 9,659 complete entries and 331,479 reference characters on spreads 354–500 except 404. It excludes 403 held entries. The references are AI transcriptions. These rates measure agreement with those readings. The combined all-line output improved 3,260 entries relative to image-only v2, tied on 5,197 and worsened 1,202.

The main-text files preserve the order of the body columns and list likely side readings separately. Narrow print just to the right of exactly one taller column in the same tier is marked as a possible side reading. The detector used geometry alone and marked 3,456 lines. The AI references often omit these annotations. Separating them improved 1,582 scored entries, with all others tied. A human should check individual assignments. Each `.side.json` lists the prediction, its original start offset and the associated column's offset. The full `.txt` and `.json` retain every reading. Use `.body.txt` for the main text and `.combined-body.txt` for its provider-assisted version.

### Calibration and evaluation

The three pinned PARSeq models predict characters sequentially and refine each line once. Readings of at least 25 and 45 characters advance to the larger models. The default horizontal inset is 10% on each side. Genkai uses 5% for boxes narrower than 49 pixels, increases the end-of-sequence logit by two, and uses [character-frequency adjustments](../config/extraction/genkai-metal-v2-bias.json) fitted on 121 earlier spreads. We reserved ten earlier spreads for development. The optional [combined-reading classifier](../config/extraction/genkai-metal-v2-confusions.json) uses all 131 earlier spreads to learn which aligned fragments to prefer based on adjacent characters, script, line length and crop geometry. These Genkai adjustments do not apply to Jirin.

Run the following commands in the Lite environment. Omit `--pipeline` for single-spread latency. The evaluation command scores all four outputs.

```sh
.runtime/lite-env/bin/python scripts/benchmark_fresh_ocr.py metal-v2 354 366 378 390 402 415 427 439 451 463 475 487 499 --pipeline
.runtime/lite-env/bin/python scripts/evaluate_ndlocr.py --metal --v2
```

To refit, run `scripts/evaluate_ndlocr.py --metal --fit-bias` followed by `scripts/evaluate_ndlocr.py --metal --fit`. These commands replace the v2 calibration files. The reader checks the calibration digest against the classifier. Rebuild the v3 decoder as well if the base calibration digest changes.

## Genkai comparison on 15 December 2026

The review page displays a combined reading alongside provider OCR, Lite and the conservative proposal. For a spread with a read-ahead file, inspect the differences at the original offsets with the following command.

```sh
.runtime/lite-env/bin/python scripts/genkai_review_tiers.py 401 --tier 0 --combined
```

[The rules](../config/extraction/genkai-lite-confusions.json) were fitted on 131 Genkai spreads from 219–350, excluding 287. They select fragments from the two OCR outputs using aligned differences. A rule needs at least ten observations. It chooses the provider fragment if replacing that single Lite fragment reduced total edit distance in training. Exact character pairs take precedence over script and length categories. A tie or an unknown pattern favors Lite. If an edit would leave only punctuation on a line with provider letters, the original is retained. Inference uses no reference quotes.

On the disjoint set of 146 inspected spreads from 354–500, excluding 404, 9,659 eligible entries contained 331,479 reference characters. The combined reading had fewer errors on all 146 spreads. Individual entries still require inspection. Relative to Lite, 4,255 improved, 4,463 tied and 941 got worse. The AI references may contain errors. The comparison measures agreement with them. No result here establishes human transcription accuracy or a 500-fold reduction in errors.

| Reading | Character edits | Character error rate |
| --- | ---: | ---: |
| Original NDL | 48,127 | 14.52% |
| Conservative proposal | 44,468 | 13.42% |
| Lite | 36,853 | 11.12% |
| Combined | 30,052 | 9.07% |

The [recorded counts and timings](evidence/ndlocr-reuse.json) use the same complete, unheld entries for each reading. The unprefixed better, worse and equal counts compare the conservative proposal with provider OCR. The combined_vs_lite counts compare the combined output with Lite. The review page's local totals can include training pages. Use the evaluation command for a disjoint comparison.

```sh
.runtime/lite-env/bin/python scripts/evaluate_ndlocr.py
.runtime/lite-env/bin/python scripts/benchmark_ndlocr.py 300 401 421
```

To rebuild the rules, run `scripts/evaluate_ndlocr.py --fit` in the Lite environment. This rewrites the rules file. Both evaluation and fitting require local scans, provider objects, inspected layouts, section files and the pinned Lite installation. Missing crops are recognized from the scans.

### Speed after layout review

When an inspected spread has a Lite preview, the runner compares source, scan and model identities, provider box IDs, original text, rectangles and actual crops. It uses the inspected order and offsets, even if two lines contain identical text. It sends only misses to Lite. Full hits avoid JPEG decoding and ONNX session creation. Preview files are trusted local outputs. Matching metadata cannot detect a hand-edited prediction. A stale source or model identity stops reuse.

The benchmark compares fresh Lite recognition against reusing a preview for a newly inspected layout. It alternates execution order, checks equality of all rows and reports medians over five runs per mode. These times include source preparation, layout processing and image hash checks in a warm Python process. They exclude startup, initial model loading, preview creation, output writes and HTML rendering.

| Spread | Crops rerun / total | Fresh | With reuse | Speedup |
| --- | ---: | ---: | ---: | ---: |
| 300 | 0 / 361 | 2,786.71 ms | 4.92 ms | 566× |
| 401 | 0 / 429 | 3,677.44 ms | 4.84 ms | 759× |
| 421 | 6 / 426 | 3,902.37 ms | 137.80 ms | 28× |

These timings apply to the measured machine and workload. First-time OCR still needs inference. The original CLI now selects Metal (MPS) automatically when available. Full-precision MPS and CPU produced the same 1,116 output rows on Genkai 217, 300 and 401. Lite uses ONNX Runtime on CPU.

## Results on 13 December 2026

Lite had fewer character errors than the original CLI on 19 of 24 Genkai spreads. The advantage was largest on the 12 recent spreads used to develop the comparison. On the 12 earlier spreads, Lite won seven and the CLI won five. The [comparison counts and spread numbers](evidence/ndlocr-comparison.json) also include the CLI run across all 120 inspected Genkai spreads. Compare engines only on the matched subsets.

| Matched sample | Entries | Reference characters | Saved OCR | CLI | Lite |
| --- | ---: | ---: | ---: | ---: | ---: |
| Genkai 207–218 | 825 | 27,352 | 16.68% | 16.17% | 13.51% |
| Genkai 101–189, every eighth spread | 747 | 21,388 | 17.40% | 15.30% | 15.08% |
| All matched Genkai | 1,572 | 48,740 | 17.00% | 15.79% | 14.20% |
| Jirin 52 | 7 | 145 | 14.48% | 25.52% | 16.55% |

Lower rates indicate closer agreement with the AI transcriptions. Jirin 51 had no eligible comparison text. The seven Jirin entries are too few to establish a reliable preference. On Genkai 217, Lite recovered the opening kana くんろく but read the adjacent spelling 熏陸 as 刑廳. Check ambiguous spellings against the scan.

## Reread a spread

With the environments below installed, run the following commands for Genkai spread 217.

```sh
.runtime/lite-env/bin/python scripts/ndlocr.py genkai 217
.runtime/lite-env/bin/python scripts/ndlocr_review.py
```

Use `jirin 51 52` for both inspected Jirin spreads. Omit the numbers to process every inspected spread in a book. The default Lite command checks source images, skips matching completed pages and refuses to overwrite conflicting results.

Open `data/processed/ndlocr/index.html` to compare the readings with each other and the source scans. The page links to the following local files.

| File under `data/processed/ndlocr/` | Contents |
| --- | --- |
| `lite/992954/217.txt` | Lite readings in the inspected order, separated by print tier |
| `lite/992954/217.json` | Both readings per region, original offsets and box IDs, crop coordinates, source and model hashes |
| `lite/992954/217.review.txt` | Conservative proposal using both the original and fresh OCR |
| `lite/992954/217.combined.txt` | Genkai-only combined reading for inspection |
| `992954/217.*` | Corresponding files from the original NDLOCR CLI |
| `summary.json` | Counts and edit distances by source and engine, with separate totals for matched spreads |

Only the original text has the original character offsets. The `xyxy` coordinates identify the provider rectangle. The narrower `input_xywh` rectangle goes to the recognizer. Both use the upper left of the original image as origin. The proposal retains the original line unless a longer reading without 〓 differs by at most one edit per four original characters on a line of at least five characters. It can also fill 〓 from an equal-length aligned substitution of up to three characters. Check the image before accepting a change.

## Setup on Apple silicon

The optional environments keep the models and libraries out of the main project. The National Diet Library publishes [NDLOCR-Lite](https://github.com/ndl-lab/ndlocr-lite) and [NDLOCR CLI](https://github.com/ndl-lab/ndlocr_cli) under CC BY 4.0. The commands use the upstream recognition code and models. The local scripts adapt the crops, device selection, output and comparison.

### Lite on CPU

```sh
git clone https://github.com/ndl-lab/ndlocr-lite.git .runtime/ndlocr-lite
git -C .runtime/ndlocr-lite checkout 339d8e458774f8f63b833135df16ccae500eb04a
uv venv --python 3.12 .runtime/lite-env
uv pip install --python .runtime/lite-env/bin/python -e ./etl \
  onnxruntime==1.23.2 opencv-python-headless==4.11.0.86 numpy==2.2.2 \
  pillow==13.0.0 networkx==3.3 lxml==6.1.3 tqdm==4.66.4 rapidfuzz==3.14.7
```

Lite starts with the bundled 30-character PARSeq model and uses its upstream cascade for longer lines. The project supplies the layout. To test Lite's own detector and reading order on a whole image, run the upstream command separately.

```sh
.runtime/lite-env/bin/python .runtime/ndlocr-lite/src/ocr.py \
  --sourceimg data/processed/genkai-992954/217.jpg \
  --output data/processed/ndlocr/lite-full/992954
```

### Original CLI on Metal or CPU

```sh
git clone https://github.com/ndl-lab/ndlocr_cli.git .runtime/ndlocr_cli
git -C .runtime/ndlocr_cli checkout b844abf8e8251eb89e3e75b8b96c70be7d2c930e
git -C .runtime/ndlocr_cli submodule update --init --depth 1 submodules/text_recognition_lightning
curl -fLsS --create-dirs \
  -o .runtime/ndlocr_cli/submodules/text_recognition_lightning/models/resnet-orient2.ckpt \
  https://lab.ndl.go.jp/dataset/ndlocr_v2/text_recognition_lightning/resnet-orient2.ckpt
uv venv --python 3.12 .runtime/ndl-env
uv pip install --python .runtime/ndl-env/bin/python -e ./etl \
  torch==2.8.0 torchvision==0.23.0 pytorch-lightning==1.8.6 torchmetrics==0.11.4 \
  setuptools==80.10.2 numpy==1.26.4 pandas==2.3.3 hydra-core==1.3.8 \
  hydra-colorlog==1.2.0 rich==15.0.0 lxml==6.2.1 opencv-python-headless==4.11.0.86 \
  six==1.17.0 rapidfuzz==3.14.7
.runtime/ndl-env/bin/python scripts/ndlocr.py genkai 217 --engine cli --device mps
.runtime/ndl-env/bin/python scripts/ndlocr_review.py
```

Omit `--device` to select MPS automatically with CPU fallback, or specify `--device cpu` to force CPU. The adapter calls stage 3 (`LineOcrProcess`), including NDLOCR's preprocessing, ResNet and CTC decoder. It omits CUDA timing and the training loss. It checks the checkpoint digest before loading the weights.

## Comparison method

The recognizers receive only image regions. For the original CLI and CPU Lite comparisons, input boxes are normally inset by 8% on both sides to reduce adjacent column interference. The CLI applies its own small padding. The script uses the existing right-to-left order within tiers for both engines. This measures line recognition. It does not evaluate either engine's layout detector.

After recognition, the review script matches the stored AI transcriptions in `config/extraction/*-section.json` to complete OCR regions. It excludes held entries and partial regions. It preserves Unicode letters, numbers and 〓, ignoring whitespace, punctuation and editorial delimiters. The character error rate is the sum of per-entry Levenshtein distances divided by total reference characters. Different historical glyphs still count as differences. These are development comparisons with AI readings, without independent human verification.

## Preparing upcoming Genkai spreads

Use Metal for Genkai read-ahead on this Mac. The [verified batch](evidence/genkai-metal-read-ahead.json) covers 70–97 and 505–632, with 54,383 lines across 156 scans. Spreads 505–540 use the original Metal reader. The other 120 use v2. The final scan has one printed leaf, with text only in the first two tiers. The blank tier exception requires the exact image, OCR and region sets on 632.

```sh
.runtime/lite-env/bin/python scripts/genkai_read_ahead.py 505 632 --engine metal
.venv/bin/python scripts/genkai_review_tiers.py 505 --preview --metal
.runtime/lite-env/bin/python scripts/genkai_review_tiers.py 505 --preview --metal --combined
```

Read-ahead preserves CPU previews and stores Metal results separately in `data/processed/ndlocr/ahead-metal/992954`. Rerunning validates completed rows against the matching decoder, weights, calibration and crop geometry before skipping them. Missing rows require a GPU. The comparison maps the readings back by provider box ID even after the reading order changes. Direct `ndlocr.py --engine metal` runs still perform fresh recognition.

On scans 401, 499 and 500 the measured median recognition time was 2.357 seconds on CPU, 0.237 seconds on Metal and 0.364 seconds on Metal v2. Against 6,028 AI-transcribed characters the corresponding edit counts were 654, 534 and 514. These timings cover recognition only. Image review, dictionary extraction and PostgreSQL publication are separate steps.

The earlier CPU cache covers 219–286 (26,182 readings) and 288–352 plus 354–403 (42,512 readings). Each reading maps to the original provider boxes. Spread 287 is the volume title page. Spreads 353 and 354 show the same printed pages, and the index uses 354. These counts measure OCR preparation only. See [dictionary status](dictionary-status.md) for published entries.

Estimated geometry is for inspection only. Each comparison checks the scan and OCR hashes, original text and box coordinates. The displayed offsets follow the current reading order even when the reviewer has changed it.

```sh
.runtime/lite-env/bin/python scripts/genkai_read_ahead.py 219 286
.runtime/lite-env/bin/python scripts/genkai_read_ahead.py 288 352
.runtime/lite-env/bin/python scripts/genkai_read_ahead.py 354 403
.venv/bin/python scripts/genkai_review_tiers.py 225 --preview --tier 0 --lite
```

The final line of each tier shows differing Lite readings. Omit `--lite` for the original review format. The read-ahead command requires local JPEGs and IIIF receipts. It skips completed spreads when the inputs, engine and model hashes still match.

## Regression and proof coverage

Run the ETL suite from the repository root. The two Z3 files should produce six and seven `unsat` results respectively. A satisfiable query means the modeled claim has a counterexample.

```sh
.venv/bin/python -m unittest discover -s etl/tests
z3 etl/tests/ocr_invariants.smt2
z3 etl/tests/ndlocr_invariants.smt2
```

The [generated cases](../etl/tests/test_ocr_properties.py) use permutations, boundary values, input mutations and retained receipts. They cover the following changes in the local history through `f589b46`. The initial import already contained substantial implementation and test code. The history does not establish a complete list of bugs.

| Evidence | Property exercised |
| --- | --- |
| 5fdc232 | The [backup tests](../etl/tests/test_backup_files.py) enumerate verification flags and failures. Ordinary verification leaves backups alone. |
| 93fbb85 | A pair of redirected homonyms must remain reciprocal. The image and text paths must agree on canonical page labels. |
| 5adad16, 4bd9183, 629880a | Numbered repeated definitions retain their offsets. Reviewed spellings preserve index order and round-trip to that index row on the pinned image. |
| 7326d3e | Each recheck has one matching parent and a unique interval. |
| 68ea9ac, 2a5a6dd | A page turn may fall immediately before a number. Only an anchored annotation gets the rounding allowance. Etymologies supply no heading evidence. |
| 3eed0d9, d2d6b73 | A short outer column needs three tiers. A mixed-kana noun must not consume its shorter neighbor. |
| 8e9e871, bbadce3 | Touching columns and trailing ruby must match their geometry and text pins. |
| 629880a, bb0b0ad | Published prefixes retain every pin. Extending a sense keeps earlier senses intact and both source citations attributable. |

Concrete counterexamples found during testing include `False` matching box 0, a fractional IIIF label truncating to an integer, and two identical lines both passing a substring check at offset 0. A continuation could also accept an altered opening source ID or tail URL. Combining two individually plausible alignment decisions could erase both readings and leave punctuation alone. These inputs now exercise the rejection or fallback path.

The [original six queries](../etl/tests/ocr_invariants.smt2) cover page consumption, window movement, clipping and row replacement as described in [OCR loading](ocr-loading.md). The [seven additional queries](../etl/tests/ndlocr_invariants.smt2) cover crop containment, tier cursor advancement, cached recognition equivalence, two properties of compacting misses, combined output length and preservation of earlier senses.

The additional models assume nearest-integer crop rounding, positive input dimensions, ordered non-overlapping alignments, unique box IDs, authentic cached predictions and deterministic recognition for identical model inputs. These are proofs of the stated arithmetic and array properties. The software, storage, models, transcription accuracy and database are outside that proof boundary.
