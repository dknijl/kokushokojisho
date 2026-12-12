# 国書古辞書 — PLAN.md

**策定日:** 2026-12-11  
**状態:** 実装中。実施内容・検証結果は `docs/reader-status.md` に記録。  
**対象:** 古典籍の語彙・語義・読み・用例を、典拠付きで検索・比較できる公開辞書。  
**技術構成:** PostgreSQL / PGroonga / PostgREST / Svelte + Vite

> Codex等の実装担当者へ：本書を実装仕様として使用すること。外部データの実在・利用条件・OCRの品質を確認してから取り込むこと。データ取得やテストの失敗を隠蔽せず、実測結果を記録する。サンプル語義を実資料由来の語義として公開してはならない。

## 1. 目的と完成条件

国書データベース等の古典籍を読む際、知らない語の意味を現代日本語で調べ、その根拠となる辞書項目・古典籍用例・原本画像へ移動できるサービスを構築する。

単なる古辞書OCRの横断検索に留めない。歴史的な辞書に記載された語義を構造化し、語形・読み・品詞・複数語義・時代・出典を扱う。歴史的辞書の語義と、現代の編纂者による説明を区別する。

### 1.1 必須機能（MVP）

2026-12-11追加: 翻刻の読解支援と外部連携をMVPへ繰り上げる。詳細契約は `ADDITIONAL_FEATURES.md`、実装APIは `docs/api.md` と `docs/openapi-v1.yaml` を参照。

- 翻刻テキストの貼り付け、選択語・カーソル位置からの辞書引き。
- 明示操作による文章全体の登録語抽出。重なる候補・同音異義語を保持し、語義は利用者が選ぶ。
- `lookup_word` / `lookup_at` / `lookup_batch` / `lookup_text`。原文のUnicodeコードポイント位置を返す。
- 根拠付きの基本活用形・歴史的仮名・異表記。高精度の形態素解析や文脈による語義確定は引き続き将来拡張。
- `/api/v1/`、匿名CORS、フレームワーク非依存SDK、Web Component、独立オリジンのHTML実例。
- 検索キーワードのハイライト。原文をHTMLとして解釈しない。

**公開方針の変更（同日、利用者が明示承認）:** NDLのPDM確認済み資料に限り、機械抽出・未校正の辞書項目とAIの現代語説明案を、状態と典拠を明示して暫定公開できる。人による審査済みとは表示しない。以下の人手審査・精度目標は「確認済み」への昇格条件として維持する。境界不明の抽出候補は公開せず、未作成の現代語説明を補完したように表示しない。

**構造化データの優先（同日、利用者の追加指定）:** 類聚名義抄は KRM v1.2.7（Zenodo 22164768、CC BY-SA 4.0）に固定し、TSVを直接取り込む。見出し・注記・和訓の原値とIDを保持し、作者・版・利用条件・変更内容を表示する。「人」F00001からNDL 2586891・6コマへ遷移できることを受入条件とする。NDL原本画像のPDMとは区別する。LangExtractは構造化データがない資料にのみ使用する。実装・操作は `docs/krm-import.md`、共通抽出基盤の状況は `docs/langextract-implementation.md` を参照。

- [ ] 見出し語、読み、異表記、現代語の語義を検索できる。
- [ ] PGroongaの `&@~` を用いたクエリ検索をPostgRESTのRPC経由で提供する。AND、OR、NOT、フレーズ等の対応構文を保つ。
- [ ] 国書DBの異体字SQLをPGroongaのNormalizerTableに組み込み、検索時に異体字を吸収する。
- [ ] 原綴・歴史的仮名遣いは保持し、現代仮名遣いは別の検索用語形として管理する。
- [ ] 同じ見出し語の複数語義、同音異義語、別辞書の説明を個別に表示する。
- [ ] 各公開語義に、出典辞書・版・巻・コマ（または確定可能な位置）・原文を紐付ける。
- [ ] 国書DBおよびNDLの原本資料へ遷移できる。利用可能なIIIFマニフェストを使って画像を参照する。
- [ ] OCR未修正・機械抽出・現代語化・人手確認済みを識別する。
- [ ] 新規資料の取り込み、修正、再抽出、公開差し替え、ロールバックを再現できる。

### 1.2 対象外（初期段階）

- 古典籍全点のOCR実行、全文翻訳、全文の手動翻刻。
- ユーザー登録、投稿型辞書編集、一般向けのLLMチャット。
- Elasticsearch、Solr、別の検索サーバー、別のWeb APIサーバー、ベクトルDB。
- 利用条件未確認の市販古語辞典や日本国語大辞典等の無断取り込み。
- 語義を根拠なしに生成し、自動公開する機能。

## 2. アーキテクチャ

```mermaid
flowchart TD
    A[NDL公開OCR・書誌・IIIF] --> E[取得・ETL CLI]
    B[国書DB公開資料・本文] --> E
    C[利用許諾済みの言語資源] --> E
    E --> R[原データ保存・SHA256・マニフェスト]
    E --> S[PostgreSQL staging]
    S --> V[辞書項目抽出・語義構造化・検証]
    V --> D[PostgreSQL dictionary]
    D --> P[公開用検索投影 published]
    I[国書異体字SQL] --> N[PGroonga NormalizerTable]
    N --> P
    P --> G[PostgREST api RPC]
    G --> F[Svelte + Vite]
    F --> IIIF[原本画像・IIIF Viewer]
```

| レイヤー | 採用技術 | 責務 |
|---|---|---|
| データベース | PostgreSQL | 書誌・語彙・語義・用例・典拠・審査・公開投影 |
| 検索 | PGroonga | N-gram全文検索、異体字対応、クエリ構文 |
| 公開API | PostgREST | 読み取り専用RPC、認可、JSONレスポンス |
| UI | Svelte / TypeScript / Vite | 静的SPA、検索・辞書詳細・原典参照 |
| ETL | Python CLI（提案） | HTTP取得、XML/JSON解析、辞書別抽出、LLM連携、DBロード |
| 配信 | Nginx | TLS、静的配信、同一オリジン `/api/` プロキシ、レート制限 |
| 原データ | 非公開ファイル領域 | 不変の取得結果、画像参照情報、処理ログ・ハッシュ |

フロントエンドとDBの間に独自バックエンドを挟まない。バッチCLIは公開HTTPサービスにしない。PostgreSQL / PGroonga / Groonga / PostgREST の互換性を実環境で確認し、検証済みのバージョンを固定する。PostgreSQL 18を第一候補とするが、利用環境の対応パッケージを確認して選定する。`pgroonga_condition()` を使うためPGroonga 3.1.6以上の対応版を必須とする。コンテナを用いる場合も `latest` タグを使わない。

## 3. データソースと権利管理

### 3.1 第一候補：近代の国語辞典（古語を含む）

