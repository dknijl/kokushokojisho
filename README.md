# 国書古辞書

PostgreSQL + PGroonga + PostgREST + Svelte/Vite implementation of [PLAN.md](PLAN.md).

The dictionary tables contain **618,925 published records**, including 285,077 [historical UniDic entries](docs/unidic.md), 95,811 [NINJAL WLSP thesaurus entries](docs/wlsp-import.md), 32,607 KRM entries from all ten Ruiju Myōgishō volumes, 39,409 NINJAL Genkai index entries (30,397 with linked meanings), and 7,504 public Iroha/Bunmei transcription records. These collections overlap with OCR-derived records. The repository also contains **5,532 OCR pages from 24 NDL volumes across seven dictionaries**. The [publication check through Genkai scan 141](docs/evidence/lx-publication-verified.json) traces 2,456 searchable entries and 2,906 original senses across four dictionaries to recorded LangExtract predictions and source images. NDL original sources have verified PDM statements. The KRM v1.2.7 transcription is separately attributed and distributed under CC BY-SA 4.0; see [KRM import and licensing](docs/krm-import.md). Records retain available headwords, historical readings, original definitions and exact source spans. This is a record count, not a verified count of distinct words or complete dictionary coverage. The [NINJAL index](docs/genkai-index.md) and [Iroha/Bunmei transcriptions](docs/jisho-goi-import.md) carry separate CC BY 4.0 attribution; absent definitions remain explicitly absent. 29,123 entries (24,745 distinct readings) have 34,804 source-grounded AI modern gloss drafts, with 12,566 forms supported by printed examples or conjugation tables. These remain explicitly uncorrected and unreviewed. All five volumes of the revised Dainihon dictionary have been reprocessed (110,014 entries); full headword recall is not verified. See the [page-by-page extraction audit](docs/dictionary-coverage.md). `/read` supports selected-word, cursor-position and whole-text dictionary lookup, with all meanings and their individual source quotes in the popup. See [current status](docs/reader-status.md), [API](docs/api.md), [SDK/widget integration](docs/integration.md) and [collection rights](docs/ocr-collection.md).

分類語彙表は標準の横断検索・読解に含まれます。「分類語彙表」に絞って「春」を検索すると、季節など3種類の意味分類を比較できます。[取り込み・出典と利用条件](docs/wlsp-import.md)。

歴史系 UniDic 12辞書（2026年12月版）の見出し語・読み・品詞・活用型・活用形を横断検索できます。「をかしき」で検索すると、原形「をかし」と活用形「連体形」を確認できます。「翻刻を読む」では本文をブラウザ内で解析できます。[導入方法と出典](docs/unidic.md)。

## Latest extraction receipts

