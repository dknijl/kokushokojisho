# Data ownership and identity

`ingest` owns acquisition metadata, immutable page content, extraction runs, candidates and retained release snapshots. `dict` owns works, edition/volume identities, lexemes, source entries/senses, modern explanations, forms, citations, examples and review revisions. `published` contains only precomputed search rows, detail JSON, approved source metadata and one release record. `api` exposes read-only RPCs.

The public tables are real tables with persistent search text. Searching does not join the canonical dictionary or aggregate JSON. Both entry and example indexes use TokenBigram, NormalizerNFKC150 and the qualified NormalizerTable mapping. NFC search forms do not overwrite original display text.

Source identity is provider + external ID + edition label. Asset identity additionally includes the immutable batch content digest. Entry identity is an edition-specific geometry anchor, not an OCR text hash. A changed reading order or changed segmentation needs an explicit curator mapping; automatic merging across dictionaries is intentionally absent. Homographs remain distinct lexemes unless a curator establishes a common identity. Dictionary comparisons are available as separate results with their individual evidence.

Page text is the exact newline-joined XML LINE strings in provider document order. `start`/`end` offsets are zero-based Unicode codepoints with an exclusive end. Candidate reading order is independent and records each segment's original offset. Coordinates are original image pixels, with width/height retained. Missing canvas or uncertain region correspondence never becomes a fabricated image crop.

One review import is one transaction. It checks the exported payload hash before mutation, records the previous/new payload and reason, and keeps lexeme/source-sense IDs across corrections. Exact review replay is a no-op. Removed senses are withdrawn. Publication takes the same advisory lock as review and staging, validates evidence and rights, builds all public projections, and replaces their rows in a transaction without changing table/index identities. Failed publication rolls back all tables and release metadata.

Release snapshots are content-addressed, immutable JSON and writable only by the batch publisher. Rollback restores a retained snapshot atomically and rechecks current source rights and the artifact's quality approval. It is not an emergency bypass for withdrawn rights.

Roles: `kokusho_owner` NOLOGIN owns objects; the ETL role edits private canonical/staging tables; the publisher reads canonical data and updates public projections. `kokusho_authenticator` can assume only `kokusho_anon`. Anonymous readers have selected RPC execution and public projection SELECT, no private-schema USAGE or writes. `pgroonga_command` is explicitly revoked from PUBLIC.

Apply migrations with `make db-migrate`. Applied migration checksums are immutable; use a new migration for changes. PostgREST is notified to refresh its schema cache.