現代語で古典を読む辞書の基礎には、古辞書そのものよりも、古典語義・用例を説明している近代の国語辞典を優先する。古辞書は語義の歴史的比較・追加典拠として扱う。

| 資料 | 確認状況・選定方針 |
|---|---|
| 言海（1889–1891） | NDL PID `992954`。第1–4冊、インターネット公開・PDMの書誌を確認。第一試験資料。 |
| 大日本国語辞典 | 初版系1915–1928の書誌あり。修訂版巻一 PID `1870620` はインターネット公開・PDMの書誌を確認。版を混同しない。複数巻を個別確認。 |
| 辞林（1907） | PID `863016`。書誌・オンライン閲覧案内を確認。利用条件・APIの適否を別途確認。 |
| 大言海 | 版・巻別に確認。例えば索引 PID `1902840` は館内限定公開の書誌であり、そのまま公開ETL対象にしてはならない。 |
| 類聚名義抄、色葉字類抄、下学集、節用集等 | 国書DB・NDLの公開資料を選定。語義・和訓・分類情報を歴史的証拠として扱う。現代語説明への転用には別途根拠が必要。 |

上記は取得候補であり、OCRの存在やAPI取得成功、抽出精度を保証するものではない。候補PIDへのAPI実アクセスは本計画策定時に成功確認できていない。実装初日に実データで確認し、不可なら別版・別機関の正規公開データへ切り替える。

### 3.2 NDL次世代デジタルライブラリー

ベースURL: `https://lab.ndl.go.jp/dl/api`

| 目的 | エンドポイント |
|---|---|
| 資料横断検索 | `GET /book/search?keyword=...&searchfield=metaonly` |
| 書誌 | `GET /book/{pid}` |
| OCR JSON・座標 | `GET /book/fulltext-json/{pid}` |
| OCR ZIP | `GET /book/fulltext/{pid}` |
| レイアウトXML ZIP | `GET /book/layouttext/{pid}` |
| コマ単位レイアウトXML | `GET /page/layout/{pid}_{page}` |

辞書の多段組、ルビ、見出し、本文を識別するため、利用可能なら構造化XMLを優先する。JSON・フラットテキストは補助とする。XMLも機械推定であり読み順は誤り得る。座標の基準、コマ番号とIIIF canvasの対応は実物で検証する。

```bash
mkdir -p data/raw/ndl/992954
curl --fail --show-error --location --max-time 60 \
  'https://lab.ndl.go.jp/dl/api/book/992954' \
  -o data/raw/ndl/992954/metadata.json
# メタデータ・利用条件・対象資料を確認してから実行する
curl --fail --show-error --location --max-time 300 \
  'https://lab.ndl.go.jp/dl/api/book/fulltext-json/992954' \
  -o data/raw/ndl/992954/fulltext.json
```

API利用条件は公式説明を確認する。次世代デジタルライブラリーの対象データはPDMとされるが、加工した旨の表示と自由に二次利用可能である旨の保持が求められる。営利目的かつ継続的なAPI利用は無申請利用の例外。障害者向けデータ送信サービスを本公開ETLの取得手段にしない。利用資格制限やアクセス制限を回避しない。

### 3.3 国書DBとの連携

- 資料単位の利用条件を確認する。PDM / CC / Rights Statements を区別し、収録元の条件を引き継ぐ。
- 国書DBの実在する書誌ID・資料ID・URL・公開されているIIIF manifestを保存する。NDL PIDとは別の名前空間で管理する。
- 書誌・本文・画像の提供方法は利用可能な公式仕様・公開ファイルを確認する。未確認のAPIパスを作り上げない。
- MVPでは資料詳細への外部リンクを必須にし、同一資料の公開本文やIIIF画像を取得できる場合のみ追加連携する。
- 国書DBの全資料を一括転載・再配布できるとは仮定しない。画像権利・本文権利・メタデータ権利を別々に管理する。
- 将来の連携は、国書DBの本文選択位置から本サービスの検索URLに遷移できる仕組みを優先する。

### 3.4 言語資源（第2段階）

- 古文用UniDic：見出し語・読み・品詞・活用候補。語義辞書ではない。対象版のライセンス確認が必要（非営利・継承条件を含む版が存在）。無条件で組み込まない。
- OpenCHJ：公開されている作品ごとの本文・形態論情報・ライセンスを確認して、用例や語形を補強する。国語研の別サービスの全コーパスを自由に再配布できるとみなさない。
- 古典対照分類語彙表等：意味分類の補助候補。配布形態・権利・取得方法の確認が終わるまで必須依存にしない。
- 既存語彙資源を取り込む場合も出典・版・ライセンス・変換規則を記録する。

### 3.5 ソースマニフェスト

`data/sources.yml` に1資料（版・巻）単位で次の情報を持つ。`approved` でない資料は公開投影へ進めない。

```yaml
sources:
  - provider: ndl
    external_id: '992954'
    title: 言海
    edition_label: 第1-4冊
    publication_year_from: 1889
    publication_year_to: 1891
    catalog_url: https://ndlsearch.ndl.go.jp/books/R100000039-I992954
    source_url: https://dl.ndl.go.jp/pid/992954
    iiif_manifest_url: https://dl.ndl.go.jp/api/iiif/992954/manifest.json
    rights: PDM
    rights_url: https://lab.ndl.go.jp/service/tsugidigi/
    rights_status: pending_review
    acquisition_status: untested
```

利用条件の確認日時・確認者・根拠URL・許可範囲（表示/加工/再配布）を別途保持する。取得ファイルのSHA-256、ETag/Last-Modified（存在時）、取得時刻、取得URL、ライセンススナップショットを記録する。

## 4. データモデル

### 4.1 スキーマ分離

| スキーマ | 用途 |
|---|---|
| `ingest` | 取得履歴、ソースマニフェスト、OCRページ、構造化候補、審査キュー |
| `dict` | 正規化された辞書の正本、語義・典拠・用例・変更履歴 |
| `published` | 公開可能なデータだけを含む検索用投影（実テーブル） |
| `api` | PostgRESTで公開する読み取り専用RPCのみ |
| `public` | PGroonga拡張（この配置を採用する場合）。一般ロールのCREATEを禁止 |

PostgRESTの公開スキーマは `api` のみ。未確認OCR、内部メモ、APIキー、審査ログは公開しない。

### 4.2 テーブル概要

