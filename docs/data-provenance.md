# Acquisition evidence — 2026-12-11

Direct API requests succeeded for both candidates. These observations establish availability, not OCR accuracy or scholarly approval.

| Source | Metadata | Fulltext JSON | Layout | IIIF |
| --- | --- | --- | --- | --- |
| NDL 992954, 言海 第1–4冊 | title/volume match; 644 pages; 1889–1891 | 32,591,465 bytes, 644 page records | 71–100 acquired for extraction; 30 also probed | Presentation 2, 644 canvases, Access Restrictions `PDM` |
| NDL 1870620, 大日本国語辞典 卷一 | 538 pages; **1940**, not the first edition | 48,279,643 bytes | page 30 acquired | Presentation 2, 538 canvases, Access Restrictions `PDM` |

[NDL terms](https://lab.ndl.go.jp/service/tsugidigi/) describe the source data as PDM and ask reusers to retain free-reuse labeling and identify editing/processing. Continuous commercial API use is outside the no-application allowance. This implementation performed a bounded research acquisition; it does not schedule recurring acquisition or assert authorization for a commercial deployment.

The CLI records acquisition time, SHA-256, byte size, URL, response status, ETag and Last-Modified when supplied. The exact terms HTML is stored with the content-addressed acquisition batch. Rights metadata is in `data/sources.yml`. Raw files are private, ignored by Git and never served by Nginx.

Verified endpoints:

* [Genkai metadata](https://lab.ndl.go.jp/dl/api/book/992954), [OCR](https://lab.ndl.go.jp/dl/api/book/fulltext-json/992954), [layout 74](https://lab.ndl.go.jp/dl/api/page/layout/992954_74), [IIIF](https://dl.ndl.go.jp/api/iiif/992954/manifest.json).
* [Dainihon metadata](https://lab.ndl.go.jp/dl/api/book/1870620), [OCR](https://lab.ndl.go.jp/dl/api/book/fulltext-json/1870620), [layout 30](https://lab.ndl.go.jp/dl/api/page/layout/1870620_30), [IIIF](https://dl.ndl.go.jp/api/iiif/1870620/manifest.json).

Image inspection was attempted in the in-app browser on the exact manifest image URL for Genkai page 74. The browser returned `net::ERR_BLOCKED_BY_CLIENT`. **No image-to-OCR transcription comparison or coordinate verification is claimed.** No image was downloaded to bypass that restriction. The 30 acquired layouts are an evaluation sample awaiting image-based annotation, not a gold set.

## Variant data

The official [kokubunken/kokusho-itaiji-search](https://github.com/kokubunken/kokusho-itaiji-search) repository is pinned to `0fe0da905053588627146e7f037457a64285a93c`. Original SQL and MIT license are retained in `vendor/kokusho-itaiji-search`; its checksum and exclusions are in `provenance.json`.

The original file has 1,719 INSERT rows and 1,718 unique targets. `齊` maps to both `斉` and `斎`; it is quarantined rather than silently choosing one. Non-Han targets/mappings, including `ゐ→い`, are excluded from the automatic table to preserve the plan's historical-kana rule. The resulting table has 1,651 mappings and 67 excluded targets. `笔→筆` and `衟→道` are present and tested through HTTP and cold index/sequential plans. Original upstream SQL is parsed as data, never executed as downloaded code.

## Not yet acquired for publication

The [historical UniDic editions](unidic.md) supply the cross-dictionary search index and separate in-browser analysis files under CC BY-NC-SA 4.0.

No Kokusho DB book, OpenCHJ text, second-dictionary extracted sense or commercial dictionary is included in the public dataset. No source ID or API endpoint has been invented to fill these gaps.
