# 読解支援API v1

稼働中のLANベースURLは `http://192.168.0.200:9090/api/v1`。HTTPSの公開ドメインは未設定です。外部インターネットへ公開したものではありません。既存 `/api/rpc/` も利用できます。全てPostgRESTの匿名読み取り専用RPCです。

検索や読解の `POST` は、検索条件や本文を渡すために使います。匿名ロール `kokusho_anon` に辞書の更新権限はありません。移行047以降は、PostgRESTが処理を始める前に `api.request_settings()` がトランザクションの `READ ONLY` を確認し、書き込み可能な要求を HTTP 405（SQLSTATE `25006`）で拒否します。

- `POST /rpc/lookup_word` : `{q, max_candidates:10}`。選択した語の完全一致と登録異表記・読み・活用形。入力は64コードポイントまで。
- `POST /rpc/lookup_at` : `{q, position:0, max_candidates:10}`。128コードポイントまで。位置を含む、左右最大32文字の語形を探します。
- `POST /rpc/lookup_text` : `{q, max_candidates:3}`。1,024コードポイント、同一スパン候補上限5、最大256スパン。全体で250,000バイトを上限とします。まず2文字以上の各範囲の第1候補を、長い順、同じ長さなら開始位置の早い順に確保します。続いて同じ順で第2候補以降を割り当て、最後に1文字の一致を扱います。返却順は開始位置の昇順、同じ位置では長い順です。省略時は全体の `truncated` が true になります。
- `POST /rpc/lookup_batch` : `{items:[{key,q,position?}], max_candidates:5}`。最大32項目、合計2,048コードポイント、重複keyは禁止。全項目を検証後に検索します。
- `search_entries` : `{q,query_mode:"literal",page_size:50,page_offset:0}`。`query`はPGroongaのAND・OR・NOT等に対応します。省略可能な `source_ids` に `get_sources` が返す資料IDを文字列の配列で1〜100件指定できます。いずれかの出典を含む項目をページ分割前に絞ります。例として `{"q":"樓閣","query_mode":"literal","source_ids":["3438234"]}` は色葉字類抄の当該資料を検索します。辞書クライアントでは `sourceIds` を指定します。返値は従来どおり行の配列。各ページ上限+1行は次ページの存在を示します。
- `search_fuzzy` は `{"q":"うらざびし"}` のように見出し語または読みを1語（64文字以内）指定します。`match_kind` は原表記の一致 `exact`、異体字・仮名などの一致 `variant`、濁点・半濁点の違い `voicing`、誤字候補 `fuzzy` の順です。PGroonga の誤字補正は3文字以上で1文字程度を許容し、一致語があると他の近い語が出ないことがあります。
- `search_senses` は `{"q":"別れ 心 残る"}` のように空白で区切った語（最大16個、合計512文字以内）すべてを同一語義の現代語説明・原文から探します。返値の `id` と `sense_id` で項目と語義を特定できます。`sense_number` は表示順（1始まり）、`sense_status` は現代語化の状態、`summary` は該当語義です。同じ項目が複数行に分かれる場合があります。
- エモ検索は `search_senses` に `{"q":"会えない人を思い出すと心が温まる","emotion":true}` を渡します。手がかりを規則で展開して現代語説明を検索し、複数の表現を含む語義（`emotion`）を優先します。分類語彙表の「心」から選んだ感情分類の語（`classification`）には `classification_code` を返し、語義IDは空です。同じ分類の語には反対の感情も含まれます。`{"q":"苦悩・悲哀","emotion":true,"source_ids":["9000000001"]}` で分類語だけを検索できます。感情の推定には限界があり、否定や文脈は判定しません。[分類語彙表の出典・利用条件](wlsp-import.md)も参照してください。
- 上記2つのRPCは検索式を受け付けず、入力を文字列として処理します。`source_ids`、`page_size`、`page_offset` と次ページの判定は `search_entries` と共通です。語義の資料絞り込みは個々の語義の典拠を使います。
- `get_entry` : `{entry_id:"安定ID"}`。文字列ID。全語義・原文・典拠・状態。存在しなければnull。
- `search_examples` / `get_sources` / `get_release_info` は従来契約を維持します。
- `get_sources` の暫定公開資料には `entry_count`（辞書項目数）と `modern_entry_count`（現代語説明のある項目数）を追加しています。省略可能な追加フィールドです。OCRコマ数や全見出し語の網羅率とは異なります。
- `search_ocr` と `get_ocr_page` は `highlights:[[開始,長さ],...]` を追加。ページ本文のハイライトには `q` と `query_mode` を指定します。

