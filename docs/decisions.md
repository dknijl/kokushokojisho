# Implementation decisions and observed deviations

2026-12-11: Work began in an empty Git repository. PLAN.md is preserved verbatim as the supplied specification; this log records measured differences from its example code.

| Decision | Evidence / reason |
| --- | --- |
| PostgreSQL 18.7 / PGroonga 4.1.1 / Groonga 16.1.8, PostgREST 14.1 | Available arm64 images and successful real migrations/query/HTTP tests. Versions are pinned; runtime image digests are recorded in evidence. |
| Do not preload the main `pgroonga` library | A minimal index failed with `db not initialized` under `shared_preload_libraries=pgroonga`. Removing this erroneous setting fixed first-use initialization. No search fallback was used. |
| Fully qualify `index_name` as `published.entry_documents_pgroonga_idx` (and examples) | `schema_name` plus an unqualified name could miss variants or fail to find the index on a cold sequential scan in 4.1.1. Both fixed names are supplied; cold-plan tests assert a known ID and record EXPLAIN. |
| Literal mode is an escaped quoted phrase | `pgroonga_query_escape('A OR B')` alone still interpreted OR. The failing regression was fixed by quote wrapping; raw query mode is unchanged. |
| Quarantine conflicting and non-Han upstream mappings | The source contains `齊→斉` and `齊→斎`, and kana transformations forbidden by the historical-spelling requirement. Preserve the original vendor file; generate a reviewed subset and list every exclusion. |
| No production dictionary seed | The real 30-page sample has no independent image transcription or scholarly review. Test examples stay isolated; the public UI accurately says zero approved entries. |
| Plain source links before an IIIF image viewer | Manifests and canvas labels are available, but the image preview was browser-blocked. Neither coordinate alignment nor visual OCR fidelity is verified. No crop is asserted. |
| No LLM adapter in the initial implementation | Optional in the plan; rule-based extraction already produces an explicit review queue. No untrusted OCR is granted tool authority or sent to a model. |
| Local HTTP only | A production hostname, TLS termination and publishing authority were not provided. The functional development preview uses loopback; public deployment remains separate. |

The initial source-only test state had no runnable application; no fabricated “red baseline” is claimed. Real red→green evidence includes the literal OR query, COPY staging identity failure, empty OCR sense splitting and cold sequential variant normalization. Browser selector failures were caused by accessible-name whitespace at explicit line breaks and were corrected against the observed accessibility tree.

Expert contracts used: `code.boundary.v1` for URL/review/API validation, `code.effects.v1` for immutable acquisition and atomic publication, `code.protocol.v1` for retry/replay/revision identities; `ui.async.v1` and `ui.accessibility.v1` for search cancellation, recovery, IME, history and semantic controls. Local tests cover those software contracts. Image transcription, a screen-reader session and scholarly review remain distinct unverified activities.