| テーブル | 主な属性と役割 |
|---|---|
| `ingest.source_assets` | provider / external_id / edition / URL / rights / SHA-256 /取得時刻 |
| `ingest.pages` | asset_id / provider_page_key / seq / raw_text / layout_json / image_width / image_height / canvas_id |
| `ingest.extraction_runs` | asset hash / parser version / model ID / prompt hash / schema version / 状態・エラー |
| `ingest.candidates` | ページ範囲 / JSON候補 / 根拠span / confidence / review status |
| `dict.works` | 資料作品の統合ID、書名、著者等 |
| `dict.editions` | work_id / 版・巻 / 成立年範囲・刊行年範囲 / provider ID / rights / URL |
| `dict.lexemes` | 安定したID / 主見出し語 / 読み / 品詞 / 同音異義語識別 / 語彙状態 |
| `dict.forms` | lexeme_id / form_original / form_nfc / form_type（見出し・異表記・歴史的仮名・現代仮名・活用など）/ 出典 |
| `dict.source_entries` | edition_id / source entry key / 原見出し・原読み / 原文 / ページ範囲 / OCR状態 |
| `dict.source_senses` | source_entry_id / 原辞書内の語義番号 / 原語義 / 品詞 / 根拠span |
| `dict.senses` | lexeme_id / 現代語説明 / 語義順 / 用法・時代範囲 / 審査状態 / version |
| `dict.sense_evidence` | sense_id / source_sense_id / 関係（支持・異説・部分的根拠）/ 対応箇所 |
| `dict.citations` | edition_id / page_id / span / bbox / canvas / source URL / rights / 文字列ハッシュ |
| `dict.examples` | lexeme_id / sense_id（未判定ならNULL）/ 引用 / 左右文脈 / citation_id / 時代 / review status |
| `dict.revisions` | entity type / entity id / old/new version / change reason / editor / date |
| `published.entry_documents` | lexemeごとに1検索行。公開語義・語形を集約した検索用テキストと表示用フィールド |
| `published.entry_details` | lexeme ID / 公開語義・出典・語形を含む詳細JSON |
| `published.example_documents` | 公開用例ごとに1検索行。語彙ID・作品・年代・出典・検索テキスト |
| `published.release_info` | dataset version /公開日時 / ソース一覧 / スキーマバージョン / 件数 |

### 4.3 正規化・整合性の規則

- 作品・版・巻・ページ・辞書項目・語義の粒度を区別する。刊行年と語の使用時代を混同しない。
- 同じ辞書の別版は別データ。読みや表記が同じでも品詞・語義・語源が異なれば別lexemeの可能性がある。
- `source_entries` → `source_senses` → `sense_evidence` → `senses` の関係を保ち、複数の資料に由来する説明を出典なしに結合しない。
- 主キーは bigint identity を基本とし、外部API・URL上は十進文字列として扱う（JavaScriptの安全整数問題を回避）。正本IDを再取り込みで再採番しない。
- ソース識別は `(provider, external_id)` に版・巻の識別を加えて一意にする。項目は永続的な資料内キー＋修訂マッピングを使う。OCR本文ハッシュのみを主キーにしない。
- 原文と検索用正規化文字列は別フィールド。原文を上書きしない。NFKCによる互換文字・異体字の消失を表示データに伝播させない。
- 対象年不明はNULL。推定年代を確定値として扱わない。日付範囲の下限・上限と確度を保持する。
- 公開済み語義には検証済み `sense_evidence` が1件以上必要。孤立レコード、未許諾典拠、削除済み資料へのリンクは公開前検査で検出する。
- 原本の座標は元画像上の値と座標系を保持する。表示用画像の拡大縮小と別に扱う。引用の文字位置はコードポイント基準等、規約を明記する。

## 5. OCR取り込み・辞書構造化

### 5.1 ETL CLIの契約

以下は実装すべきCLI名の提案。取得→解析→抽出→検証→公開を分離し、処理を再実行可能にする。

```bash
make db-migrate
python -m kokusho_etl discover --source ndl --title '言海'
python -m kokusho_etl fetch --source ndl --id 992954
python -m kokusho_etl inspect --source ndl --id 992954
python -m kokusho_etl extract --source ndl --id 992954 --parser genkai --pages <range>
python -m kokusho_etl validate --run <run-id>
python -m kokusho_etl review export --run <run-id> --format jsonl
python -m kokusho_etl review import --file <reviewed.jsonl>
python -m kokusho_etl publish --run <run-id> --dry-run
python -m kokusho_etl publish --run <run-id>
```

- 通信はデフォルト同時実行1・控えめな取得間隔とする（公式制限があれば優先）。`429` / `5xx` はRetry-Afterと上限付きバックオフ、`403` / `404` は理由を保存して停止。無限再試行禁止。
- ダウンロードは一時ファイルから検証後atomic rename。圧縮爆弾・zip slip・サイズ上限・不正XML/XXE・任意URLへのアクセスを防止する。
- 生データと抽出物は不変に保存。バッチID・パーサー版・実行引数・ハッシュによる再開と重複防止を行う。
- 大量ロードは `COPY` を使ったstaging投入を優先。失敗時に部分公開しない。
- 外部データを命令として解釈しない。LLMにシェル、DB書き込み、任意URL取得権限を渡さない。

### 5.2 辞書ごとのパーサー

単純な1行1語方式を禁止する。縦書きの多段組、字下げ、ルビ、割注、見出し記号、語義番号、改ページでの項目継続を扱う。

1. OCRレイアウトの領域と読み順を実画像で確認する。
2. 版・巻ごとの見出し開始条件、項目終了条件、継続条件を設定する。
3. ページ末尾の未完項目を次ページへ繰り越す。原ページ境界は保存する。
4. 原文span、座標、出典を確定し、項目境界の候補を作る。
5. 語義番号・読み・品詞・用例を規則ベースで分離する。
6. 規則で処理できない箇所のみLLMによる構造化候補を作る。
7. 低品質ページ・未解決の境界・出典不一致を審査キューへ回す。

辞書単位で抽出仕様とgolden fixtureを管理する。1冊に最適化した正規表現を別の辞書に無条件で適用しない。

### 5.3 LLMの利用範囲

LLMは必要に応じてOCR項目の構造化、原文語義の現代語化、語義対応候補の生成に利用する。公開検索時のLLM依存はMVPでは持たない。モデルは交換可能なCLIアダプターとし、外部送信が許可されないデータは送信しない。機械処理が困難な原文は「判読困難」として残す。

構造化候補の例（架空の形式サンプル。実辞書データではない）:

```json
{
  "schema_version": 1,
  "source_entry_key": "example-only",
  "headword_original": "見出し語の原表記",
  "reading_original": null,
  "senses": [
    {
      "source_label": "一",
      "definition_original": "入力に存在する原語義",
      "definition_modern_draft": "原語義を説明する現代日本語案",
      "evidence": [{"page_key": "fixture-page", "start": 0, "end": 12}],
      "uncertain": true
    }
  ],
  "requires_review": true
}
```

JSON Schemaで検証。引用文字列・span・ページの存在は機械的に突合する。原文にない語源、初出年代、作品名、読みを補完しない。原文の修正案は原OCRと差分保存する。LLMの自己申告confidenceだけでは公開判定しない。

### 5.4 語義の統合