[歴史系UniDic](unidic.md)の検索例は `{"q":"をかしき","query_mode":"literal","source_ids":["9000000002"]}`。通常の横断検索では `source_ids` を省略します。見出し語、語彙素読み、原形、表記、仮名形、発音形、品詞、活用型、活用形が対象です。`get_entry` は `senses: []` と出典・ライセンス付きの `unidic` を返します。`groups[].editions` は国語研の辞書キーの一覧、`groups[].variants` の各配列は順に活用型・活用形・書字形基本形・仮名形基本形・書字形・仮名形・発音形です。欠損値は空文字です。検索結果を再利用する場合は `credit`、`version`、`changes`、`license` と出典を表示してください。

[分類語彙表](wlsp-import.md)の「国語」と同じ分類の語は `{"q":"1.3101","query_mode":"literal","source_ids":["9000000001"]}` で検索できます。詳細と読解候補では `source_transcription.dataset` が `wlsp`、`classification_code` が分類番号、最初の引用の `edition_label` が意味分類、`page` がCSVの先頭行番号です。語義配列は空です。出典と変更内容、CC BY-NC-SA 3.0の表示には `credit`、`changes`、`license` を使います。

追加4RPCの返値は配列で包まないJSONオブジェクトです。`api_version:"1"` と `dataset_version` を区別してください。位置はゼロ始まりUnicodeコードポイント、半開区間 `[start,end)`。IVS・結合濁点もコードポイントとして数えます。原文の範囲を返し、表示文字列を正規化しません。改行をまたぐ一致はしません。

辞書引きの照合では全角の片仮名（ァ〜ヶ、ヽ、ヾ）と対応する平仮名を同一視します。「タミソ」と「たみそ」のどちらでも『色葉字類抄』の「畎」を引けます。原表記を優先し、「ゐ」と「い」や濁点の有無は区別します。引用と登録語形は原表記のままです。

`search_entries`・`search_examples`・`search_ocr` では、ローマ字または仮名で1語を入力すると、両方の仮名とローマ字をまとめて検索します。たとえば `yoroshi`・`よろし`・`ヨロシ` のどれでも3表記が対象になります。表示と強調位置は原文のままです。複数語や引用符付きの検索式、ローマ字として最後まで読めない英字列は展開しません。

PGroonga の `NormalizerNFKC150` で大文字・小文字や全角・半角をそろえ、`unify_to_romaji` の変換に基づいて検索語を作ります。`yorosi` や `fuji` などの入力も受け付けます。ローマ字から仮名に戻す際は `ji` を「じ」、`zu` を「ず」として扱います。「ぢ」「づ」を指定するには仮名か `di`・`du` を使ってください。`lookup_*` の照合規則は従来どおりです。

`lookup_word` / `lookup_at` は `candidates`、`lookup_text` は `matches` 内に候補を返します。`lookup_batch` は入力順の `results` を返します。語形長が同じ場合、原表記が一致する現代語説明・画像照合語義を優先します。仮名だけの照合では、ひらがなと片仮名の違いを吸収した説明付きの項目を通常のOCR項目より先に返します。たとえば「たけ」で「嵩（タケ）」も候補に入り、match_type は normalized のままです。同順位では見出し語を優先し、安定IDで整列します。同音異義語を統合しません。文字位置型・文章型は重なりを許容します。候補順は文脈上の確信度ではありません。「翻刻を読む」ではブラウザ内で分かち書きを推定します。文章抽出後は辞書の候補も使って文全体の区切りを再計算し、重なる候補も別一覧で参照できます。

候補の語義は先頭1件、典拠は先頭1件に制限。全件は `get_entry` で取得するか `entry_url` を開いてください。Svelte読解画面は候補選択時に全語義を取得し、古い応答の上書きを防いで表示します。`definition_kind:"original"` は原辞書の記述、`"modern"` は現代語説明です。`review_status:"provisional"` は人の審査前の暫定公開。未収録の意味を推測して補いません。AI説明案は原辞書の一部の語義を現代語化したものです。`get_entry` の `original_text` は選んだ語義の範囲に切り詰めない元の抽出本文です。文章抽出で応答サイズにより範囲や候補が省略されると全体に `truncated:true` が付きます。各範囲の `truncated` はその語に他の候補があることを表します。単語を選択して `lookup_word` を呼ぶと最大20件まで確認できます。バッチは各項目の候補を約7KBに制限し、項目自体は削除しません。

