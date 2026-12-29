# Local NDLOCR for printed dictionaries

Run from the repository root. The reader and database continue to use the original NDL text and original offsets. These commands generate separate, unreviewed readings for comparison. They use the local scans, manifests, provider OCR and inspected spreads in [printed-layout.json](../config/extraction/printed-layout.json). The supported books are Genkai (`992954`) and Jirin (`863016`).

## Using the installed Mac app

Open **Lispect OCR** in your home Applications folder. Choose Genkai,
Genkai preview or Jirin. Enter a scan number and press Return, or use
the arrows to skip to the next available scan. Compare the original image
with Text, Checks or Genkai Tiers. Use Command-S to save the displayed
result as UTF-8 text. Command-R runs fresh recognition.

The installed command runs from any folder. Shell redirection writes to
the folder where you started the command.

```sh
lispect-ocr --list
lispect-ocr genkai 401 > genkai-401.txt
lispect-ocr genkai 556 --preview --session
lispect-ocr jirin 52 --json
```

The app includes a fixed snapshot of 561 dictionary scans, their verified
layouts and the model files. It works offline and independently of this
checkout. It accepts the listed scan numbers only. The command in
`~/.local/bin/lispect-ocr` expects the app in `~/Applications/Lispect OCR.app`.
Rebuilding the checkout does not update that copy.

## Lispect OCR on Apple silicon

The [Lispect application](../scripts/lispect_ocr/main.lisp) runs the fresh
Metal path from a pinned JPEG to text, JSON, ranked checks or interactive
tier review. It uses the [encoder and decoder](../scripts/lispect_ocr/model.lisp),
[batch and retry logic](../scripts/lispect_ocr/recognize.lisp),
[Genkai correction model](../scripts/lispect_ocr/domain.lisp)
and [review functions](../scripts/lispect_ocr/review.lisp) written in Lispect.
The application links no OCR-specific C++ code and starts no Python process.
Lispect's optional C++ runtime provides MLX tensor operations, TurboJPEG,
JSON and native memory management. It compiles the interpolation functions
from Lispect. Each recognition run decodes the original JPEG and recomputes
the activations. MLX can reuse a compiled encoder graph within the process.

Run from the repository root with Metal available.

```sh
make ocr-lispect
.runtime/lispect-ocr genkai 401
.runtime/lispect-ocr genkai 354 401 421 499 --json --pipeline --time
.runtime/lispect-ocr genkai 556 --preview --check
.runtime/lispect-ocr genkai 556 --preview --session
.runtime/lispect-ocr jirin 52 --json
```

The same output options and snapshot restrictions as the native reader
below apply. The build expects the extended Lispect checkout at
`../lispect` or `LISPECT_SRC=/path/to/lispect`. Run `make mlx` there to
build just the compiler. The extension is documented in that checkout's
`docs/mlx.md`. Use `tools/lispect-mlx` for builds. The installed global
Lispect CLI does not need to change.

The runtime takes already converted SafeTensors weights and verified layout
snapshots as inputs. The first build on a new machine still needs the Python
exporter described below to provision those inputs. Model training, the
provider-assisted fusion experiment, reference scoring and publishing remain
separate Python workflows. The previous reader remains available for parity
checks.

### Lispect runtime optimizations and matched timings

Both readers use the same MLX GPU operations. The earlier test below charged
layout loading and JPEG verification only to Lispect. It also restarted Lispect
every 12 spreads while Python retained its initialized models. The
[matched benchmark](../scripts/benchmark_lispect_runtime.py) reads the same
pinned layouts and scans, checks both hashes, decodes the JPEG, runs all model
passes and produces line readings for each reader. It rotates execution order
in blocks of 12. Each reader first recognizes the first page of the block
once outside the timer. Every timed recognition starts again from the JPEG.
The timing excludes initial model loading, output serialization and reference
scoring. JPEG pipelining was off.

| Fresh Genkai recognition, 146 spreads | Earlier Lispect | Optimized Lispect | Python |
| --- | ---: | ---: | ---: |
| Median per spread | 219.2 ms | 210.6 ms | 211.7 ms |
| Total | 31.868 s | 30.591 s | 30.563 s |

[All results](evidence/ndlocr-lispect-runtime.json) matched across 52,401
Genkai rows, 4,009 preview rows and 653 Jirin rows. The new runtime was
faster than its predecessor on 143 of 146 evaluation spreads. It reduced
total time by 4.0%. The total time difference from Python was under 0.1%.

A separate diagnostic run synchronized the GPU after the encoder and decoder
to isolate their costs. It timed two passes of scans 354, 401, 421 and 499
after a warm-up pass. These means include instrumentation and extra waits.

- Encoder and decoder together averaged 179 ms in Lispect and 177 ms in Python.
  The Lispect input load, verification and JPEG decode took another 21 ms.
  A 500× improvement on the matched Python median would require 0.42 ms for
  the whole spread.
