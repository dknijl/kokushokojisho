# 構造化データとLangExtractの取込

2026-12-11 更新の目標ファイルに従い、既存のPostgreSQL・PGroonga・PostgREST・Svelteを維持して抽出を追加する。

## 入力の優先順位

- 類聚名義抄はユーザー指定の KRM v1.2.7（Zenodo 22164768、CC BY-SA 4.0）に固定。TSVを直接取り込み、OCR・LangExtractを使用しない。NDL原本と翻刻データの利用条件を分ける。受入条件は「人」・F00001 → NDL 2586891 の6コマ。
- 他の資料も利用可能な構造化データを先に確認する。
- LangExtractは構造化データがない資料に限定する。取得済みNDL OCRの読み順や文字が崩れた場合は原画像で補正する。[中巻3コマの処理と実測](iroha-middle-3.md)を参照。

## 共通抽出の実装状況

`pyproject.toml` と `uv.lock` に LangExtract 1.7.2（OpenAI extra）とローカルETLを固定した。インストール済みソースの extract、UnicodeTokenizer、provider、resolver、JSONL出力を確認済み。

原文照合 `etl/kokusho_etl/langextract/grounding.py` は原文を正規化せず、見出し・読み・語義等の属性を項目の原文内で独立に照合する。曖昧な出現位置、原文にない補完、位置ずれ、チャンク端の切断は候補全体を保留する。意味上の項目境界やOCR精度を、文字列一致だけで保証したとは扱わない。

共通CLIに `lx extract / validate / import / visualize / stats / gold-template / baseline / evaluate` を実装した。NDLの取得済み原文を読み、連続コマを重なりのある範囲で処理する。ページを飛ばして選択した場合は接続しない。原文は正規化せず、結合に使う改行を元コマの文字位置と区別する。各属性と引用を元コマの範囲・Canvasへ戻せる。

NDLの座標データを原文順に照合し、空白以外の飛びや画像の範囲外の座標があるコマでは座標を返さない。位置は原画像のピクセル単位で、左からの距離・上からの距離・幅・高さの順。各属性に重なるOCR行を囲む矩形を `image_region` として保存し、DBとAPIの引用では `bbox` で返す。文字ごとの推定はしない。本文のあるコマのうち『言海』640/641コマ、『辞林』872/872コマを[照合できた](evidence/ndl-line-regions.json)。『言海』638コマは座標を保留。これはモデルの抽出精度の測定とは別の検証である。

辞林1907年版のプロファイルは `config/extraction/jirin.json`。NDL 863016・50コマの原文から2例・3項目を固定した。読み込む際には原文のハッシュと引用範囲を照合する。これはAIが選択したfew-shotで、人手確認済み正解データではない。言海は国語研の39,409件を直接取り込み済みで、既存OCRへ2,080件を直接結合し、417件は原文の冒頭と照合した（[仕様](genkai-index.md)）。さらに原画像に基づく再翻刻から27,900件に語義を追加し、既存の1490件で旧語義を退避して画像に基づく語義を採用した。[全索引照合](evidence/genkai-index-acceptance.json)で語義付きは30,397件、未照合は9,012件。色葉字類抄・文明本節用集の公開検索結果も直接取り込み、1,260件・6,244件を公開した。欠落2行は保留し、原データを保存している（[取り込み記録](jisho-goi-import.md)）。公開翻刻の範囲を除いた資料には[巻別の抽出設定](early-ocr.md)を用意した。未準備の辞書やKRMをこのCLIからモデルへ送信することはできない。

LangExtract抽出結果を既存DBの原文・候補・語形・原辞書語義・用例・典拠へ下書きとして取り込む `lx import` を追加した。`--publish` で検索・lookup・全属性の取得・原文ハイライトへ接続する。[実推論から公開までの検査](evidence/lx-publication-verified.json)で、4資料2,125項目、2,475語義を確認した。このうち[123・124コマなどの登録分](evidence/iroha21-genkai124-receipts.json)は115項目136語義。全巻の構造化は未完了。人手確認済みの評価データも未作成。既存の決定的パーサーの出力を正解データとして流用しない。KRMの直接取込と既存のOCR辞書公開は従来どおり利用できる。

