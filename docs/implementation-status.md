> 2026-12-11追記: 以降の辞書構造化・読解API・UI変更の最新状況は [reader-status.md](reader-status.md) を参照してください。以下は先行するOCR実装時点の記録です。

# PLAN.md implementation status

The application runs with 24 NDL PDM source volumes / 5,532 searchable OCR pages. Source OCR has a separate, explicitly uncorrected collection and per-volume rights/URL list; see [collection details](ocr-collection.md). The full structured-dictionary plan is **not complete**: reviewed modern definitions still require editorial work. OCR pages are not counted as approved senses or headwords.

| Task | Status | Evidence / remaining work |
| --- | --- | --- |
| T00 | Implemented and exercised | Both specified dictionaries return metadata, OCR, layout and PDM IIIF manifests; provenance recorded. |
| T01 | Partial; review blocked | 30 consecutive Genkai layouts acquired. Browser image access returned ERR_BLOCKED_BY_CLIENT. No independently transcribed gold set exists. |
| T02 | Verified locally | Pinned real PostgreSQL/PGroonga/Groonga/PostgREST; NormalizerTable and query syntax tested. |
| T10–T13 | Implemented and tested | Schemas, roles, vendor subset, `&@~` RPCs, cold scan parity, HTTP/permissions/timeout tests. |
| T20 | Implemented and exercised | NDL CLI, immutable cache/history, hashes, terms snapshots, bounded requests and failures. |
| T21–T22 | Provisional implementation | Geometry-based Genkai extraction, page continuation, sense candidates, exact evidence. 1,943 candidates structurally validate; extraction accuracy remains unmeasured. |
| T23 | Workflow implemented; data gate unmet | Review, corrections, stable IDs, revisions, dry-run/publication/rollback exercised with isolated fixtures. Zero human-reviewed real entries. |
| T24 | Implemented and tested | Entry/source/release/example RPCs and independent example search index. No real reviewed examples yet. |
| T30–T31 | Implemented and browser-tested | Search/detail/sources/about, literal/query, URLs/history, pagination, runtime validation, IME, recovery and stale responses. |
| T32 | UI implemented; real-data acceptance pending | Source/edition/page/original text and verified external link rendering tested with explicit UI fixtures. No claim of a reviewed real definition-to-image journey. |
| T33 | URL contract documented | `/search?q=ENCODED_TEXT&mode=literal`. No claim of live Kokusho integration or verified image regions. |
| T40 | Not implemented | Second dictionary's raw availability is checked; its edition-specific parser and gold set await first-source validation. |
| T41 | Partial | [Historical UniDic 2026.12](unidic.md) supports dictionary search and local analysis in the reader (CC BY-NC-SA 4.0). OpenCHJ texts remain outside the dataset. |
| T42 | Software implemented; results in evidence | Isolated load-test harness, transactional rollback, backup/restore, operations docs. Performance targets must be assessed against recorded measurements, not assumed. |
| T43 | Pending responsible reviewer | Human transcription, semantic accuracy and scope approval remain required. No public deployment. |

The next concrete editorial input is an image-checked gold set and reviewed candidate JSONL, plus the quality report described in `extraction-evaluation.md`. The application can then consume the review and publish within the existing workflow. The plan's optional Phase 5 features were not added.