- 初期は原辞書の各項目と語義を忠実に取り込み、複数辞書の記述を並べて表示する方式から始める。
- 語形・品詞・説明の類似に基づく統合候補を作るが、機械的に同一語義と断定しない。
- 現代語説明は、原語義と区別して `draft` → `approved` へ昇格させる。レビュー未完了の説明を公開する場合は明示的な別モードとし、既定の検索対象にしない。
- 用例の語義への帰属が不明なら `sense_id = NULL`。見出し語の文字列一致だけで語義を確定しない。

## 6. PGroonga検索実装（必須）

### 6.1 国書DBの異体字マッピングを導入

公式リポジトリ: https://github.com/kokubunken/kokusho-itaiji-search

SQL: https://github.com/kokubunken/kokusho-itaiji-search/blob/main/kokusho_itaiji.sql

MITライセンスと出典を保持する。取得コミットSHA・SQLのSHA-256を固定し、`vendor/kokusho-itaiji-search/` に原典SQL・LICENSE・取得情報を保存する。実行前にSQLを確認する。公開SQLは `synonyms` へのINSERTを含むため、先にテーブル・インデックスを作成する。後続の検索インデックスはマッピングを投入してから作成する。

以下はDDLの基準例（本番マイグレーションで対象版の互換性を検証する）。

```sql
CREATE EXTENSION IF NOT EXISTS pgroonga WITH SCHEMA public;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
CREATE SCHEMA IF NOT EXISTS published;
CREATE SCHEMA IF NOT EXISTS api;

CREATE TABLE public.synonyms (
    target text PRIMARY KEY,
    normalized text NOT NULL
);

CREATE INDEX pgroonga_synonyms_index ON public.synonyms
    USING pgroonga (target pgroonga_text_term_search_ops_v2)
    INCLUDE (normalized);
```

`kokusho_itaiji.sql` は重複キーや競合マッピングを事前検査し、必要なら隔離したstaging表へ読み込んでから確定ルールで投入する。無条件に `ON CONFLICT DO NOTHING` で異なる変換を隠さない。NormalizerTableの参照先はスキーマ修飾する。

### 6.2 公開検索テーブルとインデックス

検索単位はMVPでは1見出し語（lexeme）とする。複数語義にまたがるAND条件の一致を許容する仕様であることを明示する。個別語義内検索は将来、語義単位投影を追加して区別する。

```sql
CREATE TABLE published.entry_documents (
    lexeme_id bigint PRIMARY KEY,
    headword text NOT NULL,
    reading text,
    part_of_speech text,
    forms text[] NOT NULL DEFAULT '{}',
    summary text NOT NULL,
    search_text text NOT NULL,
    sort_key text NOT NULL,
    source_count integer NOT NULL CHECK (source_count >= 1)
);

-- search_textは公開可能な見出し語・読み・異表記・原語義・現代語説明を
-- ETL/公開処理で組み立てた永続カラムとする。
-- 検索のたびにJOINや文字列集約、ビュー内演算を行わない。
CREATE INDEX entry_documents_pgroonga_idx
    ON published.entry_documents
    USING pgroonga (search_text pgroonga_text_full_text_search_ops_v2)
    WITH (
      tokenizer = 'TokenBigram',
      normalizers = '
        NormalizerNFKC150,
        NormalizerTable(
          "normalized", "${table:public.pgroonga_synonyms_index}.normalized",
          "target", "target"
        )'
    );

CREATE INDEX entry_documents_headword_idx
    ON published.entry_documents (headword);
CREATE INDEX entry_documents_sort_idx
    ON published.entry_documents (sort_key, lexeme_id);
```

- PGroongaの実パッケージでNormalizerNFKC150とNormalizerTableの対応を確認する。動作しない組合せを黙って別検索方式へ置き換えない。
- 古典籍には既存の現代語形態素辞書では解析しきれない語がある。全文検索はN-gramを基本とし、MeCab等の解析を必須にしない。
- 異体字の正規化は検索インデックス上で行い、正規化前の見出しや引用を表示する。
- 歴史的仮名遣いは異体字とは別問題であり、語彙ごとの根拠ある語形を追加する。一律に `ゐ→い` 等を同義語変換して同音異義語を統合しない。
- 字形を変換しただけで語義を同一と判定しない。
- `TokenBigram` の単字、空白、踊り字、IVS、結合濁点、補助漢字の挙動を実測する。必要ならトークナイザー設定を調整する。精度比較を残す。
- 文字正規化やマッピング更新時は影響するすべてのPGroongaインデックスを再構築し、公開前後の検索結果の差分を検証する。

### 6.3 `&@~` の検索RPC（必須API）

**PostgRESTは `&@~` に渡すGroongaクエリをJSONの文字列として受け取る。SQL演算子はサーバー側で固定する。クライアントからSQL文、カラム名、任意の演算子を受け取らない。**

MVPのRPC名は `api.search_entries` とする。既定はGroongaクエリモード（`query`）。Svelteの通常検索は誤入力防止のため `literal` を明示指定し、詳細検索で `query` を選択する。

| 引数 | 型 | 既定値・制約 |
|---|---|---|
| `q` | text | 必須、1–512文字（UTF-8バイト上限も設定） |
| `query_mode` | text | `query`（生クエリ） / `literal`（特殊文字をエスケープ） |
| `page_size` | integer | 50、1–100 |
| `page_offset` | integer | 0、0–5000（深いページは後日カーソル方式） |

`pgroonga_condition` に固定の `schema_name` / `index_name` を渡す。インデックス検索と逐次検索でカスタムノーマライザーを共有させるためであり、インデックス使用を強制するものではない。次は実装の出発点であり、実DBでマイグレーション・権限・検索構文テストを通過させること。

