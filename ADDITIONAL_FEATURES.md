# 国書古辞書 — 外部連携・読解支援 API 追加機能案

策定日: 2026-12-11  
対象: `PLAN.md` への追加仕様（未実装）  
技術構成: PostgreSQL / PGroonga / PostgREST / Svelte + Vite / TypeScript

## 1. 目的と位置付け

国書古辞書を独立した辞書サイトに留めず、古典籍閲覧、OCR、翻刻、校訂、電子テキスト、研究ツール等から共通利用できる語彙・語義APIとして提供する。利用者が翻刻文の一部分を選択する、または任意の文字をクリックするだけで、該当する語形、見出し語、現代語義、典拠を取得できるようにする。

- 墨景（https://github.com/dknijl/bokkei-kokusho-ocr）は最初の連携候補であって、辞書APIの依存先ではない。
- 国書DB、IIIFビューア、翻刻エディタ、Webサイト、ブラウザ拡張、デスクトップアプリ、研究用スクリプト等でも同じ契約を利用できる。各サービスとの連携が既に合意・実装されていることは意味しない。
- 既存 `PLAN.md` の `search_entries`、PGroonga `&@~`、NormalizerTable、典拠・公開審査・権利管理を維持する。
- `PLAN.md` Phase 5にある活用形対応のうち、根拠ある基本活用形の検索をMVPに繰り上げる。高精度な自動形態素解析、文脈による語義の自動確定、全文翻訳は将来拡張とする。
- 公開HTTP APIはPostgRESTのみ。独自バックエンド、必須LLM、必須形態素解析サーバー、追加検索エンジンを導入しない。

## 2. 全体構成

```mermaid
flowchart TD
    A[墨景 / OCR・翻刻UI] --> SDK[TypeScript SDK / Web Component]
    B[国書DB・IIIFビューア等] --> SDK
    C[外部アプリ・研究用CLI] --> API[PostgREST 公開API]
    D[国書古辞書 Svelte UI] --> SDK
    SDK --> API
    API --> S[PGroonga &@~ 全文検索]
    API --> L[PostgreSQL B-tree 語形・位置検索]
    S --> DB[公開済み辞書データ]
    L --> DB
    DB --> E[語義・出典・原本参照]
```

提供方法は3層とする。

| 提供方法 | 利用者 | 要件 |
|---|---|---|
| HTTP/JSON API | 任意の言語・アプリ | 必須。SDKなしで全機能を利用可能 |
| TypeScript/JavaScript SDK | Svelte、Vue、React、Vanilla JS等 | 必須。フレームワーク非依存、fetchベース |
| Web Component | HTMLサイト・電子テキスト | 必須。既存DOMに語義ポップアップを追加 |

辞書詳細へのリンクも提供し、スクリプトを導入できないサイトでも連携可能にする。

## 3. 公開API契約（v1）

既存 `/api/rpc/` を壊さず、Nginxで `/api/v1/` を同じPostgRESTルートへ転送する。v1を外部公開の正規ベースとし、将来の破壊的変更は別バージョンで提供する（必要になった段階でPostgRESTスキーマ・インスタンスの分離を設計）。ホスト名は未決定。以下の `https://dictionary.example.org` は説明用であり実在・稼働を意味しない。

| RPC | 引数 | 役割 |
|---|---|---|
| `search_entries` | 既存仕様どおり | PGroonga `&@~` 生クエリ・literal検索 |
| `lookup_word` | `q text, max_candidates integer DEFAULT 10` | 選択された語形・読み・活用形から語義を取得 |
| `lookup_at` | `q text, position integer DEFAULT 0, max_candidates integer DEFAULT 10` | 任意の文字位置を含む語形候補を抽出 |
| `lookup_batch` | `items jsonb, max_candidates integer DEFAULT 5` | 複数の単語・文字位置を1リクエストで検索 |
| `lookup_text` | `q text, max_candidates integer DEFAULT 3` | 短い翻刻文全体から重複可能な語形候補を一括抽出 |
| `get_entry` | 既存仕様どおり | 見出し語・全語義・用例・典拠 |
| `search_examples` | 既存仕様どおり | 用例のPGroonga検索 |
| `get_sources` / `get_release_info` | 既存仕様どおり | データ出典・利用条件・公開版 |

`search_entries` は既存の行配列を維持。追加4 RPCは `RETURNS jsonb` のオブジェクト契約を採用し、PostgRESTの実機レスポンスで余計なラッパーがないことを確認する。関数名をオーバーロードしない。APIの詳細は `docs/api.md` と版管理したOpenAPI仕様に公開する。