モデル設定は `LX_PROVIDER`、`LX_MODEL`、`GEMINI_API_KEY` または `OPENAI_API_KEY`。ユーザーはGemini／OpenAIの環境変数設定を選択済み。APIキーはログ・実行ID・抽出履歴に含めない。

## 実行手順

プロジェクトのルートから実行する。モデル名を暗黙に固定しない。`.env` に利用するプロバイダー・モデル名・対応するキーを設定する。OpenAI互換接続では `LX_PROVIDER=openai-compatible` と `LX_BASE_URL`、Ollamaでは `LX_PROVIDER=ollama` を指定できる。独自キーは `LX_API_KEY`。Ollamaの標準接続先は `http://localhost:11434`。URLに認証情報やクエリを埋め込まない。

```sh
uv sync --locked
uv run --env-file .env kokusho-dictionary lx extract --dictionary jirin --volume 1907 --page 50-51 --dry-run
uv run --env-file .env kokusho-dictionary lx extract --dictionary jirin --volume 1907 --page 50-51 --workers 2 --passes 2 --resume
uv run kokusho-dictionary lx validate --run RUN_ID
uv run kokusho-dictionary lx import --run RUN_ID --dry-run
uv run --env-file .env kokusho-dictionary lx import --run RUN_ID
uv run kokusho-dictionary lx stats --run RUN_ID
uv run kokusho-dictionary lx visualize --run RUN_ID
```

モデル未設定の段階でも `--model 任意の検証用ID --dry-run` で実資料の処理範囲を確認できる。dry-runはモデルを呼ばず、抽出済みとは扱わない。取得には既存の `fetch --source ndl --id PID` を使用する。`--page` はコマ番号または範囲、`--limit` は選択後のコマ数上限。未指定ではその資料の全コマが対象となる。

Composeでも `./scripts/compose run --rm etl lx extract ...` を利用できる。uv.lockから書き出した `etl/requirements.lock` をコンテナへインストールする。依存更新時は `uv export --locked --no-emit-local --no-hashes --output-file etl/requirements.lock` を実行する。

## 保存・再開・検証

実行IDには原文・ページ対応・プロファイル・モデル・設定・LangExtract版・実装ハッシュを含める。APIキーだけの交換では実行IDは変わらない。`data/processed/langextract/RUN_ID/` に入力計画、リクエストごとの生応答・使用量、各抽出回のJSONL、検証結果、失敗記録を保存する。`--resume` は同じ入力・設定・実装の保存済み応答を再利用する。別プロセスが同じ実行を更新中なら拒否する。受信からファイル保存までの間にプロセスが強制終了した場合、未保存の呼出しが再送される可能性は残る。

`--workers` は処理範囲の並列数。全workerでレート制限を共有する。`--requests-per-minute`、`--retries`、`--timeout` で制御し、認証・入力エラーを無限再試行しない。SDKの隠れた再試行は停止する。`--max-char-buffer` と `--overlap` で範囲長を設定する。`--passes` は独立した抽出回数で、LangExtractの「最初の重なりを優先する」統合を避けて全回を残す。全ての回で `UnicodeTokenizer`、fuzzy alignment無効、partial match無効、parse error非抑制を適用する。

曖昧な属性位置、切断された項目、原文にない補完、矛盾した項目境界を保留記録へ残す。抽出されなかった原文範囲も `uncovered` に残す。見出し数が未確認のため、この範囲数を「未抽出の見出し数」やRecallとは表示しない。`machine_validated` は文字列と位置の照合であり、意味・項目境界の学術的承認ではない。

`stats` はプロバイダーが報告したトークン数・モデル版、試行数、実行時間、原文文字数あたりの処理速度を表示する。使用量が報告されない場合は不明とし、0で補わない。費用は `--input-usd-per-million` と `--output-usd-per-million` を設定した場合の推計で、料金表の自動取得や割引・キャッシュ料金の反映は行わない。利用量が欠けた試行がある場合は総費用を不明とする。強制終了で終了時刻が残らない実行がある場合、全体速度も不明とする。

`visualize` は各処理範囲・抽出回にLangExtractのHTMLを生成する。`visualization/index.html` から原文と抽出位置を確認できる。

## 検証方針