```sql
CREATE OR REPLACE FUNCTION api.search_entries(
    q text,
    query_mode text DEFAULT 'query',
    page_size integer DEFAULT 50,
    page_offset integer DEFAULT 0
)
RETURNS TABLE (
    id text,
    headword text,
    reading text,
    part_of_speech text,
    summary text,
    source_count integer,
    exact_rank integer,
    score double precision
)
LANGUAGE plpgsql
STABLE
SECURITY INVOKER
SET search_path = pg_catalog, public
AS $$
DECLARE
    v_query text;
BEGIN
    IF q IS NULL OR btrim(q) = '' OR char_length(q) > 512
       OR octet_length(q) > 2048 THEN
        RAISE EXCEPTION USING ERRCODE = '22023', MESSAGE = 'invalid query';
    END IF;
    IF query_mode IS NULL OR query_mode NOT IN ('query', 'literal') THEN
        RAISE EXCEPTION USING ERRCODE = '22023', MESSAGE = 'invalid query_mode';
    END IF;
    IF page_size IS NULL OR page_size NOT BETWEEN 1 AND 100
       OR page_offset IS NULL OR page_offset NOT BETWEEN 0 AND 5000 THEN
        RAISE EXCEPTION USING ERRCODE = '22023', MESSAGE = 'invalid pagination';
    END IF;

    v_query := CASE query_mode
        WHEN 'literal' THEN public.pgroonga_query_escape(btrim(q))
        ELSE q
    END;

    RETURN QUERY
    SELECT d.lexeme_id::text,
           d.headword,
           d.reading,
           d.part_of_speech,
           d.summary,
           d.source_count,
           CASE
             WHEN d.headword = q THEN 2
             WHEN d.reading = q OR q = ANY(d.forms) THEN 1
             ELSE 0
           END AS exact_rank,
           public.pgroonga_score(d.tableoid, d.ctid) AS score
      FROM published.entry_documents AS d
     WHERE d.search_text OPERATOR(public.&@~)
           public.pgroonga_condition(
               v_query,
               schema_name => 'published',
               index_name => 'entry_documents_pgroonga_idx'
           )
     ORDER BY exact_rank DESC, score DESC, d.sort_key COLLATE "C", d.lexeme_id
     LIMIT page_size + 1 OFFSET page_offset;
END;
$$;
```

実装注意事項:

- `query` モードはPGroongaの検索クエリを保つ。Svelteや独自パーサーでAND/ORをSQLへ変換しない。`pgroonga_query_escape` を全モードに適用して構文を壊さない。
- `literal` モードの空白・引用符・ハイフン・括弧の挙動を実測し、複数語をANDとして扱うか単一フレーズとして扱うかUI仕様に反映する。完全一致は別の意味である。
- SQLインジェクション防止は固定SQLと型付き引数で行う。`pgroonga_command`、Groongaスクリプト構文 `&\``、任意SQLを公開しない。
- 対応するGroongaクエリ構文と異常入力の扱いを固定バージョンで確認する。公開APIとして許容する構文を明記する。高負荷のディレクティブ等は検証のうえ必要に応じて拒否する。
- クエリ長・演算子数・入れ子深さ・リクエストサイズ・DBタイムアウト・レート制限を組み合わせる。複雑度制限は有効な引用符内の文字を壊さない実装とし、無効な構文は4xxにする。PGroonga内部エラーを一律にクエリ誤りとみなさない。
- exact_rankは原表記・登録語形の完全一致用。異体字検索のヒット判定とは独立。必要なら出典のある正規化語形投影によって順位を改善する。
- `pgroonga_score(tableoid, ctid)` はインデックス未使用時に0となる。スコアを学術的な確信度と呼ばない。ランキングの変動を実測する。ページングは同一公開版・同一クエリを前提とし、同点は固定順。将来はスコアに依存しないカーソルまたは結果スナップショット方式を設計する。
- `LIMIT + 1` の1行は次ページ有無の判定用。UIは最大page_size行のみ表示する。PostgRESTの最大行数は最低101行を許容する。既定で全件COUNTを行わない。
- 例示SQLは最終実装前に `EXPLAIN (ANALYZE, BUFFERS)` で確認する。小さい表に対する逐次走査は正当な計画であり、`enable_seqscan=off` を本番設定にしない。

### 6.4 HTTP APIの利用例

Nginxで `/api/` をPostgRESTのルートへプロキシする構成。

```bash
# 通常の古語検索
curl -sS -X POST 'http://localhost:8080/api/rpc/search_entries' \
  -H 'Content-Type: application/json' \
  -d '{"q":"あはれ","query_mode":"literal","page_size":50,"page_offset":0}'

# PGroongaのGroongaクエリ構文をそのまま渡す
curl -sS -X POST 'http://localhost:8080/api/rpc/search_entries' \
  -H 'Content-Type: application/json' \
  -d '{"q":"あはれ OR あわれ","query_mode":"query","page_size":50}'

# AND検索
curl -sS -X POST 'http://localhost:8080/api/rpc/search_entries' \
  -H 'Content-Type: application/json' \
  -d '{"q":"あはれ 感動","query_mode":"query"}'
```

APIレスポンスは行配列。`id` は文字列、`score` は数値。空結果はHTTP 200 + `[]`。検索構文エラー・入力制約違反は適切な4xx、タイムアウト・過負荷は区別する。DBエラー詳細をそのまま画面に表示しない。

### 6.5 その他のRPC

| RPC | 機能 |
|---|---|
| `search_entries(q, query_mode, page_size, page_offset)` | 必須。`&@~` で見出し・語形・語義を全文検索 |
| `get_entry(entry_id text)` | 公開済み見出し語・語義・原辞書引用・典拠を取得 |
| `search_examples(q, query_mode, page_size, page_offset, entry_id DEFAULT NULL)` | 用例投影を独立したPGroongaインデックスで `&@~` 検索 |
| `get_sources()` | 採用した辞書・版・権利・取得/公開情報 |
| `get_release_info()` | 公開データのバージョン・件数・更新日時 |

関数名のオーバーロードは避ける。すべて型・エラー・返却形式を `docs/api.md` に明記する。書誌や時代による絞り込みは用例・語義単位の意味を明確化したうえで追加する。一般利用者向けの入力補完は別RPCで実装可能だがMVP必須としない。

## 7. PostgREST・セキュリティ

### 7.1 ロール・権限

- `kokusho_owner`：NOLOGIN、オブジェクト所有。マイグレーション専用権限と分離。
- `kokusho_etl`：バッチのみ。必要な書き込み権限に限定。
- `kokusho_publisher`：公開用投影を更新する非公開バッチロール。
- `kokusho_authenticator`：LOGIN、PostgREST接続専用。非SUPERUSER、非CREATEROLE、非BYPASSRLS。`kokusho_anon` のみに切替可能。
- `kokusho_anon`：NOLOGIN、`api`の指定RPCと公開投影のSELECT権限のみ。

```sql
REVOKE ALL ON SCHEMA ingest, dict FROM PUBLIC;
REVOKE ALL ON SCHEMA api, published FROM PUBLIC;
REVOKE EXECUTE ON ALL FUNCTIONS IN SCHEMA api FROM PUBLIC;
-- api関数所有ロールについて新規作成時の既定EXECUTEも取り消す
ALTER DEFAULT PRIVILEGES FOR ROLE kokusho_owner IN SCHEMA api
    REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC;

GRANT USAGE ON SCHEMA api, published, public TO kokusho_anon;
GRANT SELECT ON published.entry_documents TO kokusho_anon;
GRANT EXECUTE ON FUNCTION api.search_entries(text,text,integer,integer)
    TO kokusho_anon;
GRANT kokusho_anon TO kokusho_authenticator;
```

他のRPC・公開投影についても個別にGRANTする。公開RPCは原則 `SECURITY INVOKER`。`SECURITY DEFINER` が必要な設計に変更する場合は、専用NOLOGIN所有者・固定search_path・最小権限・権限回帰試験を必須とする。DB権限のDDLは全ロール作成・所有権確定の後に適用する。