### 3.1 通常の全文検索（既存必須）

```bash
curl -sS 'https://dictionary.example.org/api/v1/rpc/search_entries' \
  -H 'Content-Type: application/json' \
  -d '{"q":"あはれ OR あわれ","query_mode":"query","page_size":20,"page_offset":0}'
```

SQL内部の `&@~` を維持し、Groongaのクエリ構文をクライアントから渡せること。SQL文・任意演算子は渡さない。通常文字列入力は `literal` モード。選択・位置辞書引きの入力は常に文字列として扱い、クエリ演算子として解釈しない。

### 3.2 単語選択型

```bash
curl -sS 'https://dictionary.example.org/api/v1/rpc/lookup_word' \
  -H 'Content-Type: application/json' \
  -d '{"q":"をかしき"}'
```

原表記・登録異表記・歴史的仮名・読み・活用形の一致候補を取得する。原表記完全一致を優先し、同音異義語を統合しない。候補がなければ空結果を返す。PGroongaによる部分一致の代替候補は、別の `search_entries` 呼び出しとして明示的に扱う。

### 3.3 文字位置型（単語境界が分からなくても辞書引き）

```bash
curl -sS 'https://dictionary.example.org/api/v1/rpc/lookup_at' \
  -H 'Content-Type: application/json' \
  -d '{"q":"いとをかしきものなり","position":3,"max_candidates":5}'
```

`position=3` は「か」を指す。クリックした位置の右側だけではなく左側も検索して、その文字を含む「をかしき」等の候補を返す。単語の先頭が分からない利用者でも検索できる。

レスポンス例（すべて架空の契約テスト用データ。実際の辞書収録・典拠を示さない）：

```json
{
  "api_version": "1",
  "dataset_version": "fixture-1",
  "query": "いとをかしきものなり",
  "position": 3,
  "offset_unit": "unicode_codepoint",
  "truncated": false,
  "candidates": [
    {
      "entry_id": "101",
      "surface": "をかしき",
      "start": 2,
      "end": 6,
      "headword": "をかし",
      "reading": "をかし",
      "part_of_speech": "形容詞",
      "form_type": "inflected",
      "conjugation": "シク活用・連体形",
      "match_type": "exact_surface",
      "senses": [
        {
          "sense_id": "201",
          "definition": "趣がある。興味深い。",
          "review_status": "fixture",
          "citations": [{"source_id":"301","title":"テスト用資料","page_label":"1","source_url":null,"rights":"fixture"}]
        }
      ],
      "has_more_senses": false,
      "entry_url": "/entries/101"
    }
  ]
}
```

公開APIでは既存の公開審査規則に適合する語義・典拠のみ返す。例示の `fixture` 状態や架空の資料を公開データに混入させない。語義の優先順位は候補順であり、文脈上の確信度ではない。詳細で全語義・原文・典拠・権利を参照可能にする。

### 3.4 バッチと文章一括検索

```json
{
  "items": [
    {"key":"line-1","q":"いとをかしきものなり","position":3},
    {"key":"line-2","q":"あはれ"}
  ],
  "max_candidates": 5
}
```

上記を `lookup_batch` にPOSTする。`position` がない項目は `lookup_word` 相当、存在する項目は `lookup_at` 相当。レスポンスは `{api_version,dataset_version,results:[{key,candidates,truncated}]}`。入力順を維持、keyの重複を拒否する。全項目を先に検証し、不正な入力は4xx（部分処理しない）。同一リクエストは同じ公開版を参照する。

`lookup_text` は `{q:"いとをかしきものなり",max_candidates:3}` を受け付け、`{api_version,dataset_version,query,offset_unit,matches:[{start,end,surface,candidates,truncated}],truncated}` を返す。`max_candidates` は同一スパンの上限。スパンはstart昇順、同じstartは長い順。重複・重なりを許容し、確定的な形態素列とは呼ばない。未一致の文字は元文のまま残す。MVPでの用途は任意の「辞書候補表示」機能であり、常時全コマを送信しない。

## 4. 検索アルゴリズムとデータ投影

### 4.1 公開語形テーブル

既存 `dict.forms` と `published.entry_details` から同じ公開リリース内で次の投影を生成する。