KRM v1.2.7の公開翻刻は `review_status:"source_transcription"`、`ocr_status:"not_applicable"`、`extraction_status:"structured_import"` です。OCR結果やAI説明案とは区別してください。`definition_kind:"original"` に注文を返し、`get_entry.transcription` に全和訓・注記・字音・構成文字、項目ID、版、出典、ライセンスを保持します。`citations[].attribution` にクレジット・データ出典URL・加工内容、`rights` に翻刻のCC BY-SA 4.0、`image_rights` にNDL原本画像の利用条件を返します。表示・再利用時にはそれぞれの出典と条件を引き継いでください。`lookup_word` の `q:"F00001"` で「人」を一意に取得できます。

```sh
curl 'http://192.168.0.200:9090/api/v1/rpc/lookup_at' \
  -H 'Content-Type: application/json' \
  -d '{"q":"いとをかしきものなり","position":3}'
```

該当なしは200と空配列。不正入力は400、混雑時429（Retry-After）、DB時間超過はPostgRESTの57014、障害時は5xxです。PostgRESTエラーは `{code,message,details,hint}`。ゲートウェイの413/429/5xxはJSONとは限りません。通常検索は毎秒10リクエスト、文章・バッチは毎秒2リクエスト、同一IPで同時4接続、DB処理上限2秒。共有IP環境では利用者間で制限を共有します。

CORS管理はNginxに統一し、匿名 `Access-Control-Allow-Origin:*`、credentialsなし。本文は保存しません。詳しくは [privacy.md](privacy.md)。正規化には既存国書異体字表の1文字対応を使います。PGroongaのNFKCと同一ではなく、位置検索はNFCと明示的な異体字対応のみです。全角・半角互換などを勝手に同一視しません。

詳細な機械可読契約は [openapi-v1.yaml](openapi-v1.yaml)。破壊的変更時は別API版にします。

`search_entries` も表記・読み・登録語形が完全一致する項目を優先し、その中では現代語説明のある項目を先に返します。同音異義語・別品詞の候補は残します。

### KRMの「原本を確認」リンク

`search_entries` の各行と `lookup_word`・`lookup_at`・`lookup_text`・`lookup_batch` の各候補に、任意の `ndl_page_url` があります。値があるときだけ「原本を確認」のリンク先に使ってください。値が `null` またはフィールドがない場合も検索結果は表示できます。翻刻の出典やライセンスは従来どおり項目詳細の典拠を参照してください。

`POST /api/v1/rpc/search_entries` に `{"q":"F00001 OR F00002","query_mode":"query"}` を送った場合の抜粋です。同じコマを指していても項目は別です。

```json
[
  {"id":"726613374725259298","headword":"人","ndl_page_url":"https://dl.ndl.go.jp/pid/2586891/1/6"},
  {"id":"413146202020412122","headword":"一／人","ndl_page_url":"https://dl.ndl.go.jp/pid/2586891/1/6"}
]
```