### 7.2 PostgREST設定

```ini
# postgrest.conf（実際の接続文字列は環境変数等から注入）
db-schemas = "api"
db-anon-role = "kokusho_anon"
db-max-rows = 101
db-pool = 10
server-host = "127.0.0.1"
server-port = 3000
```

コンテナ間接続の場合はバインド先を内部ネットワークに変更し、外部ポート公開はしない。ロール変更後のトランザクション設定でstatement_timeoutが実際に適用されていることを統合テストで確認する（採用PostgREST版の設定方式に従う）。初期目標は検索SQL 2秒以内のタイムアウト。ロールの設定だけで有効になったと仮定しない。

マイグレーション後にスキーマキャッシュを再読み込みする。

```sql
NOTIFY pgrst, 'reload schema';
```

### 7.3 公開ゲートウェイ

NginxでSvelte静的ファイルを配信し、APIを同一オリジンに置く。HTTPS、CSP、アクセス制限、レート制限、リクエストボディ上限、接続タイムアウトを設定。公開APIは許可したGET/HEAD/POST等のみ。POSTは読み取りRPCに限定し、API以外のDB接続をインターネットへ露出させない。

検索結果・OCR・LLM生成文は通常のテキストとして描画する。Svelteの `{@html}` に直接渡さない。外部画像・リンクは許可されたHTTPSスキーム/出典の検証を行う。XMLの外部エンティティや画像リゾルバのSSRFを防止する。

検索クエリの保存は必要最小限にし、個人情報を含む入力の長期保存を避ける。アプリのアクセスログ・SQLパラメータログ・LLMログの公開範囲を確認する。

## 8. Svelteフロントエンド

Svelte + TypeScript + Vite のSPA。SSRやNodeサーバーは必須としない。URLに検索状態を保持し、検索結果の共有とブラウザの戻る操作を可能にする。

### 8.1 画面

| URL（案） | 内容 |
|---|---|
| `/` | 検索フォーム、検索構文の説明、収録辞書・更新情報 |
| `/search?q=...&mode=literal` | 見出し語・読み・品詞・語義摘要・典拠数・ページング |
| `/entry/:id` | 各語義、原辞書記述の並列表示、異表記・読み・出典・用例 |
| `/sources` | 辞書一覧、版・利用条件、採録範囲、公開件数、既知の品質問題 |
| `/about` | 作成方針、加工表示、AI利用、引用方法、ライセンス |

検索結果で原表記と入力語の違いを示す。異体字検索でヒットしても、元の見出しを現代字に置き換えない。出典のある表示・現代語化・機械判読を視覚的に区別する。

詳細画面の表示順は、見出しと読み → 現代語の語義 → 語義ごとの原文典拠 → 用例 → 異表記・活用 → 資料画像へのリンク。出典が1件でも失われた場合に、語義だけを確定情報として残さない。

### 8.2 APIクライアント例

```ts
export type SearchResult = {
  id: string;
  headword: string;
  reading: string | null;
  part_of_speech: string | null;
  summary: string;
  source_count: number;
  exact_rank: number;
  score: number;
};

export async function searchEntries(
  q: string,
  mode: 'literal' | 'query' = 'literal',
  page = 0,
  signal?: AbortSignal,
) {
  const pageSize = 50;
  const response = await fetch('/api/rpc/search_entries', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      q,
      query_mode: mode,
      page_size: pageSize,
      page_offset: page * pageSize,
    }),
    signal,
  });
  if (!response.ok) throw new Error(`Search failed (${response.status})`);
  const rows: SearchResult[] = await response.json();
  // 実装では実行時スキーマ検証とエラー種別別の表示を追加する。
  return { rows: rows.slice(0, pageSize), hasMore: rows.length > pageSize };
}
```

- IME変換中（compositionstart/end）の中途検索を避ける。
- 入力補完を追加する場合はdebounceとAbortControllerで古い検索を中止。レスポンスの逆順到着を防ぐ。通常検索は明示送信を既定とする。
- 空結果、無効な検索構文、通信失敗、過負荷、タイムアウトをそれぞれ表示する。失敗時に空結果として処理しない。
- `hasMore` を用いる。APIで毎回全件COUNTしない。オフセット上限では絞り込みを促す。
- 原本参照はまず外部リンクを実装し、実資料でcanvas対応を確認してからOpenSeadragon等のIIIFビューアを追加する。IIIF Presentation 2/3の違い、CORS、画像領域、権利表示に対応する。
- OCR文字列に対応する画像領域が不明ならコマ全体を表示し、誤った位置を示さない。
- キーボード操作、スクリーンリーダー、十分なコントラスト、スマートフォンと縦書き原文の表示を考慮する。

## 9. 公開・更新・運用

正本と公開検索投影を分離する。ETL失敗やレビュー途中のデータを公開しない。

1. `draft` データをstaging・正本へ書き込む。
2. 権利・出典・語義の検証済みデータだけで公開候補を生成する。
3. 新旧の公開件数・ソース・語義・異体字検索結果を比較し、差分を記録する。
4. 公開テーブルと詳細・用例・release_infoをトランザクションで一貫更新する。小規模時は同一テーブルの差分更新を優先し、テーブルのDROP/RENAMEを安易に行わない。
5. 大規模なインデックス再構築が必要になったら、別の投影・インデックスを用意して検証し、切替方式（RPCの参照先、ロック、権限、PostgRESTキャッシュ、旧版保持）を設計してから切り替える。
6. 問題があれば直前の公開版を復元する。公開版に対応する原データと変換コードは保存する。

PostgreSQLバックアップ、PGroongaの復旧・WAL・レプリケーション仕様を採用版で確認する。バックアップからの復元とインデックス再構築の手順を検証する。原データを再取得できる保証がないため、許可された範囲で取得済み素材をバックアップする。運用メトリクスはAPI応答時間、タイムアウト、DB接続数、インデックスサイズ、ETL失敗、公開語義数、未審査数を中心にする。

## 10. 品質評価・受け入れ条件

### 10.1 データ品質（MVP公開ゲート）

数値は現時点での計画目標であり実測値ではない。まず辞書1種の異なる紙面構造・ページ境界を含む30コマ以上からgold setを作成する。可能なら独立した2人の確認を行い、不一致は裁定する。

| 項目 | 暫定目標 |
|---|---|
| 項目境界 | gold setでprecision/recallそれぞれ95%以上。ページまたぎも含む |
| 見出し語正確性 | gold setの採録項目で98%以上（原本転写との比較） |
| 語義の対応・現代語化 | 200語義以上の審査サンプルで原語義との整合を評価。重大な誤解釈があれば修正して再検証 |
| 公開語義の典拠付与 | 100%。存在・参照整合性を全件検証 |
| 未許諾資料の公開 | 0件 |
| 架空典拠・根拠なき初出主張 | 0件（発見時公開停止・修正） |
| OCRの誤り | 代表ページのCERを測定・記録。辞書項目・語義に与える影響も別評価 |