```sql
-- 設計例。既存マイグレーションの型・制約に合わせて実装する。
CREATE TABLE published.lookup_forms (
    form_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    lexeme_id bigint NOT NULL,
    surface text NOT NULL,
    match_key text COLLATE "C" NOT NULL,
    form_type text NOT NULL,
    conjugation text,
    normalization_kind text NOT NULL,
    CHECK (char_length(surface) BETWEEN 1 AND 32),
    CHECK (char_length(match_key) BETWEEN 1 AND 64),
    UNIQUE NULLS NOT DISTINCT
      (lexeme_id, surface, match_key, form_type, conjugation, normalization_kind)
);
CREATE INDEX lookup_forms_match_key_idx
    ON published.lookup_forms (match_key);
```

公開用語形の元レコード・根拠・活用規則の版を別途追跡可能にする。原文は変更しない。NFC、登録された歴史的仮名遣い・異体字・活用形をそれぞれ独立管理する。B-treeはPGroongaのNormalizerTableを自動適用しないため、異体字の検索キーは既存の国書異体字マッピングを利用して別途構築する。NormalizerTableと同一変換を実現したと仮定せず、対応字の回帰テストで差異を検出する。公開語形32コードポイント上限を超える語は通常の全文検索で提供し、除外件数を報告する。

### 4.2 位置検索の具体的な手順

1. 原文qとクリック位置を受け取る。ゼロ始まりUnicodeコードポイント、範囲は半開区間 `[start,end)` とする。空文字・範囲外は拒否する。
2. 対象位置を含み、長さ1〜最大32の原文部分文字列を列挙する。文頭・文末を超えない。クリックされた字の左側も対象にする。上限32なら最大528スパン（境界で減少）。
3. 各部分文字列をNFC、出典付き異表記マッピング等で正規化し、同じキーをまとめる。PGroongaの全文検索をスパンごとに繰り返さない。
4. `lookup_forms.match_key` への完全一致JOINで候補を一括取得し、公開済み詳細に結合する。長さ・一致種別・根拠に基づく固定順位とIDで安定ソートする。
5. 原文のstart/end/surfaceを返す。正規化後の長さで原文を切り出さない。語形が長いことだけを理由に唯一の正解と断定しない。

実装SQLの候補生成部分（関数引数 `q` と `position` が検証済みの場合）：

```sql
WITH spans AS (
  SELECT s AS start_pos, e AS end_pos,
         substring(q FROM s+1 FOR e-s) AS surface
  FROM generate_series(greatest(0, position-31), position) AS starts(s)
  CROSS JOIN LATERAL generate_series(
      position+1, least(char_length(q), s+32)
  ) AS ends(e)
)
SELECT * FROM spans;
```

正規化・JOIN・重複排除は内部SQL関数に共通化し、lookup_word、lookup_at、lookup_batch、lookup_textから再利用する。`lookup_text` は全開始位置に対して長さ上限付き列挙、重複検索キーを集約してJOINする。入力全体を毎回NFKCで書き換えて位置を推測する方式は不可。改行・句読点は原文として保持し、MVPでは改行を跨ぐ単語を候補にしない。行末分割への対応は将来の明示的な結合処理とする。

### 4.3 活用・未知語・OCR誤り

- 形容詞、動詞、形容動詞、助動詞の活用は語彙ごとの活用種別が確定している場合に規則で展開し、規則IDと出典を保持する。すべての語に一律の接尾辞を付けない。
- `をかしき → をかし`、`けり` などを検証用テストに含める。ただし語形を生成できることと、全古語を網羅できることは別。
- 語彙未収録・OCR誤認識時は「該当語なし」を返し、利用者が表記を修正する、範囲を選択し直す、通常のPGroonga検索へ移る選択肢を出す。
- 候補の順位と語義の確度は別物。意味をLLMで補完して未登録語を既知語のように返さない。
- 古文用UniDic等の追加は権利確認後に精度改善として導入可能。APIの必須依存にはしない。

## 5. SDKと埋め込みUI

### 5.1 フレームワーク非依存SDK

提案パッケージ名 `@kokusho/dictionary-client`（npm名の利用可能性と公開主体は未確認）。TypeScript型、ESM、ブラウザ用ビルド、Node.jsのfetch環境への対応を提供する。SDKなしでもAPIを利用できる。

```ts
// 実装予定の利用者向けインターフェース
import { createDictionaryClient } from '@kokusho/dictionary-client';
const dictionary = createDictionaryClient({
  baseUrl: 'https://dictionary.example.org/api/v1',
});
const result = await dictionary.lookupWord('をかしき');
const at = await dictionary.lookupAt('いとをかしきものなり', 3);
const matches = await dictionary.lookupText('いとをかしきものなり');
const found = await dictionary.searchEntries('あはれ OR あわれ', {queryMode:'query'});
```

