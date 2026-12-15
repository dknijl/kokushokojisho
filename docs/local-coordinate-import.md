# Local dictionary import, 13 December 2026

The local Compose database gained 2,200 provisional entries and 655 senses from 11 volumes. [Verification results](evidence/local-coordinate-import.json) include both import fingerprints and source counts. The [dictionary status report](dictionary-status.md) lists unresolved coverage separately.

| Dictionary | Added entries |
|---|---:|
| 下學集 | 661 |
| 色葉字類抄 | 171 |
| 節用集 | 746 |
| 辞林 | 274 |
| 大日本国語辞典 | 348 |

All added entries are machine extractions. The importer checks the hashes from the [isolated API trial](evidence/kagakushu-api.json), the original NDL batch, OCR pages, citation ranges, image coordinates and conflicting local records. It retains existing entries and published attribution. Each pass takes the import lock, checks the preview fingerprint, copies the additions in a single transaction and verifies the resulting details, search documents and headword forms.

The first pass added 1,701 entries. The image pass resolved 499 節用集 headings that failed the continuous whole-line check. The scans were decoded again with the existing red-mark extractor. It reproduced the pinned entries, rejected marks and pages byte for byte. The image pass rechecks each scan hash, reconstructs all measured marker positions and requires the same selections, exact OCR spans and preceding holds. The original warnings and marker coordinates remain in the entry details. Neither pass supplies missing definitions.

## Local replay

Run from the repository root with the original data, Compose database and API available. The offline image check needs `djpeg`. The commands below verify the existing releases without publishing new ones.

```sh
PYTHONPATH=etl:. .venv/bin/python -m scripts.setsuyo_original
./scripts/compose run --rm -T --no-deps -e PYTHONPATH=/workspace/etl:/workspace --entrypoint python etl -m scripts.check_coordinate_import
```

On an equivalent local base without these additions, run `-m scripts.import_coordinates` in place of `-m scripts.check_coordinate_import` to preview the first pass. Repeat with `--apply PREVIEW_SHA256` using the returned fingerprint. Then preview and apply the image pass with `--setsuyo-images`. A replay verifies the existing publication. A whole-volume OCR replacement can discard later additions, so keep the incremental receipts with the database backup.

## Genkai timings

On this Mac, preparing spreads 201–210 in one Python process took 11.444 seconds before caching and 0.636 seconds afterward. Both runs produced SHA-256 `1baa5d567c9a9b445f940aa101cf3328854cafc1a5341c2ae640439015a46f6f` over the list of section hashes. Input verification still reads and hashes the NINJAL file. Only the immutable page keys and their predecessors are reused.

[Migration 044](../db/migrations/044_citation_pages.sql) adds a 592 KiB page index. Full citation checks still match the source and page on the same citation. Timings below are single local runs in one read-only snapshot. Each pair returned identical details. A dry run of spread 218 also returned its original 64 IDs.

| NDL PID | Spreads | Matches | Before (s) | Indexed (s) |
|---|---|---:|---:|---:|
| 992954 | 219, 220 | 177 | 4.060 | 0.031 |
| 992954 | 213 | 81 | 3.928 | 0.022 |
| 3439535 | 101, 103 | 31 | 3.346 | 0.027 |
| 3438234 | 3, 17, 64 | 94 | 3.331 | 0.105 |
| 2538644 | 8 | 3 | 3.470 | 0.039 |

[NDLOCR-Lite comparisons](ndlocr.md#preparing-upcoming-genkai-spreads) are ready for spreads 219–286. Scan requests stopped on an HTTP 403 while checking an existing copy of spread 392. The locally held OCR text remains available across the volume.