- Lispect now resizes independent crops concurrently into disjoint output
  planes. Crop preparation fell from 5.51 to 1.25 ms. Python took 2.63 ms.
- The runtime stores native payloads directly in garbage-collected objects,
  reads JSON scalars without allocating temporary nodes, and can collect
  during outstanding GPU work. Preparing correction features fell from
  6.14 to 3.16 ms. Correction and text decoding together still cost about
  5.7 ms in Lispect versus 2.5 ms in Python.

Run from the repository root after building the extended compiler and reader.
The optional previous binary must be a separate copy of the earlier build
beside the same asset directory. Omit the option for a two-way comparison.

```sh
.runtime/lite-env/bin/python scripts/benchmark_lispect_runtime.py genkai --previous .runtime/baseline-lispect-ocr
.runtime/lite-env/bin/python scripts/benchmark_lispect_runtime.py genkai {556..567} 632 --preview
.runtime/lite-env/bin/python scripts/benchmark_lispect_runtime.py jirin
```

### Earlier Lispect timings before runtime optimization

The [per-page comparison](evidence/ndlocr-lispect-reader.json) matched
57,063 complete rows, including unadapted and corrected Genkai v3 output.
It checked every row against a new Python Metal run. The comparators alternated
order in blocks of 12, with JPEG pipelining off. The Lispect timer includes
reading the layout snapshot and checking the JPEG hash. The Python timer
starts after source verification and layout preparation. Neither includes
model loading or terminal output.

| Sample | Identical rows | Python median | Lispect median |
| --- | ---: | ---: | ---: |
| 146 Genkai evaluation spreads | 52,401 | 200.9 ms | 212.3 ms |
| 13 preview spreads | 4,009 | 186.8 ms | 189.8 ms |
| Two Jirin spreads | 653 | 192.0 ms | 201.4 ms |

Across eight single-spread CLI launches including startup and output,
the median fell from 632.9 ms to 294.3 ms (2.15×). The prepared bundle
avoids loading ONNX and rebuilding the layout each time. With models
loaded, Genkai recognition was 5.6% slower. A 500× speedup over 200.9 ms
would require about 0.40 ms per spread. Identical predictions on these
scans establish sample parity, without certifying unseen scans or other
MLX versions.

```sh
.runtime/lite-env/bin/python scripts/benchmark_native_ocr.py genkai --lispect
.runtime/lite-env/bin/python scripts/benchmark_native_ocr.py genkai {556..567} 632 --preview --lispect
.runtime/lite-env/bin/python scripts/benchmark_native_ocr.py jirin --lispect
.runtime/lite-env/bin/python scripts/benchmark_native_ocr.py genkai --launch --lispect
```

## Native Apple silicon OCR

Run from the repository root on a Mac with Metal access. The local executable
reads fresh JPEGs. It writes text to stdout by default and leaves existing OCR
receipts, previews and publications untouched.

```sh
.runtime/kojimaru-ocr genkai 401
.runtime/kojimaru-ocr genkai 354 401 421 499 --json --pipeline --time
.runtime/kojimaru-ocr genkai 556 --preview --check
.runtime/kojimaru-ocr genkai 556 --preview --session
.runtime/kojimaru-ocr jirin 52 --json
```

- `--json` writes one JSON object per spread, including both Genkai v3 readings,
  source hashes, model identifiers, crop geometry and original offsets.
- `--preview` uses the estimated Genkai layout and fresh Metal v2 read-ahead.
  The exported snapshot covers 70–97 and 505–632. Without this option the
  executable requires registered layouts. The local build includes 455
  registered Genkai spreads and two Jirin spreads.
- `--check` ranks differences against the original NDL text. On Genkai v3
  the comparison uses the unadapted recognition and also shows the correction.
  `--tiers` displays Genkai index headings and line offsets. In a one-page
  Genkai `--session`, enter `check`, `check 0`, `all`, a tier number, `reload`
  or `quit`. Reload runs fresh inference from the pinned scan.
- `--pipeline` verifies and decodes one following JPEG while the GPU processes
  the current spread. `--time` writes page number, line count and milliseconds
  to stderr. It excludes initial model loading, formatting and terminal I/O.

### Build and verify

The build uses the local Lite environment described below, Clang with C++20,
Lispect 0.7, Z3 and the Homebrew `jpeg-turbo` and `json-c` packages under
`/opt/homebrew`. It requires the retained sources, pinned index and scans for
the layouts being exported. Run the export with Metal access.

```sh
make ocr-native
.runtime/lite-env/bin/python scripts/benchmark_native_ocr.py genkai
.runtime/lite-env/bin/python scripts/benchmark_native_ocr.py genkai {556..567} 632 --preview
.runtime/lite-env/bin/python scripts/benchmark_native_ocr.py jirin
```