- `lookupBatch`、`getEntry`、`getReleaseInfo` も提供。API引数とレスポンスを型定義・ランタイムの最低限の構造検証で固定する。
- `AbortSignal` 対応、ページ・選択変更で古い応答を破棄。タイムアウト、429のRetry-After、通信失敗、空結果を区別する。
- 同じ語形・位置・版の結果を端末メモリ上で短時間キャッシュする。長文を永続化しない。データ版が変わったらキャッシュを無効化する。
- JS文字列とDOM Range・textareaのオフセットはUTF-16単位。SDKでUnicodeコードポイントへ変換し、応答範囲は逆変換する。サロゲートペアの途中は拒否または先頭へ補正する規約を明記する。IVSや結合濁点等は表示上の文字境界もテストする。
- クロスオリジンfetchは `credentials: 'omit'`。公開クライアントに秘密鍵・DB認証情報を置かない。

### 5.2 Web Component（HTMLだけで連携）

SDKと別の任意読み込み用ウィジェット。以下は設計例で未配布。

```html
<script type="module" src="https://dictionary.example.org/sdk/v1/kokusho-dictionary.js"></script>
<div id="transcription" style="writing-mode:vertical-rl">
  いとをかしきものなり
</div>
<kokusho-dictionary
  target="#transcription"
  api-base="https://dictionary.example.org/api/v1"
  mode="selection click">
</kokusho-dictionary>
```

- 指定したDOM領域だけにイベントを登録し、選択・クリック・キーボードによる辞書引きを提供する。ページ全体の監視や送信はしない。
- 通常DOMではRangeを使用し、文字クリック位置は対応ブラウザの `caretPositionFromPoint` 等を利用。対象内のテキストノードの順序とoffsetを検証する。未対応ブラウザは範囲選択にフォールバック。
- textarea/inputは `selectionStart` / `selectionEnd` に対応。編集操作を妨げないよう、選択後の辞書ボタン、ショートカット等を用意する。座標だけでtextareaのクリック位置を推定しない。
- 縦書き・横書き、スマートフォン、タッチ、キーボード、拡大表示に対応。原文DOMを分割・書き換えず、選択やOCR編集の状態を維持する。
- Shadow DOM等でCSS干渉を避ける。文字列はテキストとして描画し、取得したHTMLをそのまま挿入しない。
- 語義、見出し、品詞、活用、典拠、審査状態、別候補、詳細へのリンクを表示。Escで閉じる。スクリーンリーダー、フォーカス管理、画面端での位置補正を検証する。
- ウィジェットの外部スクリプト導入には配信元のコードを信頼する必要がある。固定バージョンURL、自己ホスト可能な配布物、チェックサム、CSPの案内を提供。スクリプトを使えない場合はリンクだけの連携を案内する。

### 5.3 リンクだけの連携

`/search?q=<URLエンコードした語>` と `/entries/<安定ID>` をSvelte側に実装する。検索画面のURL直指定・再読み込み・履歴をサポート。語を選択して外部タブで検索するだけの連携も可能にする。

## 6. 公開運用・安全性

