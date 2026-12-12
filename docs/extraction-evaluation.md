# Extraction and publication review

The Genkai parser is scoped to NDL PID 992954. It uses two leaves and three horizontal tiers of vertical main text, preserves ruby/marginal lines in raw layout, and excludes narrow/marginal lines from candidate assembly. Reading order is derived from geometry rather than trusting OCR ORDER. Multiline and cross-page entries retain individual source spans; a trailing unfinished entry remains incomplete.

This is a **provisional parser** based on XML measurements. Its geometry still needs comparison with images and an independently annotated gold set. Do not apply it to the 1940 Dainihon edition. The CLI explicitly rejects that combination.

## Observed run

* Pages: Genkai 71–100 (30 consecutive frames).
* Parser v1: 1,943 candidates; eight failed structural validation because an OCR sense number had no following text. The failed run remains recorded; it was not published.
* Parser v2: the same 1,943 candidates, all passing JSON Schema and exact source-span checks. Broken sense numbering retains the entire original entry as one unresolved candidate for review.
* Current run: `5dfc4a896c198eef1dd806b7cc0980f6f774d2041f9a27414e716d3ac277b98b`.
* Human-reviewed entries: **0**. Public entries/senses: **0**.
* Boundary precision/recall, headword accuracy, CER, and semantic faithfulness: **not measured**. The 1,943 count is not a claim of correct dictionary entries.

## Review contract

Export JSONL with the documented CLI. Each line has run/candidate identity, expected payload hash, decision, reviewer, reason and editable payload. Reviewers must compare the source image, resolve boundaries, retain the exact source text/evidence, supply a modern explanation, and set `requires_review: false`, `boundary_complete: true`, `ocr_status: human_verified`. Review metadata is a curator assertion recorded in revisions, not an AI-generated approval.

Changes to original OCR text are not silently accepted: original spans must still match the immutable source. A corrected headword can be supplied while the OCR evidence stays intact. For full corrected transcriptions or changed segmentation, keep a separate editorial record and establish stable key mappings before extending this schema; this initial implementation does not guess those mappings.

Import is atomic across all supplied records. Pending decisions, missing reviewer/reason, wrong source spans, stale hashes and incomplete approvals fail without partial canonical writes. Exact replay does not create another revision or change IDs. Rejection of a previously approved candidate withdraws its canonical senses for the next release.

## Quality gate

Publication requires `data/reviews/ndl-992954-quality.json` authored by the responsible reviewer, with:

```json
{
  "approved": false,
  "reviewer": "",
  "reviewed_at": "",
  "asset_hash": "copy the evaluated run's exact asset_hash",
  "gold_pages": 0,
  "reviewed_senses": 0,
  "boundary_precision": 0,
  "boundary_recall": 0,
  "headword_accuracy": 0,
  "serious_errors": null,
  "cer": null
}
```

This intentionally failing example is not an approval. The required thresholds are 30 gold pages, 200 reviewed senses, boundary precision/recall ≥ .95, headword accuracy ≥ .98, zero serious errors and a measured CER. The publisher checks the asset identity and current rights as well as every published sense's evidence. The software cannot independently attest that a human's scholarly judgments are correct; review credentials and editorial responsibility remain operational controls.

Use a second independent annotator and adjudication where possible. Select varied page layouts and page boundaries. Compare source images rather than using the extractor's output as its own ground truth. A lower approved scope requires an explicit documented quality-policy revision; do not inflate counts or label a synthetic set as historical evidence.