The latest Genkai runs linked 27,478 entries and 32,722 original senses on scans 134–151, 153–286, 288–352, 354–403, 405–555. These totals include entries recovered by reviewing page breaks and splitting merged OCR records. Codex handled scans 135–151, 153–286, 288–352, 354–403, 405–555 through the interactive LangExtract provider. See the [facsimile review](docs/printed-layout.md#言海134コマ), [lookup checks on scan 555](docs/evidence/genkai-555-lookup.json) and [citations across scans 554 and 555](docs/evidence/genkai-554-555-lookup.json).

## Try 国書古辞書 on Ubuntu 26.04

Run `sudo ./example/ubunutu_setup.sh` from this checkout to install the [pre-indexed PostgreSQL 19 example](example/README.md) with PGroonga, PostgREST and the Svelte reader. It includes 21,912 entries across eight dictionaries and 1,002 OCR pages. Search for 春 to compare all eight. Use `./example/ubunutu_setup.sh --plan` to preview tuning without installing anything.

## Run locally

Requires Docker Engine, Docker Compose (plugin or standalone), Python 3.9+ for the host scripts, and Make. The frontend, SDK and browser tests use Node.js 26 in pinned containers. For local development outside Docker, run `nvm install` at the repository root to use the version in [`.nvmrc`](.nvmrc).

```sh
make setup
make up
```

By default, open **http://localhost:8080**. To serve on a specific host interface and port, set `BIND_HOST` and `PORT` in `.env` (for example, `BIND_HOST=192.168.0.200` and `PORT=9090`), then run `./scripts/compose up -d web`. Only Nginx is bound to the host; the default bind address is loopback. PostgreSQL and PostgREST are private to the Compose network. `make down` stops services and preserves the database. Do not use `down -v` unless you intend to remove the database.

`make setup` creates a private `.env` once, with independent random database credentials. It never replaces existing credentials. Do not commit `.env`, raw data, processed records or reviews.

## Ingest and review

The [LangExtract workflow](docs/langextract-implementation.md) provides resumable extraction, exact source validation, usage records and HTML inspection via `kokusho-dictionary lx`. It has profiles for Jirin, Genkai, three Iroha volumes and the 1937 Setsuyōshū witness. It excludes Iroha pages covered by the structured transcription. An idempotent `lx import` command stores exact evidence in canonical draft tables. `--publish` connects grounded records to search, reading support and the public API while preserving existing IDs and explanations. Genkai meanings are attached to existing NINJAL public IDs only when the head page, spelling, reading and part of speech match reciprocally. An explicitly inspected adjacent pair can also be linked by printed order when both distinct quotations, image regions and the complete index sequence agree. Unresolved conflicts remain held. The [independent evaluation commands](docs/langextract-evaluation.md) prepare source-only annotation templates and compare complete runs with human-confirmed annotations. Local model measurements and unreviewed image checks are available for [Iroha](docs/iroha-middle-3.md) and [Setsuyōshū](docs/setsuyo-101.md). See [printed spreads](docs/printed-layout.md) for Jirin and Genkai. Independent human evaluation is pending. Ruiju uses KRM directly. The NINJAL Genkai index and public Iroha/Bunmei transcriptions are imported and searchable.

Acquire the selected NDL editions and load their complete OCR (requires network access):

```sh
./scripts/compose build etl
./scripts/compose run --rm --entrypoint python etl scripts/collect_plan_sources.py
```

For one configured source, use `fetch --source ndl --id PID`, then `load-ocr --source ndl --id PID`. Reloading replaces that source atomically with stable page URLs; rights or completeness failures leave the previous source unchanged. Source assets remain immutable. `/ocr` searches OCR; `/search` searches dictionary entries, including labelled provisional data. `/sources` displays the per-volume rights list.

With the recorded user authorization in `data/editorial/publication-policy.json`, run `publish-provisional --source ndl --id PID` for the edition-scoped adapters in `structured.py`. The command validates every evidence span and atomically replaces that source's entries and lookup forms. It writes a content-addressed extraction under `data/processed/structured/`. To replay a retained source release, add `--artifact SHA256`; current rights and original OCR hashes are checked again. Parser failures are quarantined, not converted into invented entries. The older reviewed `publish` command switches the entire reviewed snapshot; use it only when deliberately replacing the provisional collection with a reviewed release.

The following is the separate workflow for reviewed senses:

```sh
./scripts/compose build etl
./scripts/compose run --rm etl discover --source ndl --title 言海
./scripts/compose run --rm etl fetch --source ndl --id 992954 --pages 71-100
./scripts/compose run --rm etl inspect --source ndl --id 992954
./scripts/compose run --rm etl extract --source ndl --id 992954 --parser genkai --pages 71-100
./scripts/compose run --rm etl validate --run RUN_ID
./scripts/compose run --rm etl review export --run RUN_ID --format jsonl > data/reviews/pending.jsonl
# A qualified reviewer compares the original images and edits the exported file.
./scripts/compose run --rm etl review import --file data/reviews/reviewed.jsonl
./scripts/compose run --rm etl publish --run RUN_ID --dry-run
./scripts/compose run --rm etl publish --run RUN_ID
./scripts/compose run --rm etl rollback --release RETAINED_RELEASE_HASH
```

Create `data/reviews` before redirecting the export. The CLI rejects pending reviews, mismatched OCR spans, stale revisions, missing modern explanations and incomplete boundaries. Publication additionally requires a human quality report tied to the acquired artifact. The process is described in [extraction evaluation](docs/extraction-evaluation.md).

## Verify

```sh
python3 scripts/verify.py --plan
make verify
python3 scripts/verify.py --live-data  # also exercise the acquired NDL corpus
python3 scripts/verify.py --status docs/evidence/verification.json
```

The declared software scope includes builds, ETL/API tests, real PostgreSQL/PGroonga/PostgREST tests, Chromium flows and dependency audit. Routine verification skips backups. Add `--check-restore` to explicitly test a temporary backup and restore. A clean checkout runs without downloaded sources. The LangExtract publication tests and their browser flows require the original NDL batches and NINJAL index. Use `--live-data` to require those inputs and the live OCR checks. Synthetic dictionary fixtures run only in a disposable database or explicit browser test routes. Verification does not certify OCR accuracy or performance SLOs.

```sh
python3 scripts/integration.py --benchmark  # isolated 100k and 1m synthetic rows
make backup
python3 scripts/restore_check.py
```

See [API](docs/api.md), [schema](docs/schema.md), [operations](docs/operations.md) and [design decisions](docs/decisions.md).

## License

[歴史系 UniDic](https://unidic.ninjal.ac.jp/license)（国立国語研究所「通時コーパス」プロジェクト・小木曽智信）および国書古辞書が横断検索・ブラウザ解析向けに抽出・再構成した辞書データは [CC BY-NC-SA 4.0（表示・非営利・継承）](https://creativecommons.org/licenses/by-nc-sa/4.0/deed.ja) で提供します。[版別の出典・加工内容](docs/unidic.md)。

The original 国書古辞書 code, including the frontend, SDK, widget, SQL and ETL tools, is available under the [MIT License](LICENSE). Copyright (c) 2026 Daichi Kuriki.

Dictionary data, including the [sample database](example/README.md#sample-and-credits), retains its source-specific terms. These include [PDM for the NDL materials](docs/ocr-collection.md), CC BY 4.0 for the transcriptions and index listed below, and [CC BY-SA 4.0 for KRM and its adaptations](docs/krm-import.md). The [WLSP data and its search adaptations](docs/wlsp-import.md) are under [CC BY-NC-SA 3.0](https://creativecommons.org/licenses/by-nc-sa/3.0/). The older Ubuntu sample predates WLSP. Third-party software retains its own licenses. The [NIJL variant mapping](vendor/kokusho-itaiji-search/LICENSE) has a separate MIT copyright notice.

言海は国立国語研究所の公開見出し索引 Ver.202510（CC BY 4.0）全39,409行も収録しています。2,080件を既存OCRへ直接照合し、555コマまでの画像照合と原文冒頭の照合を含め30,397件に語義が付きました。残る9,012件は「語義未照合」と明示しています。既存の現代語説明・活用形は保持しています。[取り込み・再実行・制約](docs/genkai-index.md)。

色葉字類抄1,260件・文明本節用集6,244件の公開翻刻（辞書語彙データベース、CC BY 4.0）も検索できます。節用集2,060項目は原辞書の注文付き。公開元の欠落2行は保留しています。これは公開部分の取り込みで、全巻の語義や現代語説明の完成ではありません。[出典・再実行・保留内容](docs/jisho-goi-import.md)。

和名類聚抄は[国立国語研究所の翻字本文](https://www2.ninjal.ac.jp/textdb_dataset/kwrs/)（古活字版、CC BY 4.0）全20巻・8,511行を収録しています。辞書を「和名類聚抄」に絞ると、注文中の「毛知都岐」からも「望月」を引けます。[収録範囲と再実行方法](docs/kwrs-import.md)。