原文照合・属性混入防止は `code.boundary.v1`、再開・並列処理・取込の冪等性は `code.protocol.v1` を適用する。実資料の固定fixtureを使う単体検証、再開時の重複防止、実DB・HTTP・画面の連結を確認する。一般の検索リクエストからモデルを呼ばない。

`test_langextract_runtime.py` は実際のLangExtractで原文照合と可視化を実行し、ローカルの模擬HTTP APIでGemini・OpenAI互換・Ollamaのクライアントを検証する。応答は明示的なfixtureであり、実モデルの抽出精度や費用を示す結果ではない。実モデルの検証は環境変数の設定後に行う。

## 原文と照合した抽出結果のDB取り込み

`lx import --run RUN_ID` はモデルを呼ばない。保存済みの入力計画・NDL原文・利用条件・IIIF Canvas・few-shot・処理範囲を再照合し、生JSONLから位置検証をやり直す。未完了の処理範囲があれば取り込みを拒否する。`--dry-run` はDB接続・書き込みを行わないため、既存項目との競合件数は判定しない。

COPYと一つのDBトランザクションで、`ingest.source_assets/pages/extraction_runs/candidates/extraction_errors`、`dict.works/editions/lexemes/source_entries/forms/source_senses/citations/examples` を更新する。複数の語義・読み・用例・注記は個別の配列と根拠位置を候補に保持し、原辞書語義と語形・用例は既存の専用テーブルにも格納する。`dict.lexemes.reading` と品詞の単値は表示用の先頭値で、候補内の配列を上書きしない。現代語説明はこの抽出処理で生成しない。

同一見出しのNDLコマ・文字位置を安定IDに用いる。モデル、プロンプト、抽出窓が変わっても同じ根拠の項目は増えない。同じ位置の語義が変わる場合や、見出し位置をずらした再抽出が既存の範囲に重なる場合は、`existing_canonical_conflict` として新しい候補を保存する。既存の正規データや人による審査は上書きしない。未抽出原文と検証失敗も保存し、未抽出範囲を見出し数と数えない。

標準の取り込みは `draft/pending`。`--publish` を付けると、記録済みの暫定公開方針に従って公開する。許可の再確認は要求しない。既存の公開翻刻・暫定OCR項目は引き続き利用できる。入力原文・プロファイル・設定・実装ハッシュ・モデル版・利用量・各生JSONLのハッシュを履歴へ残し、JSONL本体は既存の処理成果物バックアップに含める。

暫定公開の許可は、後からの却下・撤回を無効にしない。同じ原文キー・レコードハッシュの候補がいずれかの実行で却下済みなら `review_rejected`、正規見出しが撤回済みなら `canonical_withdrawn` として公開候補から外す。別モデルで同じ内容を再抽出して未審査のコピーを作っても迂回できない。dry-run・初回公開・再実行で同じ判定を用い、審査インポートと共通のトランザクションロックで競合を防ぐ。全件保留なら公開表・公開件数を変更しない。この判定は新しい公開・再公開を止めるもので、既に公開した過去の版を自動で削除する撤回処理ではない。

この検証は一時DBへ審査状態を設定し、実際の公開処理がそれを尊重することを確認する。既存 `review import` は旧候補形式の検証を使うため、LangExtract候補の審査入力にはまだ対応していない。新しい審査入力経路や既公開データの撤回手順まで実装済みとは扱わない。

統合試験は実際のNDL 863016・50コマと明示的な模擬モデル応答を使い、隔離DBで4項目・5個別語義の保存、属性位置・典拠の原文復元、同一結果の再取り込み、別モデルでの安定ID、競合保留、途中失敗のロールバックを検証する。模擬応答は公開DBへ入れず、実モデルの抽出精度・料金・人手審査の証拠にも使わない。責務は原文検証（code.boundary.v1）、DBトランザクション（code.effects.v1）、再実行と競合保持（code.protocol.v1）に分けた。

## 検索・読解画面への公開

`lx import --run RUN_ID --publish --dry-run` で、現行DBと照合した公開候補・既存項目への結合・競合保留を、モデル呼び出しやDB書き込みなしで確認できる。`--dry-run` を外すと候補の保存後、公開テーブルを一つのトランザクションで更新する。公開段階の失敗時も保存済みの原文・抽出結果は残り、同じコマンドで再開できる。