目標に届かなければ品質表示を強めるだけで解決したとせず、採録範囲縮小・追加審査・パーサー改善・別資料選定を行う。公開版の収録範囲と検証済み件数を明示する。

### 10.2 PGroonga・APIの回帰テスト

実際のPostgreSQL + PGroonga + PostgRESTで実施する。テスト用の模擬全文検索を本番の代替にしない。

| ケース | 期待結果 |
|---|---|
| `筆道` / `笔衟` | 国書DBの公式サンプル相当の異体字マッチが同一集合になる |
| `あはれ` / `あわれ` | 登録済み語形・典拠に基づいて検索できる。未登録の異語は統合しない |
| `A B` / `A OR B` / `A -B` | 既知fixtureに対してAND/OR/NOTが意図した集合になる |
| 引用符付きフレーズ・括弧 | 採用版Groonga構文に合致する。対応外は仕様に明記 |
| `query` と `literal` | クエリモードのみ演算子が解釈され、通常モードは入力を安全に扱う |
| 1文字・変体仮名・IVS・結合文字 | ヒットと非ヒットの仕様を決め、原表記は保たれる |
| 空文字、巨大クエリ、不正構文、NULL、負のoffset | 適切な4xxまたは規定のエラー。無制限検索にならない |
| SQL断片やGroongaスクリプト風入力 | SQL実行・任意コマンド実行・非公開レコード取得が起きない |
| 同一クエリのindex/seq scan | 異体字を含めヒットID集合が一致する。スコア差は別途記録 |
| 公開RPCの権限 | `kokusho_anon` が許可RPCのみ実行できる。非公開テーブルと書き込みにアクセス不可 |
| ページング | 51行取得時に50行表示し次ページを提示。0/50/51/100/101行境界を確認 |
| 再投入・再公開 | 同じ入力を再実行しても重複・ID変更・未審査データの公開がない |
| 外部データ障害 | 再開可能で、正常データの公開を破壊しない |

### 10.3 性能

初期の暫定SLO：10万見出し語規模、ウォーム状態、代表検索（1〜数語、同時10接続）で検索APIのp95 200ms以内を目標とする。測定機材・PostgreSQL設定・Groonga設定・データ量・実クエリを記録する。100万件相当の合成データで将来の余裕を確認するが、合成データの精度を辞書品質評価に混ぜない。

- SQL単体とHTTP経由の時間を分離して測定する。
- コールド/ウォーム、頻出語/稀少語、異体字、OR、広い検索、深いoffset、同時実行を比較する。
- `EXPLAIN (ANALYZE, BUFFERS)` とPGroongaのログでボトルネックを特定する。
- 不必要な全件COUNT、N+1、検索時のJSON全量集約、非選択的な無制限クエリを避ける。
- インデックス容量、DB更新時間、辞書再構築時間も記録する。
- ベンチマークが目標未達の場合は実測値を報告し、測定条件を変えて成功したように扱わない。

## 11. リポジトリ構成（案）

```text
kokusho-kojisho/
├── PLAN.md
├── README.md
├── Makefile
├── compose.yml                 # 開発用。検証済みバージョン固定
├── db/
│   ├── migrations/
│   ├── seeds/                  # テスト専用データを本番と区別
│   ├── tests/
│   └── benchmarks/
├── config/
│   ├── postgrest.conf
│   └── nginx.conf
├── etl/
│   ├── pyproject.toml
│   ├── kokusho_etl/
│   │   ├── providers/
│   │   ├── parsers/
│   │   ├── extraction/
│   │   ├── validation/
│   │   ├── review/
│   │   └── publishing/
│   └── tests/fixtures/
├── frontend/
│   ├── package.json
│   ├── package-lock.json
│   └── src/
│       ├── lib/api/
│       ├── components/
│       └── pages/
├── vendor/kokusho-itaiji-search/
│   ├── kokusho_itaiji.sql
│   ├── LICENSE
│   └── provenance.json
├── data/
│   ├── sources.yml
│   ├── raw/                    # gitignore・アクセス制限
│   └── processed/              # gitignore・アクセス制限
└── docs/
    ├── api.md
    ├── schema.md
    ├── data-provenance.md
    ├── extraction-evaluation.md
    ├── operations.md
    └── decisions.md
```

独立サービスを無闇に増やさない。モノレポでマイグレーション・ETL・API契約・UIを一緒に変更できるようにする。Python採用はバッチに限る提案であり、他言語へ変更する場合はCLI契約と再現性を保つ。

## 12. 実装タスク（順序・完了条件）

### Phase 0 — データ取得と技術検証

- [ ] **T00:** 『言海』PID 992954、『大日本国語辞典』PID 1870620の書誌、利用条件、OCR JSON/XML、IIIFを正規APIで確認。どちらも使えない場合は代替のPDM版を選定。データソース表に実取得結果を記載する。
- [ ] **T01:** 対象辞書の複数コマを画像と比較して、見出し・ルビ・語義・段組・ページ継続の構造を調査する。最低30コマの評価サンプルを作る。
- [ ] **T02:** PostgreSQL / PGroonga / Groonga / PostgREST の対応版を固定し、`&@~`、`pgroonga_condition`、NormalizerTableを実DBで確認する。

**完了条件:** 権利確認済みかつ取得できた実資料1種以上と、異体字を含む実動作の検索SQLがある。ダミーの取得成功報告は不可。

### Phase 1 — DB・検索・RPC基盤

- [ ] **T10:** スキーマ・ロール・正本・staging・公開投影のマイグレーションを作成。
- [ ] **T11:** `kokusho_itaiji.sql` を固定コミットで取り込み、NormalizerTable付きN-gramインデックスを構築。
- [ ] **T12:** `api.search_entries` を実装。`&@~` のクエリモードを保持し、literalモードとページングを実装。
- [ ] **T13:** PostgREST経由のテスト、権限隔離、構文・異体字・インデックス/逐次検索の回帰テストを作成。

**完了条件:** HTTPから `&@~` のAND/OR/NOT検索が実行でき、未公開データにアクセスできない。検索計画と結果集合を記録する。

### Phase 2 — 辞書データの実取り込み

- [ ] **T20:** ソースマニフェスト、NDLアダプター、取得キャッシュ、原データ・権利追跡を実装。
- [ ] **T21:** 第一辞書のレイアウト解析と項目境界抽出を実装し、gold fixtureと比較する。
- [ ] **T22:** 語義の分割と典拠紐付けを実装。必要な部分のみLLM構造化を追加する。
- [ ] **T23:** 審査・再処理・公開処理、重複排除、変更履歴を実装。原本と確認済みの実データを最低1,000見出し語規模へ拡張することを目標とする。
- [ ] **T24:** `get_entry`、`get_sources`、`get_release_info`、用例投影を実装。