`id`（lookup候補の `entry_id`）はKojimaruの安定IDです。KRMの上流IDは `get_entry` の `transcription.entry_id` で確認できます。[版と原典位置の照合条件](krm-import.md#原本のコマへの対応)を満たすページだけにリンクします。個別の字形や切り出し位置の確認状態は示しません。

### 言海の見出し索引

`GENKAI:000868` などの整理番号も `lookup_word` / `search_entries` で検索できる。`get_entry` と各 lookup 候補の `headword_index` に国語研 Ver.202510 の出典・CC BY 4.0・原典リンク・原フィールドを含む。語義未照合は `definition_status: unlinked` と `senses: []` で表す。表示側は「語義未照合」を示し、原典リンクを利用できるようにする。空の語義を現代語説明として表示しない。既存OCRへ一意に対応したものは `linked_ocr` で、元の語義・IDを保持する。API呼び出しでLLMは動作しない。詳細は [取り込み仕様](genkai-index.md)。

### 公開翻刻（色葉字類抄・文明本節用集）

`JIRUISHO:2` / `BUNMEI:001_3_01` などの公開元IDも検索できる。`source_transcription` に出典・作業者・CC BY 4.0・加工内容・複数底本のリンクを保持する。`get_entry` は原フィールド `fields` も返し、lookupは応答量を抑えたメタデータを返す。`note_status: not_in_dataset` と `senses: []` は公開データの注文欄が空欄であることを示す。`present` の注文も現代語説明ではない。補読・朱書きの記号を原文から取り除かず、検索表記だけを別に登録する。[取り込み記録](jisho-goi-import.md)。

### 原文と照合した機械抽出

`machine_extraction` はLangExtractによる未校正・未審査の抽出結果です。lookup候補には `definition_status`・`review_status: provisional`・原典リンクを返します。`definition_status: not_extracted` は当該抽出で語義を取得できなかった状態で、辞書原本に語義がないことを意味しません。既存説明もない場合は `senses: []` をそのまま返します。

`get_entry.machine_extraction.fields[]` は見出し・読み・歴史的仮名・品詞・語義・異表記・音訓・用例・引用文献・分類・注記を個別の `values[]` として保持します。各値の `citations[]` に原文引用・NDLコマ・`span_start`/`span_end`・Manifest/Canvas・利用条件を返します。文字位置は元OCRページのUnicodeコードポイントに対する半開区間です。複数コマの値は全ての典拠を保持します。`q` を指定すると各値の `highlights` と項目全体の `raw_highlights` に `[開始,長さ]` を返します。

抽出モデル・版・プロンプト版・入力ハッシュは同メタデータにあります。原文の文字列一致は、OCRや語義・境界が人に確認されたことを意味しません。同一原文へ確実に結び付く既存項目はID・既存語義・現代語説明を保ち、このメタデータだけを追補します。重なる別候補・曖昧な結合は保留し、KRM・公開翻刻へ推測で再結合しません。言海索引への追補は、版固定データとのコマ・見出し・読み・品詞の相互一意の照合を通した場合だけ行います。検索リクエストからモデルは呼びません。

辞林・言海の仮名読みにある印刷上の区切り文字を除いた検索語形は、`forms[].derivation` に元の表記と位置を保持します。`machine_extraction.fields` の原表記は変更しません。長音「ー」は除去しません。

言海の索引に結び付いた抽出には `get_entry.machine_extraction.index_binding` を返します。`entry_id` は既存の `GENKAI:nnnnnn`、`version` は `202510`、`tsv_sha256` は照合した配布TSVのハッシュです。`matched_headword / matched_reading / matched_part_of_speech / page` と `policy` に照合根拠を記録します。索引だけだった項目では元のTSV原文を `original_text`、OCR項目本文を `machine_extraction.raw_text` に分けて保持します。既存OCRへ結合済みの項目の `original_text` は従来の値を維持します。新しい語義の典拠はNDL OCR（PDM）、索引の帰属は国語研（CC BY 4.0）のままです。

### 旧OCR項目のURL

原画像を再照合して既存の索引項目に統合した旧IDは、従来どおり `get_entry` で指定できます。応答の `id` が現行ID、`previous_entry_id` が指定した旧IDです。例として『言海』の旧ID `864007241129206423` は「一葉」の `225118463729335080` を返します。通常のIDには `previous_entry_id` は付きません。

複数項目が混ざった旧OCRを分割した場合、最初の訂正先を返し、`machine_extraction.image_correction.targets` に全ての訂正先を原典順に収めます。各要素は `id`、`headword`、`reading`、`part_of_speech`（品詞不明なら null）を持ちます。「一同」は名詞と副詞を別々のIDで取得できます。

### 『言海』の同形異義語

`get_entry` の `machine_extraction.index_binding.policy` が `same_tier_image_order_pair_v1` の場合、同じ段の隣接する2件を掲載順で照合しています。`ordered_pair.parts` は原画像の右から左の順に、索引番号 `index_id`、OCR領域番号 `boxes`、補正翻刻のSHA-256 `quote_sha256` を保持します。`ordered_pair.note` に判読根拠があります。例は[108コマ](https://dl.ndl.go.jp/pid/992954/1/108)の「いぬる」。GENKAI:002833 は「寢ヌ」、GENKAI:002834 は「往ヌ」を参照します。APIの検索順位は掲載順と異なる場合があります。