原文・見出し・読みと同じコマの根拠が一致する既存OCR項目には、同じIDで抽出属性を追補する。既存の語義、現代語説明、活用形の典拠を削除・置換しない。新しい抽出結果が既存範囲と重なるのに一致しない場合や、複数の既存項目へ対応する場合は公開を保留する。公開翻刻・KRMへの推測による結合も行わない。国語研索引は下記の版固定・相互一意の照合を通した項目だけへ語義を追補する。保留キー・理由は公開処理レポートに残し、全件処理済みと数えない。

新規項目の語義は原文ごとに独立した `senses[]` とし、語義未抽出なら空配列と明示的な状態を返す。複数の読みや用例などの全属性は `machine_extraction.fields[]` としてそれぞれの原文範囲・Canvasとともに公開する。既存項目への追補では既存 `senses[]` を保存し、新しく分割した語義を含む全属性を同メタデータへ追加する。API仕様は [api.md](api.md) を参照。

`db/tests/langextract_import.py` は実資料＋明示的な模擬モデル応答を、一時DBの実PostgRESTまで通す。続いて同じビルドの一時Webサービスを一時APIへ接続し、`frontend/tests/integration/langextract.spec.ts` で検索→詳細→読解画面、空語義の表示、複数語義・属性のハイライト、既存説明の保持を確認する。ブラウザでAPI応答を差し替えない。試験用データは公開サービスへ入れず、試験後に一時サービスとDBを破棄する。これは処理経路の検証であり、実モデルの品質・費用評価は引き続き未実施。

辞林の仮名読みに印刷された区切り `-－・·` は、仮名の間にある場合に限り検索用の別語形から除く。既存の辞林パーサーと同じ区切り文字を対象とし、長音記号「ー」や漢字混在の文字列は変更しない。原フィールド・原文はそのまま保持し、派生語形には元の読みと根拠位置を付ける。「いで-まし」は原表記でも「いでまし」でも引ける。既存項目との読みの比較にもこの辞林限定の検索表記を使う。

## 言海の語義抽出と独立評価

`config/extraction/genkai.json` を追加した。NDL 992954（第1–4冊）、97コマの「異見」「異國」「勇魚」を取得済みOCRからそのまま固定し、原文のハッシュと全属性の文字位置を検証する。「異見」の2語義は個別に保持する。「異國」の読みがOCRで「い-とく」となっている箇所も、読みを推測して訂正しない。これらはAIが選んだ手本で、人手確認済み正解ではない。

`lx extract --dictionary genkai --volume 1-4 --page 98-99` で既存の共通処理を使える。モデル未設定では `--model unconfigured-dry-run-only --dry-run` により入力計画のみ確認できる。構造化索引にない語義と根拠の候補を扱い、国語研の見出し・品詞を置き換えない。`--publish` は版固定した国語研索引を再検証し、見出しのコマ・漢字見出し（索引の別表記も含む）・読み・品詞が相互に一意に一致する項目を、既存の公開IDへ結び付ける。読みの仮名間の印刷区切りだけを比較用に除く。「い-とく」を「いこく」に直すようなOCR訂正、品詞の推定、見出しの類似照合は行わない。複数候補、語義なし、公開索引の不一致、別の既存OCRとの競合は保留する。全件保留時は公開表や公開件数を更新せず、公開完了とも報告しない。

`gold-template` は手本と重ならない原文だけの注釈用ファイルを作る。`evaluate` は独立した人手確認データの全コマ・原文ハッシュを照合し、見出し、読み、語義、境界、属性位置、未抽出ID、生応答内の原文にない値、速度・使用量・費用を記録する。原文位置の完全一致から意味の正しさを推定しない。評価HTMLからLangExtractの可視化へ進める。形式・分母・未実装範囲は [独立評価の手順](langextract-evaluation.md) を参照。

`baseline` は既存の座標パーサーを全巻に実行し、指定した独立評価コマの予測と未解決箇所を保存する。規則が正規化した読みや再構成した語義も、そのまま評価し、原文位置不明の値を分母から除外しない。全巻の処理時間は少数コマのモデル実行と区別する。予測を人手確認済みの正解として扱わず、公開辞書も変更しない。