**完了条件:** 実辞書由来の語義を検索・表示でき、全公開語義の典拠を検証できる。1,000件は目標であり、品質不合格なら件数を水増ししない。

### Phase 3 — Svelte UI・原典参照

- [ ] **T30:** Svelte/Vite SPAの検索・詳細・ソース一覧・説明ページを実装。
- [ ] **T31:** 通常/詳細検索の切替、URL共有、ページング、エラー表示、IME対応。
- [ ] **T32:** 出典辞書・巻・コマ・原文・加工表示を詳細画面に実装。実資料の原本への遷移を確認する。
- [ ] **T33:** 国書DBから検索URLへの連携仕様をまとめ、公開資料で試験する。IIIFの画像内領域表示は座標確認済み資料に限定する。

**完了条件:** ブラウザから実資料の語義を検索し、原文と対応する資料画像へ到達できる。

### Phase 4 — 拡張・公開判定

- [ ] **T40:** 別の辞書のアダプターと評価セットを作成し、辞書間の語義比較を提供。
- [ ] **T41:** 利用条件を満たす古典籍本文・OpenCHJを用例として採録。古文用UniDicは採用版の利用条件確認後、必要な場合のみ利用。
- [ ] **T42:** 10万/100万件の負荷検証、障害復旧、公開版のロールバック、運用文書を完成。
- [ ] **T43:** 学術的な品質審査を行い、公開範囲を確定。権利・品質基準未達のデータを除外する。

**完了条件:** 再現可能なビルド、再取り込み、公開切替とバックアップ復元が可能。公開範囲と品質評価を明示する。

### Phase 5 — 将来拡張（必須ではない）

- 任意サイト向けブックマークレット（選択・位置辞書引きのAPIと埋め込みUIはMVPに移動）。
- 古文用形態素解析による高精度な活用形解析、時代別語形・語義候補（根拠付き登録活用形はMVPに移動）。
- 語義ごとの時代分布、出典用例比較、校訂差分。
- 独立した曖昧検索RPC（PGroongaの対応版で編集距離を評価）。完全一致/異体字検索を置き換えず、OCR誤りの救済手段として分離する。
- 文脈に応じた語義の候補提示。既存語義と用例を根拠にし、根拠が足りなければ不明と表示する。
- データセットのダウンロード（個々のライセンス条件と加工表示を維持）。

## 13. 実装担当者への作業規則

- 各タスクは、再現可能な受け入れ条件とテストfixtureを定義してから実装する。テストとコードを同一変更で更新し、成功・失敗の根拠を保存する。
- 未取得の外部資料、未検証のAPI、未確認の辞書収録数を確定情報にしない。AIの架空データを実資料の代替にしない。
- `&@~` RPCと国書DB異体字マッピングはMVPの中核であり、LIKE・別検索エンジン・JavaScript側検索への置換を行わない。
- Web公開はPostgRESTと静的Svelteのみ。独自Web APIサーバー追加は設計変更として明示する。
- SQLはバージョン管理されたマイグレーションで変更する。生データ・モデル鍵・接続秘密情報をコミットしない。
- ロックファイルをコミットし、再現ビルドを用意する。破壊的変更や権利条件変更は `docs/decisions.md` に理由を記録する。
- 評価・ベンチマーク結果は実測値を報告する。目標未達・ブロッカー・未実装箇所を完了報告に必ず記載する。

## 14. 参照先（2026-12-11に確認）

- NDL次世代デジタルライブラリー API: https://lab.ndl.go.jp/service/tsugidigi/apiinfo/
- NDL次世代デジタルライブラリー 利用条件: https://lab.ndl.go.jp/service/tsugidigi/
- NDLの古典籍全文検索追加（2026-09-01）: https://www.ndl.go.jp/news/fy2026/260901_02
- NDL書誌『言海』: https://ndlsearch.ndl.go.jp/books/R100000039-I992954
- NDL書誌『大日本国語辞典』: https://ndlsearch.ndl.go.jp/books/R100000002-I000000988157
- NDL書誌『大日本国語辞典』修訂版巻一: https://ndlsearch.ndl.go.jp/books/R100000039-I1870620
- NDL書誌『辞林』: https://ndlsearch.ndl.go.jp/books/R100000039-I863016
- NDL書誌『大言海』索引（館内限定公開の例）: https://ndlsearch.ndl.go.jp/books/R100000039-I1902840
- 国書データベース利用規約: https://kokusho.nijl.ac.jp/page/terms.html?ln=ja
- 国書DB異体字検索: https://github.com/kokubunken/kokusho-itaiji-search
- 国書DB異体字SQL: https://github.com/kokubunken/kokusho-itaiji-search/blob/main/kokusho_itaiji.sql
- PGroonga `&@~`: https://pgroonga.github.io/ja/reference/operators/query-v2.html
- PGroonga `pgroonga_condition`: https://pgroonga.github.io/reference/functions/pgroonga-condition.html
- PGroonga `pgroonga_query_escape`: https://pgroonga.github.io/ja/reference/functions/pgroonga-query-escape.html
- PGroonga `pgroonga_score`: https://pgroonga.github.io/reference/functions/pgroonga-score.html
- PostgREST RPC: https://docs.postgrest.org/en/v14/references/api/functions.html
- PostgREST公開スキーマ: https://docs.postgrest.org/en/stable/references/api/schemas.html
- OpenCHJ: https://openchj.github.io/
- UniDic利用条件: https://clrd.ninjal.ac.jp/unidic/faq.html
- UniDic商用利用: https://clrd.ninjal.ac.jp/unidic/commerce_use.html

## 15. 未確定事項・本計画の判断

- NDLのAPI仕様・利用条件と候補書誌は確認済み。ただし候補PIDの実APIレスポンスとOCR品質、全巻の収録可否は未確認。Phase 0の停止条件とした。
- SQL・RPC・Svelteコードは設計例であり、この計画作成時には実行していない。実環境で採用版の構文、権限、正規化、スコア、HTTPの挙動を検証して確定する。
- 最初の語義ソースを『言海』と近代国語辞典に設定したのは、現代語から古典を読む用途を優先した判断。古辞書の歴史的記述は別レイヤーとして扱う。
- ETLをPython CLI、配信をNginx、初期公開を匿名読み取り専用にする方針は提案。主要4技術と `&@~` RPC は必須指定。
- 公開件数・品質数値・応答時間は暫定目標。研究担当者・公開責任者との品質基準の確定が必要。
- プロジェクト名は仮称「国書古辞書」。正式な機関サービスとしての公開承認、利用条件、研究者レビュー体制は別途確認する。