The [build exporter](../scripts/export_native_ocr.py) verifies the source
inputs and converts ONNX weights, calibration, character classes, layouts
and display headings once. It stores no model predictions. Run
`make ocr-export && make ocr-native` after changing source objects, model
files, layout inputs or index data. The executable verifies the exported
manifest against its compiled digest, checks the selected weights and layout,
and verifies the original JPEG on every run. It uses the exported snapshot
until rebuilt. Keep `.runtime/ocr-native/` beside `.runtime/kojimaru-ocr`.
This includes the native MLX library and Metal shaders. No Python interpreter
or Lispect compiler runs during recognition.

Lispect compiles the [crop arithmetic and retry rules](../scripts/native_ocr/recognize.lisp),
[encoder schedule](../scripts/ocr_inference.lisp) and
[line priorities](../scripts/ocr_check.lisp). The native C++ bridge handles
JPEG and JSON I/O, MLX tensor operations, Unicode text and orchestration.
The Python tools remain available for CPU Lite, the original NDLOCR CLI,
fusion with `--combined`, custom layout revisions, training, HTML review,
immutable receipt storage and reference evaluation.

### Native performance and output checks

The [paired benchmark](evidence/ndlocr-native.json) compared fresh model
output, source fields, offsets, crops and both v3 readings. All 57,063 rows
matched. The timers below exclude model setup. The native timer includes
layout loading and JPEG verification. The Python timer starts after layout
and source validation. Both include fresh image decoding and all retries.
JPEG pipelining was disabled.

| Sample | Identical rows | Python median | Native median |
| --- | ---: | ---: | ---: |
| 146 Genkai evaluation spreads | 52,401 | 204.7 ms | 206.5 ms |
| 13 Genkai previews | 4,009 | 206.0 ms | 221.6 ms |
| Two Jirin spreads | 653 | 203.1 ms | 205.2 ms |

The benefit was in single-spread command latency. Over eight process launches
on Genkai 354, 401, 421 and 499, the median fell from 614.8 ms to 278.1 ms
(2.21×). This includes startup and output. The native command uses prepared
weights and layouts and returns JSON to stdout. The Python command loads
ONNX weights, prepares the layout and checks the existing immutable JSON
after recognition. Neither uses saved predictions as model inputs. The
launch benchmark requires those four existing Metal v3 receipts.

```sh
.runtime/lite-env/bin/python scripts/benchmark_native_ocr.py genkai --launch
```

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

### Lispect scheduling for fresh Metal inference

Build the optional library from the repository root using Lispect 0.7,
Clang and Z3. The Metal reader automatically uses it on subsequent inference
runs, including read-ahead. Without the library the original schedule remains
available. Run the comparison from a GPU-enabled session with local scans.

```sh
make ocr-inference
.runtime/lite-env/bin/python scripts/benchmark_fresh_ocr.py metal --compare-lispect
```

The [Lispect scheduler](../scripts/ocr_inference.lisp) splits the encoder
work into small contiguous groups. MLX submits each group asynchronously
and rejoins its features in crop order before the original decoder runs.
Only slice boundaries are cached. The proof checks that each step advances,
stays within the batch and handles at most 2,304 image patches. The proof
does not cover floating-point results. The benchmark checks both original
and corrected predictions, coordinates and offsets on every run.

The [paired run on this Mac](evidence/ndlocr-lispect.json) covered all
146 evaluation spreads. Each schedule read every JPEG independently,
alternating which ran first. Timings include image decoding, all crops,
GPU completion, retries and row construction. They exclude model loading,
source validation, reference scoring and file writes. JPEG pipelining was off.

| Fresh Genkai Metal v3 | Original | Lispect |
| --- | ---: | ---: |
| Median per spread | 271.7 ms | 231.1 ms |
| Total recognition time | 40.09 s | 33.90 s |
| Edits against 331,479 AI reference characters | 15,055 | 15,055 |

All 52,401 rows matched exactly. Total throughput improved by 1.18×.
The 500× target for this baseline would require 0.54 ms per spread.
The review session timings below measure a separate operation on existing
readings.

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

## Checking Genkai OCR with Lispect

Build the native checker once from the repository root with Lispect 0.7,
Clang and Z3 on the path. These commands use an existing Metal preview.
They work without GPU access and leave the published text and receipts intact.

```sh
make ocr-check
.venv/bin/python scripts/genkai_review_tiers.py 556 --preview --metal --check
.runtime/lite-env/bin/python scripts/genkai_review_tiers.py 556 --preview --metal --combined --session
```