- APIキーなしの公開読み取り専用。PostgRESTは `api` スキーマのみ公開し、追加RPCのEXECUTEと公開投影のSELECTだけを個別にGRANTする。既存PLANのSECURITY INVOKER・非公開スキーマ隔離を維持する。
- 任意オリジンから匿名利用できる方針。NginxまたはPostgRESTの一方をCORS管理主体にする。Nginxで管理する場合は上流CORSヘッダーを除去し、`Access-Control-Allow-Origin: *`、GET/HEAD/POST/OPTIONS、必要なヘッダーを許可。credentials許可ヘッダーは付与しない。OPTIONSと4xx/429/5xxもCORSを検証する。CORSは認可ではない。
- 安定したHTTPS URL、公開API仕様、ライセンス・引用ガイド、利用例、利用上限、変更履歴、障害時の案内を公開する。DB接続は外部公開しない。
- 初期制限案：lookup_word 64コードポイント、lookup_at 128、lookup_text 1024、lookup_batch 最大32項目かつ合計2048コードポイント。1スパンの候補上限20（lookup_textは5）、lookup_text最大256スパン、レスポンス最大サイズを設計（例256KiB）。UTF-8バイト上限も検証。切り詰め時は `truncated` と詳細リンクで通知する。上限値は性能試験後調整。
- 短い単語検索と高負荷の文章一括検索に別のNginx rate limit / concurrency limitを設ける。DB statement_timeout、接続プール、入力制限を組み合わせる。IPアドレスの共有環境を考慮し、研究機関からのまとまった利用向けには別途相談窓口を検討する。
- 外部から送られる翻刻文には未公開資料が含まれ得る。クリック時は周辺の必要最小限の文字列（最大32字の候補を左右から検索するなら最大63コードポイント）を送信。全文送信機能は明示操作に限定し、送信先を説明する。受信本文・語句をアクセスログやエラー報告に保存しない。第三者LLMに送信しない。ログのメタデータも保存期間を設定する。
- APIレスポンスの語義・出典・URLを信用してHTMLを直接生成しない。URLはhttps/http等の許可方式を検証。APIに任意のURL取得機能を設けない。
- エラーはPostgREST形式の `code/message/details/hint` を文書化。無効入力は400、該当語なしは200 + 空候補、レート制限は429、過負荷・障害は503等（実際のゲートウェイ・DBエラー対応をテスト）。内部SQLや未公開資料を露出させない。
- データリリース番号とAPIバージョンを区別する。既存IDの安定性、旧版データの扱い、公開の原子的差し替え、権利上の公開停止手順を維持する。外部の大量取得はAPIの連続呼び出しよりも、権利確認済みデータの版付きダンプを将来提供する方針。

## 7. 実装タスク（既存PLANへの差し込み）

| ID | Phase | 作業・完了条件 |
|---|---|---|
| EXT-01 | 1 | 公開語形投影、正規化・B-tree、既存PGroonga検索との共存 |
| EXT-02 | 1 | lookup_word / lookup_at、安定したJSON契約、権限・異体字・活用テスト |
| EXT-03 | 1 | lookup_batch / lookup_text、上限制御、重複・重なりの明示 |
| EXT-04 | 1 | `/api/v1/`、CORS、HTTPS、レート制限、OpenAPI・curl例 |
| EXT-05 | 2 | 実辞書から基本活用・異表記を収録、根拠・公開審査を維持 |
| EXT-06 | 3 | TypeScript SDK、JSのUnicode offset変換、キャッシュ、通信障害処理 |
| EXT-07 | 3 | Web ComponentとVanilla HTML統合サンプル、縦書き・編集UI対応 |
| EXT-08 | 3 | Svelte辞書詳細と翻刻文貼り付け読解UI、固定URL対応 |
| EXT-09 | 4 | 独立オリジンのサンプルサイトでE2E確認、墨景の連携例を別途作成 |
| EXT-10 | 4 | データ品質評価、性能・権限検証、ドキュメントとSDKの公開 |

追加リポジトリ構成案：

```text
packages/dictionary-client/       # framework-independent TypeScript SDK
packages/dictionary-widget/       # Web Component
examples/vanilla/                # 外部HTMLサイトの連携例
examples/svelte/                 # Svelteクライアントの連携例
docs/api.md                      # HTTP契約・制限・エラー
docs/openapi-v1.yaml             # 外部公開仕様
docs/integration.md              # SDK・ウィジェット・リンクの使い方
docs/privacy.md                  # 翻刻文の送信範囲・ログ方針
tests/integration/              # SQL・PostgREST・CORS・SDKの統合試験
```

## 8. 受け入れ条件

- `search_entries` の `&@~` クエリ、literalモード、国書異体字検索に回帰がない。
- 単語先頭だけでなく途中の「か」をクリックして「をかしき → をかし」の候補が返る（契約fixtureと出典確認済み実データを区別して試験）。複数候補を選択できる。
- 異表記、歴史的仮名遣い、活用形、同音異義語、未知語、句読点、改行、補助漢字、IVS、結合濁点、UTF-16/コードポイント変換をテストする。レスポンス範囲が元文と一致する。
- 語義に典拠があり、公開されていない資料やOCR未審査データは匿名APIから取得できない。
- 任意の別オリジンのVanilla HTMLから匿名で辞書引きが成功する。Svelte専用依存がない。墨景のリポジトリなしで全API・SDKの試験が成立する。
- 縦書き、textarea、モバイル、キーボード、画面端、辞書引き中のページ遷移、古い応答・通信断・429で本文編集が壊れない。
- 選択した短い語または必要な周辺文以外を勝手に送信しない。全文検索は明示操作時のみ。未公開本文をログに残さない。
- 初期性能目標（暫定）：10万語形以上の評価データでlookup_word/lookup_atのAPIサーバー内p95 100ms以下、lookup_text 1024字でp95 1秒以下を目指す。冷間/温間、同時実行、ヒットなし、単字多候補、異体字を分けて測定。データ件数・HW・クエリ計画・同時実行数・測定条件を記録する。目標未達は隠さず報告し、上限・索引・正規化処理を調整する。
- 学術的評価は収録辞書の実データと読解対象古典籍から正解候補集合を作る。候補Recall@5、最上位候補一致率、未収録率、誤った自動語義確定の有無を別々に計測。網羅性を実測せず「どんな古典籍でも理解できる」と宣伝しない。