索引に語義がなかった項目は個別の原辞書語義を追加し、`headword_index.definition_status` を `linked_ocr` に更新する。見出し・読み・品詞・TSV原文・CC BY 4.0の帰属・公開IDは保持する。OCR語義の典拠は別途PDM・原コマ・原文位置を持つ。既存語義・現代語説明がある場合は同一原文の確実な対応だけを認め、既存内容を置き換えない。対応付けた索引ID・TSVハッシュ・照合規則は `machine_extraction.index_binding` に保持する。検索結果の「語義未照合」要約と資料カードの照合件数も語義追加時に更新する。

旧版の索引だけを再公開して新しい抽出根拠を消そうとすると、DBの `preserve_index_extraction` が処理全体を拒否する。先行した検索文書の更新も同じトランザクションで戻る。同一抽出の再取り込みは公開ID・語義・説明を維持する。将来、結合を変更・解除する場合は、根拠と説明を保持する明示的な再照合手順が必要である。

`db/tests/langextract_genkai.py` は版固定TSVと実際のNDL 992954/97 OCR、明示的な模擬モデル応答を隔離DBで通す。「異見」「勇魚」の2既存IDに3語義を追補し、OCR読みが異なる「異國」は保留する。検索・lookup・ハイライト・原文位置・件数・再実行・ロールバック・旧索引公開による消失防止を確認する。模擬応答を本番へ公開しない。実モデルの精度・全巻の語義取り込みは引き続き未完了。

公開処理・保留処理の結果は `data/processed/langextract/RUN_ID/publication/REPORT_HASH.json` に改変せず保存し、CLIの `report_path` で返す。全件保留でも照合理由を失わない。DB更新後にレポートのファイル保存が失敗した場合、DBの公開状態は確定済みであり、同じ取り込みの再実行で既存結果を読み出せる。

## 掲載順と座標の再検査

『言海』では、同じコマの表記・読み・品詞が重複すると通常は保留する。108コマの「いぬる」2件は、原画像上で別の列、別の参照先を確認し、順序・原文ハッシュ・OCR領域を固定した。全見開きの索引順が一致し、2件ともLLMの抽出範囲と全属性が一致したときだけ対応を確定する。どちらかが欠ける場合、別の本文を挟む場合、旧語義との競合がある場合は2件とも登録しない。

画像照合後に傍訓の所属だけを直した場合は、変更前のプロファイル版も保存し、同じ抽出コマンドの `--resolve-image` を `--retry-image RUN_ID --rebind-boxes` に置き換える。翻刻、保留、期待属性、推論入力、モデル設定が同一の場合に限り、完了済みのLLM応答・LangExtract出力をハッシュ付きで引き継ぐ。新しい実行IDで再検証し、再利用分の推論費用は加算しない。

`uv run python scripts/compare_image_samples.py` の後に `uv run python scripts/extraction_reports.py` を実行すると、[辞書別の比較結果](evidence/image-sample-comparison.json)と `data/processed/extraction-reports.html` を更新できる。見出しの適合率、再現率、F1は件数から再計算する。同じ推論は1回だけ集計し、費用情報が不足するときは金額を空値とする。測定対象は補正翻刻を入力した開発用コマ。判読保留を含む全枠の境界一致と、読めた項目の属性一致を別々に示す。KRMはTSVの直接取込で推論対象外。

### 補正翻刻の推論が途中で失敗した場合

『言海』の初回抽出で応答の解析に失敗すると、失敗した応答と処理記録を保存して異常終了する。公開処理は行わない。同じ応答を再利用しても解析できない場合は、同じモデル・設定・翻刻で `--resolve-image` を `--retry-image 初回実行ID` に替えて実行する。保存済みの出力とLLM応答を照合し、未完了の区間だけ別の指示と原画像由来の例で再推論する。処理記録がなく中断した場合の再開には `--resume` を使う。

完了後に `--retry-image 再試行の実行ID --resolve-image` を指定すると、まだ原文と一致しない項目を範囲指定して再推論できる。途中で失敗した実行の精度は空欄にし、消費トークンは失敗した出力も含めて計上する。LLMの出力が空の区間や、照合に失敗した項目を規則抽出で補う処理はない。