In the session, enter `check` for the ranked list, `check 2` for one tier,
`2` for the original tier sheet, or `all` for every tier. The session keeps
one snapshot in memory. Enter `reload` after changing a scan, layout, revision,
or prediction to revalidate the inputs and discard the previous snapshot.
Enter `quit` to exit. Use `--lite` for a CPU preview or omit `--preview` for
inspected layouts. Ordinary tier sheets require no Lispect build.

Each flag shows the tier, offset in the ordered NDL text, provider box IDs,
scan rectangle, and both readings. With `--combined`, the existing fusion
suggestion appears alongside them. The checker compares the independent
readings even if fusion chose the provider text. Inspect the original scan
before accepting any suggestion.

| Priority | Meaning |
| --- | --- |
| missing | No independent reading for this box |
| blank | The second reading lost all scored characters |
| gap | Either reading contains 〓 or �, even when both agree |
| major | Levenshtein distance is at least 25% of the longer scored reading |
| text | Smaller changes to letters or numbers |
| marks | Only unscored characters differ |
| agree | Identical text without a gap, counted in the summary only |

The first applicable rule wins. The [Lispect function](../scripts/ocr_check.lisp)
classifies 16 lines per batch. Its proof checks that each result stays within
its four bits and that the agreement code cannot hide a reported change,
missing reading, edit or gap. Python prepares the Unicode strings, edit
distances and input buffers. The proof does not cover those steps or certify
transcription accuracy.

### Measured review performance

On this Mac, the median over scans 556–562 with `--preview --metal --combined`
fell from 525.7 ms to 184.4 ms per standalone sheet (2.85×). The new command
checks the full NINJAL file digest and parses just the selected headings for
the pinned edition. All 559 spreads returned the same headings in the same
order as the full parser.

A session took 171.1 ms to return its first sheet. Repeating `all` took
0.084 ms, about 6,200× faster than restarting the previous command. The
first `check` after that sheet took 1.45 ms and repeat checks took 0.061 ms.
These are medians of 50 round trips per spread over pipes. Repeat checks
reuse the validated snapshot and edit distances, then rerun the native
classifier. Startup, input validation and fresh image recognition receive
no such speedup. The benchmark checks the original sheets byte for byte.

On registered scans 541–555, 430 of 433 entries whose highest priority was
missing, blank or gap differed from the saved AI transcription. Two of the
seven entries with complete OCR agreement also differed. The comparison
covered 855 complete entries and excluded 28 holds. These references are
AI readings and may contain errors.

```sh
git show fcf6d7f:scripts/genkai_review_tiers.py > .runtime/tiers-original.py
.runtime/lite-env/bin/python scripts/benchmark_ocr_check.py --baseline .runtime/tiers-original.py {556..562}
.runtime/lite-env/bin/python scripts/benchmark_ocr_check.py --audit {541..555}
```

## Preparing upcoming Genkai spreads

Use Metal for Genkai read-ahead on this Mac. The [verified batch](evidence/genkai-metal-read-ahead.json) covers 70–97 and 505–632, with 54,383 lines across 156 scans. Spreads 505–540 use the original Metal reader. The other 120 use v2. The final scan has one printed leaf, with text only in the first two tiers. The blank tier exception requires the exact image, OCR and region sets on 632.

```sh
.runtime/lite-env/bin/python scripts/genkai_read_ahead.py 505 632 --engine metal
.venv/bin/python scripts/genkai_review_tiers.py 505 --preview --metal
.runtime/lite-env/bin/python scripts/genkai_review_tiers.py 505 --preview --metal --combined
```

Read-ahead preserves CPU previews and stores Metal results separately in `data/processed/ndlocr/ahead-metal/992954`. Rerunning validates completed rows against the matching decoder, weights, calibration and crop geometry before skipping them. Missing rows require a GPU. The comparison maps the readings back by provider box ID even after the reading order changes. Direct `ndlocr.py --engine metal` runs still perform fresh recognition.

For a fresh read-ahead benchmark, supply a new output directory instead of the
default receipts. Repeat in a new process with a different new directory for
each timed run:

```sh
work=$(mktemp -d)
/usr/bin/time -p .runtime/lite-env/bin/python scripts/genkai_read_ahead.py \
  556 567 --engine metal --fresh-output "$work/result"
```

This runs recognition from the original local images and does not read previous
OCR results. It does not flush the macOS filesystem cache. Compare output
JSON byte-for-byte and use matched page ranges when reporting performance.

For Genkai Metal read-ahead, squat crops can take a shorter initial decoding
pass. A crop is accepted on that pass only when both the greedy prefix and
the refined output reach end-of-sequence. The remaining crops run the normal
decoder and long-line retries; the crop order, model weights and calibration
do not change. On all-new runs, source-receipt checks overlap model startup,
but the checks must finish before any result is written.
The decoder may queue one following Metal batch while the previous batch
returns its tokens. This keeps the queue bounded and does not reorder
the recognized crop results.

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