## 9. 墨景は参考実装の一つ

公開リポジトリの確認済み箇所：
- `src/App.svelte` の `ocrResultList()` と `.vertical-text`（読取結果）。
- `src/OcrEditor.svelte` の行単位textarea（翻刻編集）。
- `src/lib/ocr/transcription-output.ts` の行テキストと座標付きJSON出力。

墨景に組み込む場合は共通SDK・辞書ポップアップを利用し、OCRエンジンは変更しない。ただし、この追加計画の完了条件は墨景へのマージではなく、独立した外部サンプルでのAPI/SDK利用可能性とする。墨景本体の改修・デプロイは別タスク。

## 10. 確認事項と参照先

- 既存 `PLAN.md`（本追加仕様は外部連携をMVPに追加する。他の既存要件は維持）。
- PostgREST RPC: https://docs.postgrest.org/en/stable/references/api/functions.html
- PostgREST schemas: https://docs.postgrest.org/en/stable/references/api/schemas.html
- PostgREST configuration / CORS: https://docs.postgrest.org/en/stable/references/configuration.html
- PGroonga `&@~`: https://pgroonga.github.io/reference/operators/query-v2.html （既存PLANのバージョン条件と実DB検証に従う）
- 国書異体字検索: https://github.com/kokubunken/kokusho-itaiji-search
- 墨景: https://github.com/dknijl/bokkei-kokusho-ocr

本書は追加仕様であり、APIの稼働、SDK/npm配布、外部サービスでの動作、実辞書の網羅率・性能は未検証。公開ドメイン、npm名、件数上限、性能目標、CORS管理主体、公開データの利用条件は実装時に確定する。例示データや例示コードを実測済みの成果として報告しない。

## 11. 辞書完成後の構想 — 意味検索とエモ検索

2026年12月26日、先行してあいまい検索、語義単位の全文検索、感情語と分類語彙表を使うエモ検索を実装した。[検索APIと入力例](docs/api.md)を参照。以下の構想のうち、埋め込みによる自然文の意味検索とその精度評価は今後の課題とする。

辞書の完成後に、古語の表記や読みを知らなくても、現代の言葉から古語を逆引きできるようにする。既存の全文検索と併用できる将来機能とし、MVPの受け入れ条件には含めない。

### 11.1 意味検索

探したい言葉の意味を現代語で入力すると、辞書の説明と表現が違っていても、意味の近い語義を探せるようにする。例えば「風はやんだのに、海はまだ波立っている」と入力すると、「なごり」のうち、風がやんだ後も波が静まらないことを指す語義を提示する。

### 11.2 エモ検索

気持ちを一語で言い表せないときに、情景や入り混じった感情を文章のまま入力して、ニュアンスの近い古語を探せるようにする。例えば「もう会えない人を思い出すと、寂しいけれど、少し心が温まる」に対して、次のように気持ちのどの部分に近いかを添えて候補を並べる。

| 古語の候補 | 入力に近いところ |
|---|---|
| なごり | 別れた後も相手に心が残る |
| おもひで | 過ぎたことを思い出して自分を慰める |

### 11.3 語義ごとの検索と検証

『言海』の「なごり」には、[海の波に関する語義と別れに関する語義](docs/reader-review.md#L26234-L26238)がある。そこで、原文・現代語の説明・用例を**語義ごとに**まとめてベクトル化し、入力文との近さで候補を並べる方法を試す。エモ検索では、感情や場面を表す補助情報も使う。推定した感情は辞書の記述と区別し、候補ごとに原文・典拠・校正状況を確認できるようにする。

評価には調整に使っていない言い換えや情景描写を用いる。意味検索では同じ見出し語の中から意図した語義が上位に出るか、エモ検索では各候補が入力のどの感情に近いかを原文や用例から説明できるかを確かめる。