### 言海の項目別再推論が中断した場合

121コマの[実行記録](evidence/genkai-121-section.json)では、個別に抽出中の応答をJSONとして解析できず、元の実行を失敗として保存した。下記の再推論は失敗記録を検査し、完了した区間の応答をハッシュで照合する。再推論対象は未完了の項目だけで、同じ失敗区間への繰り返し適用は拒否する。応答の途切れた実行を公開には使わない。

```sh
.venv/bin/kokusho-dictionary lx extract --dictionary genkai --volume 1-4 --page 121 --image-section --retry-image db1122c4364abe242835bb76e352a695fd23d6cf90d82fe66dbdb2328fdd5464 --provider ollama --model dk9b:latest --base-url http://127.0.0.1:11434 --workers 1 --timeout 420 --retries 1 --resume
.venv/bin/kokusho-dictionary lx visualize --run 16c7c52a783276fe5492b884581a823c0a00673137a0bed6177d8e2e1398940f
```

[コマをまたぐ6項目](printed-layout.md#連続する画像からの復元)は、1コマ内の抽出とは別に処理した。見出しのあるコマに語義の本文がない「いとほし」の実行例を示す。検証は連結後の本文、属性、画像別の引用を対象にする。

```sh
.venv/bin/kokusho-dictionary lx extract --dictionary genkai --volume 1-4 --page 106-107 --image-continuation --provider ollama --model dk9b:latest --base-url http://127.0.0.1:11434 --workers 1 --timeout 420 --retries 1 --resume
.venv/bin/kokusho-dictionary lx visualize --run 0517e19dd9e5f08dfefb69d7fba02ed5ab712a1eeb56c0d7d5f521c5ab133fe3
```

### 段をまたぐ語義と傍訓の差分

122コマの「打消」は旧OCRの引用が「語學ノ語」で途切れていた。旧IDと本文・補正翻刻のハッシュを固定し、原画像で確認した次の3列だけを引用に含める。柱の除外には別の座標指定が必要。照合時にほかの項目と範囲が重なった場合は提案から外れる。次のコマンドは実際の抽出結果と画像上の範囲を照合して提案を出力する。DBの更新は行わない。

```sh
.venv/bin/python scripts/genkai_overlap_review.py 53974e69dacbf2b0bdfa63913191929df735f5f192f0e9ee5127a50b8d8b4bc1 data/processed/genkai-992954/122-before.json --review-boxes config/extraction/transcriptions/992954-122-boxes.json
```

### 対話中のモデルで抽出する

画像を判読した対話モデル自身が回答する場合は、明示的に `--provider dialogue --model Codex` を指定する。別の推論サーバーや外部APIの認証情報は使用しない。コマンド単独で応答を自動生成する機能はない。

```sh
.venv/bin/kokusho-dictionary lx extract --dictionary genkai --volume 1-4 --page 135 \
  --image-section --provider dialogue --model Codex --workers 16 --timeout 1200 \
  --retries 0 --requests-per-minute 1200 --resume --resolve-image
```

1. LangExtract が UnicodeTokenizer と実例を使って作ったプロンプトを `data/processed/langextract/<run>/chunks/<chunk>/dialogue/<id>.prompt.json` に出力する。各依頼には識別子、モデル名、プロンプト、推論設定を記録する。
2. 対話中のモデルが依頼を読み、原文から項目境界と各属性を判断する。回答は同じ場所の `<id>.reply.json` に、一時ファイルを介して一括で書く。`id` と `model` は依頼と一致させ、`output.extractions` に LangExtract の実例と同じ形式で `entry` と `entry_attributes` を渡す。照合用の正解欄を回答として転記しない。
3. 回答がなければタイムアウトし、識別子やモデル名の不一致、形式の誤りでも失敗する。別プロバイダーや正規表現への代替処理はない。再開する際は同じ入力、設定、コードで `--resume` を使う。抽出後の原文位置・補正翻刻・重複の検証と公開手順は共通。
4. `usage_unavailable_requests` で計測できなかった回答を数える。並行して待つ時間が重なるため、経過時間は各実行の `invocation_wall_seconds_measured` を使う。モデル名は応答者による申告で、サービスによる認証は行わない。
