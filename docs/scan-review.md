# 原画像の目視校訂

## 6辞書の校正候補をまとめて作る

言海・辞林・大日本国語辞典・色葉字類抄・育徳財団本節用集・下學集をまとめて処理する。ローカルの候補DBとプロジェクトの `.venv` を使用する。リポジトリ直下で次のコマンドを一度実行すると、別のディレクトリからも使える。

```sh
mkdir -p "$HOME/.local/bin"
ln -s "$PWD/scripts/prepare-dictionary-proofs" "$HOME/.local/bin/prepare-dictionary-proofs"
```

```sh
prepare-dictionary-proofs 登録計画.jsonl 新しい出力先
```

原OCR・公開語義・未校訂候補を同じ読み取り専用トランザクションで取得し、`queue/scan-packets.jsonl` にコマ別の確認項目、`queue/summary.json` に辞書別の件数を保存する。登録計画以外で確認済みの項目は下記の校訂記録オプションを追加する。公開DBへの書き込みは行わない。言海固有の旧引用分割には [言海の校正手順](genkai-proof-batches.md) を併用する。

## 全巻を先に構造化する

言海は既存索引と公開語義、校訂記録の原OCR引用を `scripts.genkai_bulk_index` で一括照合する。旧記録で枠番号がずれた場合は、座標と原OCRの引用が両方一致する箇所から範囲を取り直す。出典領域は見出しや用例を含む場合があるため、未校訂の本文候補として扱う。

候補DBの匿名読み取りには `scripts/export_ocr_candidate_search.sql` を使う。出力したJSONLを `python -m scripts.render_ocr_candidate_search snapshot.jsonl --output search.html` に渡すと、見出し・読み・本文候補と未解析の原OCR領域を検索するローカル画面を作れる。原本を開くリンクは箇所ごとに保持する。類聚名義抄は既存の固定版を使う。

出力時には、出典が既存の未校訂候補に結び付いた古典籍の範囲を重複表示から除く。言海の索引に結び付いた範囲では、候補の本文と引用が元のOCR範囲に一致している間だけ再掲を省く。匿名権限での比較では、言海の840範囲を除いた83,264行の内容が従来出力と一致した。索引リンクがまだない候補DBでも同じコマンドを使える。

### 辞書ごとの原画像をまとめて校訂する

`scripts.editorial_review_queue` は、候補と原OCRの引用・文字範囲を照合し、確認する項目をコマ単位のJSONLにする。隔離DBの校訂済み項目、登録後に照合した別バッチ、原画像で確認した分類見出しの判定を入力できる。同じ項目を再び校訂一覧に載せることを防ぐ。

言海では、独立判読結果と既存の原OCRを照らし合わせ、原画像で見る欄を先に絞れる。コマごとの判読結果を入れたJSONLと、`genkai_review_sheets` が作った資料のディレクトリを渡す。

```sh
PYTHONPATH=.:etl .venv/bin/python -m scripts.genkai_transcription_hints \
  remaining-pages.jsonl review-sheets transcription-hints.jsonl
```

出力は候補ID、コマ、出典のハッシュ、仮転記ごとの照合結果を含む。原OCRの一致が一箇所で、既存の出典枠に接する場合に文字位置と矩形を記録する。完全一致しない場合は、原画像で確認する欄の位置候補を示す。どちらも状態は `unreviewed` で、語義と前後の境界を原画像で確定してから登録する。

短い語義は、位置候補と前後の見出しを並べた原画像で一括照合する。語義末尾や用例が端にかかる場合は、原寸の範囲を広げて続きの欄を確認する。言海の完全一致候補16項では14項を本登録した。青斑猫の語義末尾を補い、12項で用例・語源注・別名などを別途記録した。未確定の2項は保留した。 [照合範囲と原文の比較](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-direct-2207/scope-comparison.json)

同じコマに候補が多いときは、原画像をコマごとに一度だけ展開し、各候補の範囲を切り出す。言海627・628コマの同じ18範囲で画素のSHA-256が一致し、展開と切り出しの中央値は0.403秒から0.054秒になった。本文が図を指す場合は、原文上の図中の文字を出典に結び付け、図全体の矩形と原画像・切り出しのSHA-256を保持する。628コマの「をことてん」は訓点図の座標を公開詳細から取り出せる。 [切り出しの比較](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-p627-p628-2302/decode-benchmark.json) [訓点図の証跡](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-wokototen-2310/diagram-evidence.json)

両頁で版面の一致を確認した再撮影は、`--rescan-review` で正本コマへの対応を渡す。OCRハッシュが一致した候補は `rescan-references.jsonl` に元コマの引用範囲と正本コマを保存する。別コマにも出典がある候補は、続きが確認できるよう校訂一覧に残す。 辞林では隣接コマに加えて16コマ以内のOCRを比較し、二コマ離れた418・420と419・421も、左右各三段の原画像の位置合わせから同じ版面と確認した。

`scripts.render_editorial_packets --per-scan 12 --compare` は、確認済みのIIIF取得記録を使い、同じコマの画像を一度展開して候補を切り出す。画像の外側の赤い矢印が照合対象の列と見出しの高さを指す。比較時は候補ごとに展開した出力と画素のSHA-256を全件比較する。比較は同じ画像を使った切り出し工程の計測。

大日本国語辞典・色葉字類抄・下學集で出典の確定した欄は、`scripts/register-facsimile-review approved.json` で隔離DBへの取り込みを試験する。出典、重複、匿名の見出し・読み・語義検索を確かめる。試験で返るSHA-256を `--apply` に渡せば同じバッチを登録でき、再実行で登録済み詳細を照合する。

大日本国語辞典の校訂票では、候補を特定した原OCRの文字範囲と矩形を `candidate_heading_anchor` に保存する。登録前に、見出しか読みの出典が同じコマ・原OCR文字列・位置に重なることを検査する。OCRの誤字を原画像で訂正した場合も、引用に元のOCR文字列が残るため同じ検査を通せる。別の欄にある同音見出しは、それぞれの位置に結び付ける。

同じ項目に併記された「以下／已下」のような異表記は、見出しと `variants` に分け、各表記に同じコマの原画像出典を付ける。公開後は各表記の匿名検索が同じ項目IDを返すことを確認する。

過去の隔離検証で確定した欄は、入稿のSHA-256と公開DBの未登録候補IDが一致するものから再利用する。13候補を照合し、現行の重複・出典検査を通過した3項を入力し直さず本登録した。出典が競合した10件は保留した。 [照合と本登録の記録](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1556/evidence.json)

校訂済み候補の除外は、公開IDと候補IDで照合する。同じコマに未確認項目があれば校訂一覧に残し、作業範囲がコマ単位で指定されているものはその範囲を守る。本番の同一スナップショットを比較したところ、24コマの38候補が一覧に戻り、うち「篠葉分」「近戰」など7項を原画で確認して本登録した。 [候補の比較と選定記録](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dain-candidate-coverage-2250/selection-summary.json)

対象外の判定を再利用する場合は、候補IDと原OCRのコマ別SHA-256の両方を照合する。2026年12月29日17時51分の大日本国語辞典の本DBでは、未登録のOCR候補751件すべてを原画で本文・用例・図注などと確認済み。現行台帳の未照合・保留は各0件。OCRで見出し枠が得られなかった箇所は、別途原画像から拾う。 [候補別の判定記録](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1751/remaining-candidate-dispositions.jsonl)

残候補を原画に回す前に、`scripts.check_dainihon_candidate_owners --anchors-only` で座標由来の候補IDと公開IDを照合する。出典の原OCRハッシュ、引用文字列と範囲、公開中の見出しや読みの矩形を確認する。241候補の広域照会で94.82秒かかった同位置の確認を、公開DBの抽出ID索引で0.18秒に短縮した。既存の一致4件を再現し、承認原画と照合して公開済みのIDに関連付けた。第3巻412コマでは、別の見出しに誤配されていた2引用を原画に沿って移し、既存の出典とIDを維持して新規2項を登録した。 [照合結果と計測](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1718/dain-heading-owners-indexed.json) [引用の訂正と本登録](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dain-412-citation-transfer-1723/published.json)

見出しを公開済みの項目は、`scripts/export_facsimile_pending_fields.sql` で語義などの保留欄を抽出する。大日本国語辞典では語義が空の4,530項に、公開中の見出しから引ける原画座標があった。候補密度が高い4コマの137項について、元OCRと原画像を確認し、本文と隣の見出しを含む確認票を1.16秒で作成した。各コマの原画像は一度読み込む。 [語義保留の集計](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1758/published-pending-field-counts.json) [原画と引用の確認票](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dain-dense-definition-review-1801/packet.json)

大日本国語辞典の旧登録には、原画確認済みの見出しがあり、語義が空でも `pending_fields` に語義がない項目が579件あった。保留一覧はこれらも出典とともに出力する。原画像で確定した語義を追補しても、元の登録証跡と他の保留欄は保持する。語義の残件集計は公開済みの全項目を対象に、実際の語義欄から数える。

語義とその出典欄がすでに公開され、旧入稿に保留印が残る場合は、保留一覧から語義だけを外す。2026年12月30日の本番照会では132項が該当した。確認票を作った後に別の作業で確定した欄は登録直前にも検査する。全欄がそろった3項を除外し、同じ組の20項を追補できた。

`scripts.supplement_facsimile_fields` は、適用時に匿名確認用の公開内容を保存し、そのSHA-256を登録トランザクションに記録する。公開後の確認が中断した場合は、同じ承認ファイル・出力先・`--apply` の値で再実行できる。登録済みの証跡と照合した上で、公開詳細と匿名検索を検証する。18項を実登録した回は0.83秒、同じ入稿を再実行して54件の匿名検索を確認した回は0.44秒だった。

承認ファイルが揃った追補は `PYTHONPATH=.:etl .venv/bin/python -m scripts.supplement_facsimile_fields 承認ファイル 出力先 --preview-and-apply` で処理できる。画像と承認ファイルを一度照合し、試験をロールバックした後、別トランザクションで同一の証跡を照合して本登録する。同じ出力先で再実行すると既存の試験証跡から再開できる。大日本国語辞典28項の事前準備を交互に7回ずつ測り、結果のハッシュが一致したまま中央値が17.03ミリ秒から8.33ミリ秒になった。この計測は画像照合と承認データの準備を対象とする。[比較計測](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0633/bench-preparation.json)

下學集の旧登録で語義の保留欄がなく、原画像に本文がある場合は、新しい承認に `prior_definition_receipt` として既存見出しを登録した承認ファイルのSHA-256を付ける。現在の公開ID・見出し出典・旧承認が一致し、語義が空欄の場合に追補する。70コマの「十善」は、改欄した見出しの出典を保ったまま、続く細字の語義と匿名検索を確認した。[公開の証跡](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0701/kagaku/published.json)

言海の公開語義と印刷見出しの帰属は `scripts.audit_genkai_heading_bindings` で点検できる。公開中の承認に記録された印刷見出しが、同じコマの未語義索引と一致した箇所を原画像確認に回す。579コマで名詞「芽出」の語義が形容詞「めだし」に入っていた記録を再現し、修正後のスナップショットでは全39,409索引のうち印刷見出しを持つ8,374項を0.15秒で照合した。[全巻の照合結果](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0716/genkai/whole-review/binding-audit-v2.json) [旧IDの転送と匿名検索](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0716/genkai/medashi/published.json)

異表記がコマ末から次のコマに続く場合は、起点のコマから連続する出典を並べ、続きの原画と切り出しを固定する。大日本国語辞典の「水產組合聯合會」は243・244コマから異表記と語義を組み立て、仮名見出しと同じ公開IDに追補した。仮名・漢字・語義の匿名検索を確認した。

`scripts.prepare_dainihon_definition_packets` に保留欄のJSONLと原画像キャッシュを渡すと、語義を保留している既存項を密度順にコマ単位で抽出する。`--skip-packet` を繰り返し指定して、確認票を作成済みのIDを除ける。出力は原画の確認票と、公開ID・元OCRの文字範囲・座標・画像ハッシュを記録した `packet.json`。8コマ196項を1.45秒で準備し、383コマで確定した25項に27語義を追補した。 [確認票の作成結果](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dain-dense-definition-review-1820/summary.json)

大日本国語辞典では、見出し後の連続した原OCRから二文以上につながる候補261項を絞り、72項を46コマの確認票にまとめた。原画像の準備後、候補選別と確認票生成は1.48秒。別の欄に混じった断片を原画像で読み順に戻し、番号のある語義を分けている。境界がわかる64項の67語義を本登録し、さらに競合した2組は既存の誤帰属も訂正した。 [確認票と登録証跡](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0022/evidence.json)

短文候補の確認票を使い切った後は、現行の語義空欄をコマごとに数え直し、原画像が手元にあるコマのうち未処理項目が多いものから確認する。次の確認票では63項を8コマにまとめ、生成は0.70秒。前の45項は45コマに分散していた。 [コマ別の候補数と計測](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0119/dain/summary.json)

確定した語義の入稿ファイルを組み立てる際は、対象コマを巻ごとにまとめて原OCRを読む。41コマ・71項の実入稿を各5回組み立てた試験では、入稿ファイルのSHA-256が一致し、生成時間の中央値は3.78秒から2.50秒に短縮した。 [実入稿での計測](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-2236/dain/compile-benchmark-final.json)

原画像の復元を再実行した場合、手元のJPEGが取得記録のSHA-256と一致すればその場で再利用する。復元済み39コマの再確認は外部通信0件で、5回の中央値0.039秒。 [キャッシュの再確認結果](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-2323/dain/restore-proof.json)

別の入稿先に残る原画像は、復元時に `--reuse-review` で指定できる。旧入稿に記載されたJPEGの現物を取得記録のSHA-256と照合し、一致した画像をキャッシュに復元する。候補の旧入稿は繰り返し指定できる。大日本国語辞典の新しい保存先に72コマを復元した試験は、外部通信0件で0.175秒、全画像のSHA-256が既知の原本と一致した。 [72コマの照合結果](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-2341/legacy/reuse-proof.json)

```sh
PYTHONPATH=.:etl .venv/bin/python scripts/cleanup_scan_images.py \
  --restore scans/1870620/143.jpg \
  --reuse-review approved.json
```

原画像をSHA-256で並べた保管先は `--reuse-blobs FOLDER` で指定できる。配置は `FOLDER/ハッシュの先頭2字/ハッシュ全文`。ローカルキャッシュにない画像のうち、辞林483コマ・色葉字類抄67コマ・大日本国語辞典1コマがこの保管先にあり、取得記録との一致を確認した。色葉字類抄67コマの復元試験は外部通信0件で0.28秒。 [保管先からの復元記録](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-2351/blob-reuse-proof.json)

原画像をまとめて復元するときは、確認済みの手元の画像を先に出力する。色葉字類抄の実画像9コマと外部取得が必要な1コマを混ぜた試験では、最初の外部取得が失敗しても、手元にあった9コマは約0.02秒で照合・復元できた。 [復元試験](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0043/counts/cache-benchmark.json)

大日本国語辞典の「前條に同じ」などの短い参照は、公開済み見出しのOCR位置から同じ縦列の本文冒頭を探す。2,899項から参照候補192件を抽出し、選んだ36件の原画確認票を含めて2.48秒。原画で照合した35項を本登録し、既存引用が競合した九品臺は保留。 [抽出と確認票の計測](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-2006/dain/reference-summary.json)

短い参照と見出し密度で選んだ範囲を同じ公開IDで照合し、両方に含まれた瀧瀨・瀧戶は一度ずつ追補した。短い参照156候補の抽出と36項の確認票作成は2.18秒、別の原画像8コマ116項の確認票作成は1.42秒。既存143項に150語義を追補した。 [候補・公開ID・出典の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-2035/evidence.json)

復元に必要なコマは、画像が手元にない場合も取得記録と既存のOCR引用から選べる。大日本国語辞典の短い参照では、画像の存在を最初の条件にすると1項だった候補が67項になった。選んだ60項に必要な原画像59コマを取得記録のSHA-256で復元し、58項の語義を本登録した。 [抽出・復元・公開の記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-2104/evidence.json)

辞林の既存見出しに語義を補うときは、同じコマの語をまとめ、長い項でも先頭側の欄を原画像に沿って切り出す。末尾まで読めた語義に原OCRの文字範囲と原画像の座標を付け、既存IDを維持して追補する。72項の確認票を7コマから作成し、そのうち18項の20語義を本登録した。 [原OCRと本登録の検証](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1658/evidence.json)

見出し・語義・用例が次コマに続く場合は、続くコマの原画像と切り出し、座標、原OCRのSHA-256を `continuations` に添える。続きの引用は欄の読む順に並べる。下學集「柳營」は18コマ末の「柳」から19コマ頭の「營」へつながり、公開詳細で両方の座標を確認できる。大日本国語辞典「淸御酒」は、86コマ末の「せ」と87コマ冒頭の「いしゆ。」を両コマの出典付きで検索できる。

同じ版に同じ見出しと読みが並ぶ場合は、原画像で項目の境界を確定し、既存ID・詳細のSHA-256・見出しのコマ・矩形・原OCR引用を `homograph` に記録する。隔離登録は既存詳細と出典座標を再取得し、二つの見出しの位置と引用範囲、IDの競合を検査する。第四巻237コマでは、植物の「なふとーる」と化學の「なふとーる（Naphthol）」が別々に印刷されている。 [第四巻237コマの原画像](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-1-5-194-242-259-237-455/naphthol-context.png)

原画像から登録したバッチの事後確認は、辞林を含めて `scripts/verify-original-review approved.json` で実行できる。隔離側の匿名APIから詳細を取り直し、登録入力から組み立てた詳細との一致、検索語形、原語義ごとのIDを確かめる。結果のJSONには入稿ファイルのSHA-256、確認した全詳細と語義数を保存できる。

公開反映後は、隔離側の確認結果を次のコマンドに渡すと、公開DBの詳細・出典・検索語形・語義を一括照合できる。複数バッチを同時に渡せる。読み取り専用のトランザクションで匿名検索関数を呼び、結果が次ページに続く場合も対象IDが見つかるまで確認する。公開HTTP経由の応答を確認するときは、別途匿名APIを呼ぶ。

語義検索はAPIの上限に合わせ、改行を空白に替えた先頭最大16語・512文字で同じ語義IDが返ることを確かめる。詳細の照合では、改行・末尾・出典を含む原文全体を比較する。

同じ資料・検索語・検索種別に複数の対象IDがある場合は、各ページの匿名検索を共有する。公開DBの実データから複数ページにまたがる34件を照合したところ、未検出1件を含む判定と到達ページがすべて一致し、中央値は2.37秒から0.41秒に短縮した。実登録の確認票96項・282件では、全結果が一致し、中央値は0.55秒から0.51秒だった。

大日本国語辞典で一字の見出し・読みを照合するときは、匿名照合のトランザクションだけで汎用クエリ計画を使う。登録後の異表記検索にも適用する。一字見出しを含む16項の検索56件で、詳細・検索結果・到達ページが一致し、中央値は2.69秒から0.17秒に短縮した。一字検索を含まない別の20項・64件では、両計画とも中央値は約0.18秒だった。 [匿名照合の実測](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0914/bench-search.json)

```sh
PYTHONPATH=.:etl .venv/bin/python -m scripts.verify_published_search qa-anonymous.json
```

重複検査では候補ID・旧ID・見出しをそれぞれの索引で照合する。出典の検査では引用コマの索引で候補を絞り、資料IDとOCRの文字範囲で実際の重なりを調べる。対象が複数ある場合は、すべての競合候補IDをまとめて表示する。

原画像から登録した項目は、同じ資料・候補IDの未関連OCR候補と登録処理の中で照合する。見出し、既存候補の読み、引用の全原OCR文字が一致した候補だけを公開IDに関連付ける。確認済みの引用が見出し・読み・語義に分かれていても、文字位置を合わせて比較する。135候補のロールバック試験では、42件の関連付けを約6ミリ秒で再現し、残る93件は保留した。

大日本国語辞典・色葉字類抄・下學集の登録試験は、見出しの重複と引用範囲の競合に、該当する既存項目IDまたは同じ入稿バッチ内の候補IDを付ける。下學集32コマから拾った「鮓」は、別の朱点を持つ51コマの「鮓」を試験結果のIDで特定し、両方の出典を照合して登録した。 [下學集の競合記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-20-32-34-57-68-73/conflicts-new.json)

下學集と色葉字類抄では、出典を照合する既登録項目を資料索引から版ごとに一度だけ取得する。各引用の資料ID・コマ・原OCR文字範囲または画像矩形で重なりを判定する。通常の隔離登録と同じ一時表を使った下學集72コマ・291引用の比較では、同じ54件の競合を検出し、中央値が2.83秒から0.61秒になった。 [旧方式と現行方式の比較](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/duplicate-check-20261228/normal-path-result.json)

辞林は引用コマの索引で既登録項目を絞り、一度の検査で候補IDと重複している旧IDを返す。567・666コマの実候補21件・78引用では、新旧どちらも同じ1候補の競合を検出し、中央値は0.383秒から0.151秒に短縮した。9コマ・370引用でも同じ86候補が競合した。 [辞林の出典検査の比較](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/jirin-source-overlap-0141/result.json)

同じ原画像で確認した大字に対応するOCR見出し枠がない場合は、文字範囲を空配列で記録し、原画像の座標と逐字引用を保持する。登録時に同じ出典コマのハッシュを検証し、既存引用や同じバッチの別見出しと画像範囲が重なる場合は保留する。下學集では朱点一覧から枠のない箇所を選び、原画像の大字と小字を目視で分けている。

下學集の語義追補は、公開見出しの矩形と原OCRの小字行を同じコマで突き合わせる。大字の直下や隣の列にあり、別の見出しとの境界が判別しやすい箇所を先に表示する。公開3,015項から302行を抽出し、上位30項の原画確認票を0.86秒で作成した。原本で本文と所属を確認した19項の語義を既存IDに追補した。候補と原画で確認した本文は別々に記録する。 [候補一覧](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0925/kagaku/initial-cards.json) [本登録の検証](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0925/kagaku-verified.json)

色葉字類抄では、既登録の大字と傍訓の位置を照らし合わせ、傍訓が空の項の直下にある片仮名を原画像確認の候補にする。35コマから16項の確認票を0.22秒で作成した。旧入稿に読みの保留印がない項には、原画像で確定した読みの承認に既存見出しの入稿SHA-256を `prior_reading_receipt` として添える。公開中の見出し・出典・入稿との一致と読みの空欄を確認してから、既存IDに傍訓だけを追補する。12項の傍訓と隣接1項の出典枠を本登録で照合した。 [傍訓の確認票](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-1003/iroha/cards.json) [本登録の検証](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-1003/iroha-verified.json)

OCRで拾えなかった小字は、原画像の大字直下にある墨の位置から照合候補を絞る。41コマから72項の確認票を1.49秒で作成した。原画像で判読した傍訓1件と注記10件を追補し、注記と重なった隣項の出典枠1件を訂正した。保留印のない既存項に注記を追補する場合は、`prior_annotation_receipt` に元の入稿SHA-256を指定する。 [抽出の計測](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-1030/iroha/preparation.json) [境界訂正の本番検証](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-1030/iroha-gate/boundary-published.json)

下學集の朱点が既存のOCR見出しに対応する場合は、原画像で全字を照合し、同じ公開IDに確認した朱点・画像ハッシュ・出典を保存する。`scripts.reconcile_kagaku_headings` は、現行の見出し出典と原画像がこの証跡に一致する箇所を既存項に結び付ける。21・37コマでは25朱点をまとめて照合し、うち11項に傍訓を追補した。 [全巻監査と公開照合](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0058/evidence.json)

言海の分割では、元のコマに混じった次コマの傍訓を、受け取る索引項目の原画像・引用範囲・元のOCR文字列に照合する。420コマ「鳥目」の旧OCRに混じった「スヂスヂ」は、421コマ「條目」の「條條」に付く傍訓として出典を結び直した。 [原画像の判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-genkai-0400-tails/review.json)

節用集は、未確定の朱点候補を同じコマの公開済み朱点矩形と先に照合する。46コマの「壺」は原画像上の一つの朱点を二つの枠が捉えており、既存IDを保って片方の枠を重複判定した。残り259枠と公開済み矩形の重なりを0.047秒で調べ、追加の該当は0枠だった。 [朱点矩形の比較](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-setsuyo-genkai-1914/setsuyo-duplicate-overlap.json)

辞林の既存261項では、OCRに句点がないことを除外条件とすると新規の確認票を作れなかった。条件を外して候補115項を抽出し、24項の原画像を隣接列まで広げて照合。18項に19語義を追補した。 [句点条件を見直した照合結果](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-2006/evidence.json)

辞林の見出しと本文の原OCR範囲の間に空白1字がある場合は、空白を飛ばして次の文字枠を候補にする。この条件を足すと、0項だった候補が36項になり、原画確認で17項に19語義を追補できた。 [範囲の比較と公開確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-2035/followup/evidence.json)

### 辞林の保留を再校訂する

[再校訂票（134項）](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/jirin-recheck-2218/index.html) は37コマを6組に分けた。組ごとの `manifest.json` が確認対象、`wide-fragments.json` が引用候補、`wide-sheet-*.jpg` が一覧、`wide-*.png` が原寸の確認画像。番号は組ごとに振り直す。担当時には分担台帳と公開済みのIDを照合する。確認票を作っただけの項目、未確定の項目、出典が競合した項目は、語義が空欄であれば次の抽出にも残す。

次の例では公開DBから現在の空欄を読み取り、以前の `seen` に残ったIDだけを選ぶ。全空欄を扱うときは `--triage` を外す。同じ出力先は再利用しない。

```sh
set -eu
base=.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227
out=$(mktemp -d "$base/jirin-recheck-XXXXXXXX")
docker --context colima exec -i kojimaru-db-1 psql -XqAt -v ON_ERROR_STOP=1 -U postgres -d kokusho \
  < scripts/export_jirin_pending.sql > "$out/live.jsonl"
PYTHONPATH=.:etl .venv/bin/python -m scripts.jirin_recheck "$out/live.jsonl" "$out" \
  --triage "$base/priority-editorial-2205/jirin/triage.json" \
  --publisher "$base/priority-editorial-2205/jirin"
```

`queue.json` に確認待ちの公開IDと組・番号を記録する。画像不足や本文境界の不確定分は `triage.json` に別記する。手動判定は各組の `visible.py` で `definitions` と `holds` に分ける。既存の `publish_fields.py` は `scripts.jirin_recheck.proposals_for` で原画と引用を照合してから登録予行に進む。予行と本登録は別のトランザクションなので、それぞれで現在の原画を照合する。全IDの公開と匿名検査が済んだ組だけ、猶予期間後に確認画像の自動整理対象となる。

大日本国語辞典の校訂では `scripts.review_sources.decision_fragments(packet, decisions)` が対象コマを巻ごとに読み、`short_definition_tiles(chosen)` が短文の確認画像をコマ単位で作る。票の順序と原OCRの位置は保持する。

## 同じ校訂一覧から複数回切り出す

Pillow のある環境で、一覧ごとに一度だけ SQLite 索引を作る。索引は作成時の候補・優先順位・座標を保持する。校訂一覧や候補選択規則が変わったら、新しいファイル名で作り直す。既存の索引は上書きしない。

```sh
export PYTHONPATH=.:etl
.venv/bin/python -m scripts.render_editorial_packets scan-packets.jsonl --index scans.sqlite
.venv/bin/python -m scripts.render_editorial_packets scans.sqlite images.json --output cards
.venv/bin/python -m scripts.benchmark_editorial_packets scan-packets.jsonl images.json
```

一度だけ切り出す場合は、2番目のコマンドで `scans.sqlite` の代わりに `scan-packets.jsonl` を指定できる。どちらも原画像のハッシュとキャンバスを照合する。画像の展開と校訂票の保存はCPU数に応じて最大8並列。メモリを抑えるには `--workers 1` を指定する。

ベンチマークは候補抽出を各9回、順番を交互に変えて測り、出典・並び順・候補の一致を検査する。索引作成時間は別に表示する。画像の加工時間は含まない。`--render` を付けると、索引作成後の新規生成と全枚再利用について、Pythonの起動からPNG・記録の保存までを各7回計測し、候補とPNGのSHA-256を比較する。

2026年12月28日の `after-0615`（4,481コマ）と `source-dense-proof.json`（6コマ、53候補）では、索引作成が0.394秒、抽出の中央値が176.2ミリ秒から0.373ミリ秒になった。初期費用は同規模の抽出3回で回収できる。起動からPNGと記録の保存までの中央値は変更前0.731秒、索引作成済みで0.226秒（各7回）。14枚のPNGのSHA-256と全候補の記録が一致した。

### 原画像の展開と校訂票の再利用

libturbojpeg 3 が使える場合は、JPEGの切り出し範囲をまとめ、色補間に必要な余白を加えて展開する。非対応の形式やライブラリがない環境ではPillowで展開する。`--compare` で候補ごとに原画像全体を展開した結果と切り出しのRGB値を照合できる。

前回の正常終了時に標準出力に表示された `proof_sha256` を保存しておくと、同じ出力先で変更のない校訂票を再利用できる。以下の `PREVIOUS_SHA256` には保存した値を設定する。

```sh
.venv/bin/python -m scripts.render_editorial_packets scans.sqlite images.json --output cards \
  --reuse-proof-sha256 "$PREVIOUS_SHA256"
```

原画像のハッシュとキャンバスは毎回確認する。前回の `proof.json` のハッシュが異なれば停止する。候補・順序・原画像が変わった校訂票や、欠落・破損したPNGだけを再生成する。再利用枚数は `reused_sheets` で確認できる。描画仕様やフォントを変更した場合は再利用を指定せずに全枚生成する。

同じ6コマ・53候補を各7回交互に実行したところ、起動から保存までの中央値は当初のJSONL版851.2ミリ秒、前回の索引版254.4ミリ秒、今回の索引版158.9ミリ秒、14枚すべての再利用40.6ミリ秒だった。今回のJSONL直接入力は346.6ミリ秒。索引作成は別計測。14枚のPNGのハッシュと全候補の記録が一致した。

### 同じ校訂一覧を常駐プロセスで処理する

同じ索引・画像一覧・出力先で作業を繰り返す場合は、以下のコマンドを起動して標準入力に1行ずつJSONを送る。応答も1行のJSONで、標準入力を閉じると終了する。ネットワークの待ち受けは行わない。

```sh
PYTHONPATH=.:etl .venv/bin/python -m scripts.render_editorial_packets scans.sqlite images.json --output cards --serve
```

- 初回は `{}` を送る。次回以降も `{}` なら、メモリにあるPNGも含めて全枚を書き出す。
- 前の出力を再利用するときは、直前の正常応答にある64桁の値を使い `{"reuse_proof_sha256":"前回の値"}` を送る。枚数を変える場合は `"per_scan":8` などを同じオブジェクトに追加する。省略時には起動時の設定に戻る。
- 変更がない場合は出力をそのまま保持する。今回の再利用枚数は応答の `reused_sheets` に示す。失敗時は `error` が返る。記録のハッシュが不一致なら、前回の出力と照合してから次の処理に進む。
- 原画像のハッシュと切り出し位置ごとにRGB画像を、候補・出典・配置ごとにPNGを保持する。キャッシュの容量設定はそれぞれ96 MiBと64 MiB。作業用の画像やPythonの管理領域は別途必要。描画設定を変更したらプロセスを再起動する。

既定では変更がなくても原画像・PNG・記録のSHA-256を再計算する。Macのローカルファイルだけを使う場合は、起動時に `--watch-local` を追加できる。候補一覧と画像一覧を開いて監視し、コマ当たりの件数が同じで、kqueueの変更通知やファイル情報に変化がないときは、選出済みの候補と出典を再利用する。原画像・PNG・校訂記録は、最初の再利用時に全内容を照合してから監視する。全対象に変化がなければ応答の `verification` は `local_watch` になる。ファイルの識別情報、サイズ、更新時刻、状態変更時刻も各依頼で確認する。共有ストレージや毎回の全内容照合が必要な作業では既定の方式を使う。原画像・出力が128ファイルを超える場合や監視できない場合は通常の照合に戻る。

全巻のJSONLから6コマ・53候補を選んだ例では、同じ校訂票を照合する応答が中央値6.28ミリ秒から0.091ミリ秒になった。変更前後を各72回測定し、全候補の記録とPNG 14枚のSHA-256が一致した。計測はファイル監視を開始した後の、候補も画像も変わらない再確認。 [計測記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/review-queue-reuse-0845/warm-jsonl.json)

```sh
PYTHONPATH=.:etl .venv/bin/python -m scripts.benchmark_editorial_packets scan-packets.jsonl images.json --resident
```

同じ6コマ・53候補の7回の中央値は、起動を含む初回生成128.38ミリ秒、常駐中の全枚再出力7.77ミリ秒、1枚欠落からの復元8.76ミリ秒、全ファイルを再照合した変更なしの応答2.58ミリ秒。監視確立後に変更がない場合は0.465ミリ秒だった。初回以外は依頼の送信から応答の読み取りまでを測り、出力の検算は別に行った。索引作成は別途0.39秒。計測対象は校訂票生成で、目視判定やDB登録は含まない。

### キャッシュを使わずに初回生成と全ファイル照合を測る

macOS では、Command Line Tools と Homebrew の simdjson が入っていれば、リポジトリのルートで `scripts/build_editorial_native` を実行できる。`.runtime/editorial-native.dylib` を作成後、新しく起動したプロセスが自動で読み込む。C++ のソースを変更したときは再ビルドする。未導入の場合は Python と Pillow で処理できる。

- JSONL 全行を simdjson で並列解析し、対象コマを原順で Python に渡す。未対応のキーや解析エラーがあれば従来の読み込みで再確認する。
- Pillow が同梱する zlib-ng を利用できる場合は、RGB 校訂票の PNG フィルター選択と圧縮をネイティブ処理で行う。圧縮レベルは従来と同じ 2。
- `--serve --no-cache` では切り出し画像・PNG・前回の判定結果をプロセス内に保持しない。`--watch-local` とは併用できない。`{}` を渡すと毎回生成する。`reuse_proof_sha256` を渡すと、一覧と校訂記録を読み直し、候補・順序・出典・キャンバスを照合し、原画像・全校訂票・記録の SHA-256 を再計算する。全件一致なら既存の記録を更新せず、応答に `"verification":"sha256"` を含める。欠落・破損した PNG は従来の差分生成処理で復元する。

```sh
export PYTHONPATH=.:etl
.venv/bin/python -m scripts.render_editorial_packets scan-packets.jsonl images.json --output cards --serve --no-cache
# 別途、ベンチマークを実行する場合
.venv/bin/python -m scripts.benchmark_editorial_packets scan-packets.jsonl images.json --no-cache
```

ベンチマークは JSONL と SQLite の順序を交互に変え、各7回、新しいプロセスと空の出力先を使う。初回は起動から応答まで、全ファイル照合は同じプロセスへ次の依頼を送信してから応答までを測る。各回の後に候補の記録と全 PNG の内容を検算する。OS のファイルキャッシュは消去しない。

6コマ・53候補の中央値は、JSONL 直接入力で初回137.8ミリ秒、全ファイル照合12.06ミリ秒。作成済み索引を使うと初回138.2ミリ秒、全ファイル照合3.57ミリ秒。索引作成は別途0.49秒。別の単発コマンド比較では JSONL から起動・保存・プロセス終了まで当初894.7ミリ秒、前回377.0ミリ秒、今回152.2ミリ秒だった。

## 校訂処理を7工程で計測する

Macの同じOCR・原画像とColimaの隔離DBで、変更前後を交互に各5回実行した。表は中央値。校訂一覧では82,942候補から作った4,480コマ分の項目・出典と再撮影参照778件が全回一致した。原画像を読む時間とクラウドの待ち時間は表に含めていない。

| 回 | 除いた処理 | 変更前 → 変更後 |
|---|---|---:|
| 1 | OCR矩形ごとの検査用イテレータを省き、四辺の順序と有限範囲を直接検査 | 878 → 833 ms |
| 2 | JSONLの各行で汎用の読み込み処理を組み立てず、同じデコーダを使用 | 860 → 843 ms |
| 3 | 同一コマの引用で検証済みの参照ページを引き直さない | 851 → 839 ms |
| 4 | 下學集の朱点の連結成分をOpenCVで一括取得。77コマ・3,359成分の座標と面積を比較 | 2.19 → 1.48秒 |
| 5 | 登録バッチ内で版の設定を1回だけ読み、受領ファイルの読み直しも省く | 版の設定を含む準備 7.10 → 2.45 ms |
| 6 | 既存IDの重複検査で登録済み詳細表の全走査を避け、既存の抽出ID索引を参照 | 大日本4.12 → 0.65秒、色葉3.20 → 0.48秒、下學3.21 → 0.64秒 |
| 7 | 3バッチの匿名検証を1つのコンテナにまとめ、同一検索語を一度だけ問い合わせ | 2.40 → 1.87秒 |

2・3回目の差は実行ごとのばらつきに近い。6回目は隔離DBの重複・出典衝突の判定とそのIDを比較した。7回目は88項の出典を含む全詳細、検索語形、認証方式を照合した。OpenCVがない環境では従来と同じ8近傍の連結成分をPythonで取得する。 [5回分の値と検証記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/seven-bottlenecks/verified.json)

複数の承認ファイルを匿名で確認する場合は、同じコマンドに並べる。結果の `batches` に承認ファイルごとの詳細が入る。引数が1つの場合は従来の出力形式になる。

```sh
scripts/verify-original-review path/to/approved-a.json path/to/approved-b.json
```

### 全巻校訂一覧の再確認を常駐プロセスで行う

`scripts.editorial_review_queue` の通常の引数に `--serve` を加えると、新しい出力先で全候補と出典を検証して一覧を作る。最初の応答は `status=sealed` と `proof_sha256` を返す。同じプロセスの標準入力に、その値を次の形式で1行ずつ送る。

```json
{"proof_sha256":"最初の応答に含まれるSHA-256"}
```

Macのローカルファイルを監視し、入力と出力が同じ場合は `status=passed` と `verification=local_watch` を返す。候補・OCR・校訂記録・出力のファイルを変更すると `status=stale` を返す。版を更新したら、新しい出力先で全件照合を実行する。登録後のDBと匿名検索は `scripts/verify-editorial` で確認する。

原OCR5,532コマから作った4,479コマ分の一覧を使い、全件再生成と監視後の再確認を交互に各7回測った。中央値は1.29秒から0.64ミリ秒で約2,000倍。初回の監視準備を含む全件確認は1.29秒だった。一覧と再撮影参照のSHA-256は全回一致し、一覧の出力を書き換えた場合、入力を同じサイズ・更新時刻の別ファイルに置き換えた場合、誤った証明ハッシュを渡した場合の再利用を拒否した。 [計測記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/seven-bottlenecks/watched-queue.json)

### 公開登録と原画像照合の7工程を短縮

同じ実データで従来と変更後を交互に5回ずつ実行した。値は各工程の中央値。全文書の校訂時間には、原画像での字形と語義の確認もかかる。

| 工程 | 変更前 | 変更後 | 速度比 |
|---|---:|---:|---:|
| 公開語義の仮名照合 | 29.4 ms | 25.4 ms | 1.16倍 |
| 公開語義が覆う出典範囲の検索 | 6.9 ms | 5.0 ms | 1.38倍 |
| 色葉字類抄3巻を行き来する原OCR読み込み | 111.8 ms | 22.9 ms | 4.89倍 |
| コマ別一覧の出力順決定と書き出し | 288.4 ms | 270.0 ms | 1.07倍 |
| 分類見出しの原画像ハッシュ照合 | 14.8 ms | 12.0 ms | 1.23倍 |
| シートに載せる見出しの切り抜き範囲計算 | 77.6 ms | 54.6 ms | 1.42倍 |
| 公開338項の匿名1,155検索 | 5,512.6 ms | 3,807.5 ms | 1.45倍 |

原OCR5,532コマから生成した4,479コマの確認一覧、再撮影参照、公開語義の参照はバイト単位で一致した。匿名検索では、先頭12件で見つかれば照合を終了し、それ以降にある項目には従来の100件単位のページングを使う。公開338項・1,155検索で、詳細・検索結果・到達ページが一致した。該当なし、同形、語義ID違いも個別に確認した。 [5回分の実測と照合記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/seven-check-bottlenecks-1119/verified.json)

### 下學集の朱点一覧を更新する

小字注の出典照合では、コマ番号ごとの原OCRハッシュを一覧の読み込み時に索引化する。各注記から同じ一覧を繰り返し読み直す処理を省き、原本77コマ・朱色3,343箇所の照合を中央値0.170秒から0.091秒に短縮した。旧処理と新処理を交互に5回実行し、出力全体のSHA-256が一致した。 [計測記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-layout/benchmark-v29-scan-digest-index.json)

### 原画像一覧と登録後の差分検査を短縮する

言海のOCR行はコマごとに座標と引用文字列で索引化し、候補ごとの行の総当たりを省いた。大日本国語辞典と色葉字類抄などは同じコマのIIIFメタデータをまとめて確認し、節用集は同じ画像の読み込みとハッシュ計算を一度にした。Metalの生成済み画像については、各ファイルの種類とサイズを一度の照会で調べる。差分検査は、匿名取得で登録記録と照合済みの詳細を、出力のバイト列が一致する場合に再利用する。

同じv201、同じMetalキャッシュで、変更前後を交互に5回ずつ計測した。値は中央値。原画像774コマ・校訂一覧9,302件のHTMLはバイト単位で一致した。差分検査では既存・追加の登録10,242項、匿名詳細11,632件、追加8項の検索9件と、旧ID・除外項の検査結果が一致した。

| 工程 | 変更前 | 変更後 |
|---|---:|---:|
| 原画像付き校訂一覧の生成 | 3.77秒 | 3.28秒 |
| 生成済み画像の確認 | 81.1 ms | 64.7 ms |
| `scripts/verify-editorial 201 --since 200` と同じ差分検査 | 5.19秒 | 4.50秒 |

[一覧とMetalキャッシュの計測](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/performance-1230/warm-verified.json) · [差分検査の計測](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/performance-1230/verified.json)

### 少数の判定を版に反映する

差分作成では、一度検証した前版の判定表を画像校訂の工程にも渡す。同じコマの画像は一つの作業内で検証結果を再利用する。節用集の受領記録は全朱点の有無と最新記録の競合を確かめたうえで、変更対象の記録だけをハッシュ化して出典に結び付ける。

節用集v201の5判定を反映する処理を、同じ入力で変更前後それぞれ5回計測した。処理の中央値は844ミリ秒から638ミリ秒に短縮し、全16,764行の出力がバイト単位で一致した。 [差分作成の計測と出力ハッシュ](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/performance-1313/verified.json)

### 下學集の小さな朱点を選び直す

朱点の面積と、その直下の墨字の幅・密度から原画像を確認する順番を決める。原画像と座標のハッシュを照合し、同じコマが学習と検証の両方に入らないように5分割した。小さい朱点375箇所の検証では、大字見出しを小字注より上位に置けた割合が83.29%から98.40%に上がった。順位表は原画像照合の順番に使い、採録する字形・語釈・小字注の判定は原画像に基づく。 [順位の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-rank-command-v34-1342/summary.json)

未照合だった上位20箇所をMacとCloudで確認し、18項を本登録した。うち2項は、既存OCRの「梨盥」を「楾」と「盥」に分け、先達の語義の綴じ目を修正して「羈旅」を独立させた。旧詳細は登録記録に保存した。最新の一覧は照合待ち191箇所、59コマ。 [候補順位](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-rank-command-v35-1342/summary.json) [原画像照合待ち](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-residual-v35-1341/summary.json)

```sh
PYTHONPATH=.:etl .venv/bin/python -m scripts.rank_kagaku_red_marks \
  .runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-layout/whole-volume-triage-v35.jsonl \
  .runtime/scan-review/kagaku-priority-v35
```

順位表から照合シートを作るときは、同じコマの候補をまとめて切り出し、コマごとに原画像を解放する。24候補で変更前後を交互に5回ずつ計測した。所要時間の中央値は1.09秒から0.95秒、最大メモリの中央値は3.17 GBから0.30 GBになり、JPEGシート8枚と座標記録はバイト単位で一致した。v38の残り131箇所は一括で切り出した。 [24候補の計測](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-wide-priority-1435/command-performance-alternating.json) [131箇所の座標記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-next-v38-1451/packet.json)

```sh
PYTHONPATH=.:etl .venv/bin/python -m scripts.render_kagaku_red_marks \
  .runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-layout/whole-volume-triage-v38.jsonl \
  .runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-rank-command-v38-1445/prioritized.jsonl \
  .runtime/scan-review/kagaku-sheets-v38 --limit 131
```

### 下學集の朱点を本番出典と突き合わせる

`scripts/export_kagaku_published_headings.sql` で本番の見出しと原画像出典を読み取り、`scripts.reconcile_kagaku_headings` に朱点の判定表と一緒に渡す。同じ資料・コマ・原画像、原OCRの文字範囲と引用、朱点の位置が一致し、公開IDが一つに絞れた候補を特定する。結果には既存ID、見出し、読みを記録する。複数IDに合う候補は保留に回す。

原画像だけで校訂した見出しは、登録キーに記録した朱点の座標と、公開出典の版面・画像ハッシュ・見出し矩形を照合する。54コマの「短檠」は近傍OCRの「豆腐」が別の見出しに付いていたため、この条件で再登録を防げるようにした。466箇所で再照合し、従来の判定465箇所を保った。画像ハッシュ・朱点座標・画像ID・矩形を変えた試験では、いずれも未照合に戻ることを確認した。 [短檠の出典検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-live-heading-audit-1754/verification.json)

v39の517箇所を照合した結果、24箇所が登録済みで、うち17項は読み欄が空だった。照合の中央値は0.011秒。画像、原OCRの範囲、座標をそれぞれ変えた場合と公開IDが二つある場合は、確定扱いにならないことを確認した。 [本番出典の照合一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-live-heading-audit-1521/v39/summary.json) [計測と不一致条件の試験](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-live-heading-audit-1521/verification.json)

### 複数ページに及ぶ匿名検索の検査

次ページの取得は、最初の検索で確認した末尾の1件を含めて位置を進める。見出し検索と語義検索で14位、102位、115位とAPIの最大オフセットを検証した。本登録済み148項の匿名詳細と検索549件は変更前後で一致した。5回ずつの中央値は3.75秒と3.78秒だった。 [ページ境界の検査](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/performance-1328/pagination-verified.json) [実データでの比較](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/performance-1328/public-before-after.json)

登録トランザクション内では、最初の匿名検索で12件を取得する。対象IDや語義IDが見つからなければ、従来の100件ずつの検査で続きを確認する。公開済み78項・41語義を同じ読み取り専用トランザクションで交互に5回ずつ検査し、すべての対象が一致した。所要時間の中央値は486ミリ秒から410ミリ秒に短縮した。 [登録時の匿名検索の計測](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/performance-1604-transaction-search/verified.json)

一つのOCR本文が複数項にまたがる場合は、訂正対象のIDを登録前の同じ検査に渡す。原文の範囲が訂正後の項目同士で重なっていないことと、他の公開項目と重複しないことを検査する。大日本国語辞典第3巻399コマの「大倉署」「大倉丞」で旧ID・語義IDを維持し、変更前の詳細と検索語形を登録履歴に保存した。 [同時訂正の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dain-okura-boundary-1612/published-399.json)

出典が32コマ以内の登録では、コマ番号の索引で公開引用を絞ってから、原OCRの文字範囲を突き合わせる。コマ番号を数値と文字列で保持した既存引用をどちらも照合する。言海236コマの二つの「こ」では、変更前後で競合した旧IDが一致し、5回ずつの中央値が3.286秒から0.024秒に短縮した。 [出典競合の計測](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/performance-1620-genkai-page-filter/verified.json)

登録前の出典検査では、見出し・語義・旧引用が使うコマに原OCRの取得を絞る。言海の参照先は `editorial_genkai_index_id` で照合し、同じ索引IDを持つ公開項が二つあれば検査で止める。言海と節用集の実データ11項・5コマについて、各7回の中央値が2.321秒から0.0011秒に短縮した。見出しの画像IDや旧引用を改変した場合も同じ条件で検出した。 [変更前の計測](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/performance-target-source-pages-1708/before-index.json) [変更後の計測](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/performance-target-source-pages-1708/verified.json)

### 本番の語義を次の校訂に使う

言海の旧OCR引用を探すときは、一時表 `spans(key, page, a, b)` に今回のコマと文字範囲を積み、`scripts/genkai_review_overlaps.sql` を同じセッションで実行する。コマ番号の索引で絞り、確認が必要な既存ID、見出し、出典範囲を返す。578コマの22候補では、全巻走査と同じ28件を返し、照合の中央値が3.752秒から0.042秒になった。 [比較と実行計画](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/performance-genkai-review-overlaps-1728/verified.json)

言海の本文が段をまたぐ場合は、原寸の切り出しを段ごとに分けて同じ候補番号を付ける。561・578コマの47候補の出典313範囲と原画像の座標が一致した。Cloudへ渡すJPEGは561コマで24.2%、578コマで50.9%小さくなった。 [切り出し処理](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-page-review-sheets-1731/packet.py) [比較結果](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-page-review-sheets-1731/verified.json)

`scripts/genkai_review_sheets.py` は原OCRの引用順が上段に戻る場合も、離れた段を個別に切り出す。580コマの出典138範囲と各画像の画素を照合し、従来の段分割からさらにJPEGを14.8%縮小した。 [580コマの比較](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-review-sheet-bands-1745/verified.json)

同じ原画像範囲を指す索引は、候補番号を併記した一つの画像で照合する。595コマの21候補では資料を6枚から5枚に減らした。9コマを各5回比較し、候補ID、引用範囲、出典、切り出し画像の画素ハッシュが一致した。 [同一画像の比較](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/performance-genkai-shared-crops-1844/verified.json)

言海の全巻処理では `scripts/plan_genkai_review_batches.py` に本番の未登録索引・出典付きOCR本文・既存校訂案を一括で渡す。残り3,140索引を0.37秒で処理し、原画像確認用の166候補を抽出した。86コマの切り出しは1.21秒で生成した。本文が校訂案とOCRの両方で一致する場合も、原画像で見出し・語義・掲載範囲を確認する。 [全残件の処理結果](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/whole-genkai-batches-1856/ranked-plan/summary.json) [画像切り出しの計測](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/whole-genkai-batches-1856/render-summary.json)

生成した `check-all-overlaps.sql` は言海の公開出典を先に取得し、旧OCRの重複を全候補で調べる。同一DBスナップショットで12,062件の判定が一致し、12.04秒から4.70秒に短縮した。結果を `--overlaps` で戻すと、複数の見出しに連結する旧項を一つの登録単位にまとめる。通常の登録プレビューでも、出典が重複しないことと旧引用を保持することを検査する。 [全巻での実行比較](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/whole-genkai-batches-1856/overlap-plan/verified-comparison.json) [最新の登録単位](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/whole-genkai-batches-1907/independent-plan/summary.json)

`scripts/genkai_review_sheets.py` にページ番号 `all` を渡すと、候補表と原OCRを共有して全コマを一括で切り出せる。`--resume` を加えると、候補表、原画像、OCR座標、生成画像のハッシュが一致するコマを再利用する。301コマの画像399枚と候補資料の内容を保持して、資料の生成を10.91秒から4.15秒に短縮した。また、全巻の重複照合は連続する文字範囲をまとめてから一時索引を使い、同じ12,046件の判定で6.04秒から2.61秒になった。匿名検索は、初回検索を資料・検索語・検索種別で共有する。 [10回の比較結果](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/ten-bottlenecks-1949/report.md)

言海の原画像校訂を一括検証する際、コマごとに原OCRの矩形を索引化し、同じ矩形に記録された複数の文字範囲も保持する。564・565コマの42候補で、元の範囲走査と照合結果が一致し、語義断片の照合は中央値4.77ミリ秒から0.83ミリ秒に短縮した。OCR文字・矩形・切り出し範囲を変えた場合も、従来と同じ不一致を検出した。 [語義断片の照合比較](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/performance-genkai-scan-positions-1817/verified.json)

言海273コマの公開更新では、語義総数の集計に `editorial_single_sense` と `editorial_multiple_senses` を使う。公開DBの同一スナップショットで、全件走査と索引による集計を交互に5回ずつ実行し、230,548語義で一致した。中央値は2.101秒から0.210秒。 [公開語義数の集計比較](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-coverage-1637/performance-counts/verified.json)

`scripts/export_editorial_sense_reuse.sql` は公開DBから原画像に基づく登録語義を取り出し、同じ資料・コマの原OCRと文字範囲が一致する引用をJSONLで返す。出力を `scripts.editorial_review_queue --published-senses 公開語義.jsonl` に渡す。同じ出典で全範囲が単一の語義に収まる旧OCR領域は、校訂一覧から外して `published-sense-references.jsonl` に公開項目ID・語義IDと出典を残す。帰属が複数あるか、領域の一部だけが一致する場合は校訂一覧に残す。

別資料で見出しと読みが一致する公開語義は、同じファイルに比較用の参照として出す。大日本国語辞典の「あいにく」「いかいかし」「いなのめの」「むばたまの」「曲水豐明」「をち」では、言海の登録語義を読み取りの手掛かりにし、大日本国語辞典の語義と出典を原画像から記録した。本番DBでの試験、登録、匿名検索を確認し、未登録候補から6項を外した。 [6項の本登録と照合記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-public-comparisons-1034/published-direct.json)

## 確定した欄を先に本登録する

見出し、読み、品詞、語義、用例を、それぞれ原画像の該当範囲に結び付ける。見出しの出典が一意に確認できた項目は、照合できた欄からまとめて登録する。続きのコマが必要な語義や判読に疑義がある傍訓は、項目IDと理由を付けて保留する。

登録候補の仕分けでは `scripts/register-facsimile-review 承認.json --partition 登録対象.json --keep-confirmed-fields` を使う。既存出典と重なった欄を除いた後で、残る見出しの根拠と重複を再検査する。公開DBから `scripts/export_facsimile_pending_fields.sql` で、後から補う欄、既存ID、原画像出典を一覧にできる。

先行登録した項目に欄を追補する場合は、同じ項目IDと出典を持つ承認データに新しい欄を加え、`scripts.supplement_facsimile_fields` で検証する。プレビューで公開中の欄との一致と新しい引用範囲の競合を確認し、その検証結果を指定して適用する。見出し・読み・語義の既存データは保持し、追補した欄だけを保留一覧から外す。

## 一覧を作る

リポジトリのルートで、隔離DBで再照合した判定表の版番号を指定する。以下はv108の例。

```sh
.venv/bin/python -m scripts.scan_review build 108 --qa --renderer metal --ocr
open .runtime/scan-review/v108.html
```

`--qa` はこのMacのColima上にある隔離DBから、現在の引用範囲と朱点位置を読み取る。省くと画像と校訂記録だけで一覧を作る。画面は原画像をローカルのパスから読むので、生成したHTMLだけを移動しない。言海と節用集は指定版の未確定項目から校訂台帳に追記済みのものを除く。辞林・大日本国語辞典・下學集・色葉字類抄は原画像と位置が揃う保留記録を表示する。辞林はこのMacの `~/temp/dot/genkai` にある原画像も使用する。候補は保留記録の単位で、異なる記録が同じ見出しを指すことがある。類聚名義抄は既に全10巻を照合済みのため対象外。

## 登録済みの辞書から語彙素を一括同定する

隔離DBの初回準備には [索引の追加手順](editorial-registration.md) を使う。既設の隔離DBでも `scripts/index_editorial_qa.sql` を一度実行し、語形用の PGroonga 索引と専用表を追加する。

```sh
.venv/bin/python -m scripts.scan_review build 121 --qa --dictionary
open .runtime/scan-review/v121-dictionary.html
```

「別資料と一致・UniDic 語彙素が一つ」で絞り込む。見出し表記が一つで、別の資料の見出しと読みが一致し、UniDic の同じ表記・仮名形に対応する語彙素IDが一つの候補を抽出する。読みはひらがなとカタカナを揃える。小書き差や新旧字体の差は一致としない。別資料の項目IDは校訂画面で展開できる。別資料には分類語彙表や機械抽出の項目も含む。原字、語義、朱点の帰属は引き続き原画像で確認する。

`--dictionary` は判定表のハッシュ、UniDic の版、候補IDをキーに、出典と照合結果を隔離DBの `editorial_lookup.links` に保存する。同じキーで根拠が変わった場合は上書きせず停止する。検索公開用の表と校訂台帳は更新しない。

`--auto` でも同じ照合を行う。UniDic は PGroonga で `published.entry_documents.forms` を検索し、登録済み詳細の語形を確認する。該当なしを含む結果をリリースIDと表記ごとに `editorial_lookup.unidic` に保存する。ほかの辞書は毎回その時点の見出し・読み・資料IDを使う。

## 辞林の候補を一括分類し、確認分をまとめて登録する

`scripts.jirin_bulk_queue` に旧候補、追加候補、歴史系UniDicとの一括照合結果、コマごとの元OCRを渡す。`queue.jsonl` は候補IDごとに優先照合・難読・語義境界の再確認の判定と理由を記録する。優先照合は、元OCRの引用範囲、短い単一語義、次見出しの位置、UniDicの一意の普通名詞を機械的に確認した候補。生成された `duplicate-check.sql` を読み取り専用で実行すると、同じ見出し・読みまたは候補IDの登録済み項目を先に確認できる。

原画像の候補枠で大字、読み、品詞、語義末と次見出しを確認する。文字を直した場合は元OCRの文字範囲と校訂後の原文を両方保存する。確定分の `approved.json` と、原画像・切り出し・判定記録を同じディレクトリに置く。次は隔離DBの例。

```sh
scripts/register-jirin-review approved.json
scripts/register-jirin-review approved.json --apply SHA256
```

初回はトランザクションを取り消し、出典、既存項目との重複、見出し・語義の匿名検索を照合する。試験のSHA-256を指定すると一括登録する。同じファイルの再実行で登録済み詳細と検索を再照合できる。`--compare` は同じ候補で一括と1件ずつの登録を各3回試験し、中央値を出す。

原本に語義番号がある項目は `numbered_definitions` に番号の座標と各語義の本文を記録する。判定ファイルにも原本の番号と語義の順を保存する。登録試験では語義ごとに検索し、対応する語義IDで見つかることを確認する。辞林301〜320コマでは25項目28語義を隔離登録し、3候補を保留した。 [照合・登録・検索の検証記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-jirin-bulk-301-320-20261227/proof.json)

登録前の照合では、判定ファイルを見出し・読み・品詞で一度索引化する。実際の承認記録16組417項で変更前と同じ照合結果を得た。同じ形式の12,000候補で判定照合を各3回計測し、中央値は5.25秒から0.21秒に短縮した。曖昧な二重判定は登録試験で拒否した。 [判定照合の計測](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/performance-1442-overlap/jirin-decision-comparison.json)

## 原画像のOCRを再照合する

`--ocr` を指定すると、原画像のSHA-256を照合し、未校訂の候補と校訂済みの比較用資料を処理する。このMacでは `.runtime/lite-env/bin/python` のOpenCV、MLX、NDLOCR-Liteの既存のPARSeqモデルを使う。原画像の濃淡を残した切り出しと、余白を少し詰めて大津法で二値化した切り出しを同じモデルで読む。元のOCRや校訂文は再認識の入力に使わない。結果は `.runtime/scan-review/ocr/` に保存する。原画像のハッシュ、座標、モデル、認識コードが同じなら再利用する。元OCRの比較と候補の振り分けは毎回行う。

- 左の「文字差・判読注意のみ」で、文字差、欠字、短い文字列、画像や位置の問題、対応するOCRがない候補に絞る。差分のない欄も見出し・語義の区切りを確認するときに展開できる。すべての候補に戻すには「画像照合・すべて」を選ぶ。
- 「再読2種が同じ異読」は濃淡・二値の両方が元OCRと異なる同じ文字列を返した場合。「再読が不一致」は両者の読みが異なる場合。旧字体、濁点、句読点、空白の違いも残す。再読結果の強調部分にポインターを合わせると元の文字を確認できる。∅は元の文字が再読結果にはない箇所。
- 言海は「次の差分」または入力欄の外で D キーを押すと、対応する原画像の欄に移る。「転記」は選択した文字列を編集欄に入れるだけで、確定は別に行う。範囲を分割・変更した欄は元の範囲での判定を流用しない。他の資料では「位置」で根拠を確認する。
- 言海の校訂済みの欄のうち、OCRの一部を切り出したものや複数の正解がある範囲を除き、再認識の結果を校訂後の文字列と照合する。2文字以上で元OCR・再読2種・索引の見出しまたは読みがすべて一致し、奇数・偶数コマで各100欄以上の検査に不一致がなかった場合だけ「索引とも一致」として折りたたむ。校訂記録は独立した精度保証用の標本ではない。
- `.runtime/scan-review/ocr-v108.json` に比較結果を出力する。集計の `items` は候補数、`occurrences` は延べ欄数、`no_ocr` は対応するOCRがない候補数。1件に複数の欄があるため、数値を足して登録数としない。

同一モデルが2回とも同じ文字を誤ることがある。再読だけで語義境界や朱点の帰属は確定しない。画像の照合で校訂台帳・公開DB・隔離DBを更新することはない。

## 画像一覧を高速化する

「候補一覧」で複数コマの候補を48件ずつ表示できる。絞り込んでから一覧を開き、画像を選ぶと元のコマを表示する。一覧の縮小画像は判定の保存や出典には使わない。

| `--renderer` | 処理と必要な環境 |
|---|---|
| `metal` | このMac向け。C++でJPEGを並列展開し、Metalで同一コマの候補を一括縮小する。初回はXcode Command Line ToolsとHomebrewのjpeg-turboでビルドする。Metalシェーダーは実行時にコンパイルする。 |
| `cpu` | 同じ画素計算をC++で行う。GPUの利用が制限されている場合も使える。 |
| `compare` | キャッシュを使わずC++とMetalの全画素を圧縮前に比較する。差があれば停止する。 |
| `opencv` | OpenCVの面積平均で縮小する。`.runtime/ndl-env/bin/python` があればそれを使い、なければ実行中のPythonを使う。NumPyとOpenCV 4.11で確認した。 |
| 省略 | 事前生成は行わずブラウザで同じコマの候補を描画する。 |

縮小画像は `.runtime/scan-review/previews` に保存する。元画像のSHA-256、表示範囲、生成コードが同じなら次回も再利用する。C++とMetalはキャッシュを共有し、OpenCVは別に保存する。元画像の場所やファイルを変更したら一覧を作り直す。

### スキャン画像キャッシュの定期削除

macOSでは、リポジトリのルートから次のコマンドを実行すると、ログイン中のユーザーの LaunchAgent が毎日午前4時にキャッシュを整理する。

```sh
python3 scripts/cleanup_scan_images.py --install --days 1
```

最終参照時刻と更新時刻の両方が24時間より前の画像を整理する。中間ファイルは次の条件で同じジョブが整理する。

- 辞書の作業フォルダ直下の `final-evidence.json`、`evidence.json`、`published.json` の優先順で公開結果を確認する。`status` が `published_exact` で、最後のファイル更新から24時間を過ぎた作業だけ、再生成できる確認画像と候補一覧を削除する。新しい作業で使う共有原画像は保持する。完了した作業内の参照だけで共有キャッシュ `scans/<資料ID>/<コマ>.jpg` を保持し続けることはない。
- 新しい版の適用後は、旧版の確認用HTMLと候補一覧も対象になる。登録時の作業用判定表と受領記録は、適用済みで保存版とバイト単位で一致する複製だけを削除する。言海の速度試験用画像も整理する。作業中のフォルダに `.keep`、個別のファイルには末尾に `.keep` を加えた空ファイルを置くと保護できる。
- ログの `intermediates` が中間ファイルの件数と論理バイト数を示す。台帳、公開記録、原画像の取得記録、登録の正本は削除しない。


- 縮小画像は `.runtime/scan-review/previews` と `.runtime/scan-review/speed/{cpu,metal,opencv}/previews` にあるハッシュ名のJPEGが対象。同じ版の一覧を `--renderer` 付きで作り直すと再生成できる。
- 原画像は `data/processed` と `.runtime/dictionary-editorial-*` にある、国立国会図書館のPDM資料のIIIF取得記録が揃ったJPEGが対象。上記の完了済み作業内だけの共有キャッシュ参照を除き、校訂台帳・検証資料・作業記録にファイルのパスやSHA-256が載っている画像は保持する。リポジトリ外で証拠として使っている画像は、隣に `123.jpg.keep` のような空ファイルを置いて保持を指定できる。
- 原画像の削除前に、NDLから取得したJPEGとローカルのJPEGがどちらも取得記録のSHA-256に一致することを確認する。取得エラーや内容の変更があれば画像を残す。`.iiif.json`、校訂票、OCR、判定記録は保持する。

`--days 1` で定期実行と同じ条件の候補件数とサイズを確認できる。実際に削除する場合は既存のETL仮想環境で `--apply` を実行する。定期実行でも同じ環境と `ripgrep` を使用する。保持日数を変更する場合は `--install --days N` で再登録する。定期実行の結果は `.runtime/scan-image-cleanup.log` に記録される。

```sh
python3 scripts/cleanup_scan_images.py --days 1
PYTHONPATH=.:etl .venv/bin/python scripts/cleanup_scan_images.py --apply --days 1
```

削除済みの原画像は元のパスを指定して再取得できる。残してある取得記録のSHA-256を照合してから保存する。

```sh
PYTHONPATH=.:etl .venv/bin/python scripts/cleanup_scan_images.py --restore data/processed/genkai-992954/123.jpg
```

定期実行を解除するには、同じログインユーザーで次を実行する。

```sh
launchctl bootout "gui/$(id -u)" "$HOME/Library/LaunchAgents/org.kojimaru.scan-image-cleanup.plist"
rm "$HOME/Library/LaunchAgents/org.kojimaru.scan-image-cleanup.plist"
```

## 画像を確認する

- 辞書、コマ、語、読み、ID、判定状態を指定して絞り込む。「同じコマ」で絞り込み中の同一コマの候補を一覧にする。サムネイルを選択すると元の解像度で読める。ドラッグで移動、ホイールで拡大・縮小。左右キーで前後の候補に移動する。
- 「重複候補あり」は、一覧作成時点の引用範囲や朱点が既存の項目と重なる可能性を示す。訂正後の範囲、追加した欄、同時に申請する候補どうしの重複は登録プレビューで再検査する。旧IDの統合や分割は自動で確定しない。
- 言海ではOCRを初期値にする。過去の校訂メモには要約も含まれる。原画像を読み、見出し、語義番号、異表記、補足を指定する。欄の追加は画像をクリック。分割は訂正前に文字の境目にカーソルを置いて「分割」を押し、両方の欄をそれぞれ選んで「枠を調整」で範囲を描く。語義が複数欄に続く場合は同じ語義番号を付ける。次コマを含む記録は「続き」で確認する。
- 節用集では朱点を含む全体の枠を確認し、独立見出しなら朱点と大字を「見出し」で囲む。傍訓は別の枠で囲む。略記、文字の帰属や語義の境界が不明なものは保留にする。
- 判定理由を記入し「目視確認して次へ」または ⌘+Enter で1件ずつ確定する。「次へ」だけでは確定しない。確定・保留はこのブラウザに保存する。編集中の入力はページを閉じると消える。作業の区切りで「判定を書き出す」を押す。「読込」は同じ版で使える。
- 辞林・大日本国語辞典・下學集・色葉字類抄の出力は担当者向けの校訂メモ。各資料の既存の校訂手順で扱う。

## 判定ファイルを検査する

```sh
.venv/bin/python -m scripts.scan_review check ~/Downloads/review-v108.json \
  --output .runtime/scan-review/check-108
```

判定表、画像、校訂記録のハッシュと出典座標を調べる。言海・節用集は登録用の追加データ、保留とほかの資料は `review-notes.json` に分ける。読みそのものの正誤は機械検査の対象外。再検査には別の出力先を指定する。

節用集の判定JSONで省略見出しを登録するときは、`word` に展開形、`abbreviation.printed` に原表記、`abbreviation.prefix` または `suffix` に補う文字を記録する。`abbreviation.exemplar` には同じコマの親見出しの原文 `quote` と出典の枠 `xyxy` を入れる。`frame` は朱点・見出し・親見出しを含め、`heading` は朱点と原表記を囲む。

## 複数の判定をまとめて登録前に確認する

```sh
scripts/preview-scan-review ~/Downloads/review-v108.json
```

言海・節用集の追加分を既存の全件判定表の作成時にメモリ上で合流させる。元の台帳を上書きせず、隔離DBでプレビューする。作業ディレクトリに `plan.jsonl` と `report.json` を保存する。競合や未採用の見出しがあるときは対象IDを表示して終了コード1を返す。元画像の切り出し記録は `DOT_GENKAI` で指定できる。

プレビューでは辞書に書き込まない。採用する追加分だけを校訂台帳に保存し、旧OCRの統合・分割を含めて[隔離登録と検証](editorial-registration.md)に進む。変更後は判定表を再作成して新しいハッシュを使う。

## AI校訂と歴史系UniDicの照合

次の例はv110の判定表を使用する。ローカルのNDLOCR-Lite、OpenCV、Metalと、登録に使用した歴史系UniDicの固定版を使用する。外部の認識サービスへの画像送信は行わない。

```sh
.venv/bin/python -m scripts.scan_review build 110 --auto --renderer metal
open .runtime/scan-review/v110.html
```

`--auto` は `--qa` と `--ocr` を含む。初期表示は「AI保留のみ」。保留項目でも確認できた品詞や読みを編集欄に反映する。訂正前の文字列と根拠は「訂正前と校訂案」で開く。ブラウザに自分の入力が残っている場合はそちらを優先する。「判定済み・未登録」はAIが判定した当該版の候補で、現在の公開状態を示すものではない。

- 言海は、独立した活字の名詞表示、読み、見出し、語義の位置と終端、以前の抜粋、出典重複を照合する。自動処理で一項にできるのは単純な一欄の語義に限る。複数欄、旧字や語義境界が不明な場合は理由を残す。
- 節用集は原画像の朱色・墨・余白の分布から、OpenCVのランダムフォレストで小字注記と独立見出しを分類する。コマを丸ごと分けた5分割の検査で、見出し票が5%以下の群に誤除外がなく、過去の記録に独立見出し扱いをしない旨または主朱点と重複させない旨がある場合にのみ除外候補にする。票数の割合は正答確率ではない。
- 辞林は既存の抜粋と二種類の再読が一致する一文字差を校訂メモに反映する。辞林・大日本国語辞典・下學集・色葉字類抄では、見出しと本文の登録境界は各資料固有のため、この処理では自動登録しない。
- [歴史系UniDic 2026.12の12辞書](unidic.md)の隔離DB登録版を固定したリリースIDと照合し、同一語形に属する表記・仮名形・品詞・活用・収録版を対応付ける。小書きの違いは区別して表示する。読みと表記が対応し、普通名詞一語彙素に絞れる場合、原画像の名詞表示と組み合わせて判定する。語彙素や現代字体で原字を上書きしない。照合データとその加工版は国立国語研究所「通時コーパス」プロジェクトおよび小木曽智信による CC BY-NC-SA 4.0。外部への配布時は元資料の出典・権利表示と加工内容を添える。

### 追加の画像判読

保留のうち、読み・品詞・見出し・本文が分かれ、同じ縦一欄に収まる言海の候補を、12件ずつ番号付きの原画像シートにする。

```sh
.venv/bin/python -m scripts.scan_packets sheets 110 .runtime/scan-review/columns-110
```

シートの画像を読めるAIが判読した結果を使う。1行に索引ID、読み、見出し（なしの場合は空欄）、原文語義の4列をタブ区切りで入れる。独立した名詞と確認できないもの、複数の語義や異体字の帰属が不明なものは書かずに保留する。次のコマンドはシートを自動的に外部AIへ送らない。入力済みの判読文を読み込み、原画像・判定表のハッシュ、索引、OCRまたは再読との一致を確認する。

```sh
.venv/bin/python -m scripts.scan_packets pack .runtime/scan-review/columns-110/manifest.json \
  readings.tsv .runtime/scan-review/vision-110.json
.venv/bin/python -m scripts.scan_review build 110 --auto --renderer metal \
  --vision .runtime/scan-review/vision-110.json
```

`--vision` は別途画像を判読した結果を補う。再実行する場合も判読済みの結果を指定する。ローカルモデルだけで同じ結果が出るわけではない。別の版に移るときも、元の校訂記録・画像・欄が一致し、既に処理済みでない項目だけを使う。

### 登録前の一括検証

生成時に表示される `.runtime/scan-review/ai-v版番号-識別子/` に、判定済みの `review.json`、全候補の根拠と保留理由の `evidence.jsonl`、内訳の `summary.json` が残る。AIの判定ファイルをブラウザの人手判定として読み込まない。校訂ルールやモデルが更新された場合は、一覧を再生成する。

```sh
scripts/preview-scan-review .runtime/scan-review/ai-v版番号-識別子/review.json
```

プレビューは登録を確定しない。AI校訂を採用する場合は、出典を含む追加分とAI判定の記録を保存し、従来の隔離登録と再照合を行う。

## 校訂から隔離登録・検索検証までの通し計測

このMacのv111で、すでに画像から判読した記録を使う例。

```sh
.venv/bin/python -m scripts.scan_review build 111 --auto --renderer metal \
  --vision .runtime/scan-review/vision-v109.json --rehearse
```

初回で別途判読した記録がなければ `--vision` とそのパスを省く。ローカルの自動判定で完結したものだけを試験する。版番号は現在の隔離DBで再照合済みの最新の版に合わせる。前版を並行作業で更新した場合、保持すべき項目が一致しなければ試験は停止する。原画像をAIで直接読んで `--vision` の入力を作る時間、既にキャッシュした認識結果の初回作成時間は、再実行の計測に含まれない。

判定表は前版のSHA-256と全候補の一意性を確認し、変更行だけを原資料から作り直す。他の行はバイト単位で照合する。DBでは隔離専用の接続とトランザクションで既存の登録処理を実行し、登録済みの項目と保存済みの台帳を確認する。追加対象の詳細・検索語形・検索結果と除外対象の非表示を匿名権限のSQL関数で確認する。試験中の変更は同一トランザクションの外から見えないため、PostgRESTと画面の検査は別工程。通常終了・異常終了のどちらでも試験の書き込みは取り消される。公開DBには接続しない。

既に作成済みの判定ファイルから開始する場合は以下のコマンドを使う。

```sh
scripts/register-scan-review 判定ファイル.json
```

結果は `.runtime/scan-review/run-*/result.json` に保存する。`status=rolled_back` は登録試験のみ。実際の隔離登録には、試験で得た判定表のSHA-256を明示して同じコマンドに `--apply SHA256` を加える。この経路は新規追補専用で、旧IDの変更・削除・想定外の追加や競合があればコミットしない。実際に採用する際は、校訂台帳への追記、版別の判定表と登録記録の保存、[匿名HTTPと画面の確認](editorial-registration.md)も行う。

版別の検証では、試験の `result.json` を `codex-registration-preview-v版番号.json` として保存し、適用時の `result.json` にある `receipt` を `codex-registration-applied-v版番号.json` として保存する。`scripts/verify-editorial` は、試験時の判定表と前版の照合記録を確認してから匿名HTTPを検証する。

### 言海の複数欄と抜粋を照合する

`--dictionary` の一覧で「言海・抜粋全文と一致」を選ぶ。各欄の元OCRと、キャッシュにある濃淡・二値の再読候補を組み合わせ、欄順を保って以前の抜粋の本文全体を復元できる経路を探す。本文の途中から一致したもの、二通り以上の切り方があるもの、語義番号が飛ぶもの、用例や注記の区切りを含むものは採用しない。表記と読みは見出し欄で別に照合する。再読は同じモデルによるため、多数決で確定しない。表示する語義案は原画像の確認用で、登録済み語義や転記欄を上書きしない。

### 言海の出典座標をコマごとに索引化する

原画像を確かめた語義・用例の矩形を元OCRに結び付けるとき、矩形ごとにOCRの全行を走査していた。同じコマでは、矩形から元OCRの行番号を引く索引を一度だけ作り、見出し・語義・異表記・用例から共用する。同一座標にOCR行が複数ある場合は行番号と元の文字範囲をすべて保持する。

570・594コマの21項、201断片を旧・新で交互に9回計測した。ハッシュが一致する出典記録を作る時間の中央値は2.659ミリ秒から0.519ミリ秒、5.12倍。これは出典の紐付け単体の計測で、原画の判読とDBの検証は別途実行する。 [計測データ](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-p570-p594-2319/position-benchmark.json)

585・599コマで原画校訂した20項の150矩形を使い、段をまたぐ「物差」の出典を二枚に分けた。元画像から切り出した150矩形の画素が一致し、20項の確認用JPEGは4.50 MBから3.48 MBに減った。「物差」単体では1.33 MBから0.31 MB。既存の段分割を使い、画像展開・切り出し・保存の所要時間は交互に9回ずつ測った中央値で67.6ミリ秒から63.1ミリ秒。 [原画の範囲と計測データ](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-p585-p599-2335/segment-sheet-benchmark.json)

### 言海の公開語義数を登録差分で更新する

本登録の開始時に公開件数の記録をロックし、今回変更する項目の語義数を読む。置換前の語義数を引き、登録する語義数を足す。承認済みのID以外が変更されていないことを同じ取引で検査する。登録前試験と本登録後の別接続では、記録した件数が公開全体の再計数と一致することも確認する。

言海16項に28語義を追加した実データで比較し、公開630,548項の語義数は両方式とも232,675だった。交互に7回ずつ測った中央値は全件再計数132.55ミリ秒、差分照合1.34ミリ秒で98.8倍。72・584コマの本登録17項・34語義でも差分更新を実行し、別接続で全体の232,743語義と一致した。 [計測データ](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/release-count-probe-0008/bench.json) [登録後の全件再計数](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-p72-p584-0009/global-after.jsonl)

### 大日本国語辞典5巻の候補位置を一括確認する

全巻の未登録候補を `scripts/export_dainihon_candidate_anchors.sql` で読み取る。出力JSONLを `.venv/bin/python -m scripts.index_dainihon_anchors <候補JSONL> <出力ディレクトリ>` に渡す。元OCRをコマ単位で開き、候補IDの座標、元の文字範囲、引用文字列を照合する。`--previous` に既存の位置台帳を渡すと、再現件数と差分も記録する。対象位置は `anchors.jsonl`、不一致や同じ位置で範囲が複数ある候補は `unbound.jsonl` に出力する。

5巻の本番スナップショットでは、未登録10,598候補の位置と原OCR引用が8.59秒で一致し、既存台帳の1,639件も全件再現した。新たに原画像を切り出した10コマ40候補から、見出しと語義を確認した37項・38語義を本登録した。3項に次コマの出典を付けた。たとえば「胚乳」は同じコマの次段に続く。隣接する「背日性」の既存詳細と出典は別接続で一致を確認した。 [全巻の位置照合](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dain-all-live-anchors-0039/summary.json) [原画像からの登録](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-all-0041/final/published-direct.json) [改頁の登録](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-joins-0049/final/published-direct.json)

次回のスナップショットには `--validated-index <照合済み出力ディレクトリ>` を渡せる。巻ごとに原OCRのバッチ、検証記録、候補の座標・引用文字列・文字範囲の一致を確かめる。一致する位置は再利用し、保留と新しく現れた候補を含む巻は元OCRを読み直す。未登録10,523候補を3回ずつ照合した中央値は8.09秒から0.39秒で、照合結果のJSONLは完全一致した。引用を変更した試験では該当巻を読み直して不一致を保留し、候補を削除した範囲も出力から除いた。本番で21項を登録した後は0.41秒で再集計し、登録済みのIDだけが残件から外れた。 [比較試験](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dain-anchor-reuse-0124/comparison.json) [本登録後の残件](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0134/dain-anchors/summary.json)

### 下學集の初回照合から既照合の朱点を外す

`scripts.rank_kagaku_red_marks` に、照合済みの `packet.json` を `--reviewed-packet` で渡せる。複数の照合記録を渡すと、コマ・原画像のSHA-256・朱点座標が一致する箇所を初回照合の一覧から外す。保留した朱点は元の記録と全巻照合に残る。同じコマの参照画像が変わった場合は、新しい画像の位置として扱う。

全巻台帳を本番から再作成した後の上位24箇所には、以前に照合した朱点が19箇所含まれた。既照合38箇所を除外する処理は0.81秒で終わり、次の上位24箇所はすべて初回照合になった。この便から20見出し・原文語義4件を本登録し、原画像出典と匿名検索を検証した。 [朱点の重複比較](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-all-marks-0108/dedupe-comparison.json) [本登録の検証](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-all-marks-0108/final/published-direct.json)

### 節用集の旧式登録から朱点の位置を確かめる

旧式の原画像登録で朱点の位置欄が空の場合は、`scripts.check_setsuyo_legacy_markers` に公開詳細のJSONLを渡す。抽出IDで朱点原簿を引き、固定原画像の切り出しと引用座標を照合する。本番の重複検査で補足位置を使う際は、確認時の公開詳細とDBの現行詳細が完全に一致することを条件にする。18コマの既登録「讓」と「厭」を照合し、別位置の新規候補を同じ重複検査で確認した。 [位置の検証記録](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-holds-dense-0122/old-mark-proofs.json)

### 下學集の匿名検索を同じ実行計画で確認する

下學集の登録前後の匿名確認では、照会トランザクション内で汎用実行計画を使う。見出し・傍訓・語義の検索関数とページ送りを同じ条件で呼び出し、本番の設定は変更しない。

原画で確認した33項・64検索を3回ずつ比較し、詳細・結果のID・ページ送りが全件一致した。中央値は7.44秒から0.40秒で18.8倍。大日本国語辞典35項・102検索では従来の計画の方が速かったため、下學集だけのバッチに適用する。 [比較計測](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0152/public-search-plan-comparison.json)

### 大日本国語辞典の改段先を補助画像にする

主画像と一緒に別の段や頁の出典候補も開く。以下のコマンドには、候補選定のJSON、主画像のパケット、取得済みの原画像台帳、補助出力先を渡す。

```sh
.venv/bin/python -m scripts.render_dainihon_continuations \
  selection.json packet.json source.json continuations
```

主画像から外れた引用について、原OCRの文字範囲と原画像の照合記録を確認し、近接する範囲をまとめて切り出す。補助画像ごとの原画座標・切り出し画素のSHA-256・引用を保存する。画像が無い頁や引用が一致しない箇所は保留に記録する。

5巻38候補で、主画像に入らなかった35引用を補助画像6枚にまとめるのに0.36秒かかった。実際の原画照合で採った「敎育召集令狀」「敎育學」「地廻船」の改段先を検出できた。候補の引用に別項が混ざる場合もあるため、補助画像は見出し境界の照合に使う。 [切り出しの照合記録](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-all-0200/extra-windows-final/continuations.json) [引用変更の試験](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-all-0200/extra-windows-tamper/continuations.json)

### 節用集の旧式朱点を本番の候補から調べる

登録前の判定表から、同じコマの既存朱点と重なる箇所や旧式の位置欄が空の公開項を調べる。公開詳細を照会した接続は読み取り専用にし、位置欄が空の項は朱点原簿・原画像・登録時の切り出しを突き合わせる。

```sh
.venv/bin/python -m scripts.check_setsuyo_legacy_markers \
  packet.json old-mark-proofs.json --review review.json --conflicts conflicts.jsonl
```

18コマの「讓」「厭」と56コマの「樣」で、既存の位置証明とバイト単位で一致した。版225の5見出しでは旧式の位置補足は0件で、引き続き本番取引内でも既存項との重複を検査した。 [過去2便の再照合](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-marker-probe-0229)

### 言海の後続欄を原画像で開く

既存の `packets.json` の照合範囲から、印刷順に後続の欄を切り出す。原OCRの文字・座標と原画像の受領記録を確認し、最後の欄を越える場合は固定済みの次コマを参照する。本文の帰属は原画像で判定する。

```sh
PYTHONPATH=.:etl .venv/bin/python -m scripts.render_genkai_review_context \
  packets.json continuation-context --slots 57202 57203 57204 57206 57207
```

572コマの保留5項で、8枚の照合画像を0.156秒で生成した。末尾と次の見出しを含む27箇所の原OCR座標を照合し、切り出した画像のハッシュを検証した。原OCRの改変はエラーになった。「むくむくと」の第三義と「六指」の573コマに続く語義を含め、5項8語義を既存IDで本登録した。 [切り出し記録](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-p568-p572-0232/auto-context-checked/context.json) [公開の確認](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-p572-continues-0249/verified.json)

### 大日本国語辞典の既存出典を照合前に確認する

選定済みの候補と切り出し窓を、読み取り専用の本番DBで照合する。同じ資料・コマの原OCR引用と範囲が一致した箇所について、重なる公開IDと見出しを出力する。本文候補の範囲とその周辺は別々に表示し、見出しの帰属は原画像で判定する。

```sh
PYTHONPATH=.:etl .venv/bin/python -m scripts.check_dainihon_candidate_owners \
  selection.json source-owners.json --packet packet.json
```

40候補959範囲を0.69秒で照会し、「上薰」のOCR案に混入した「上差箭」の引用を特定した。「上揃」と「上差箭」の公開IDを維持してそれぞれの本文を訂正し、「上薰」を独立登録した。次の48候補1,398範囲は0.90秒で照会した。 [重複照会](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0317/dain-window-owners.json) [上薰の本番確認](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dain-uhataki-split-0313/published-joined.json)

現在の処理は出典とコマの複合索引で候補を絞り、原OCR引用と文字範囲を照合する。索引のない環境でも同じコマと引用範囲で照会できる。同じ本番スナップショットで両経路を交互に7回測定した。1,652範囲の中央値は0.908秒から0.483秒、1,789範囲は1.008秒から0.593秒に短縮し、重複の相手と不一致の一覧は全回一致した。 [出典検索の比較計測](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-1030/owners-benchmark.json)

改頁先が当日の画像一覧にない場合は、`scripts.render_dainihon_continuations` の `--cached-originals` に原画像のキャッシュを渡す。指定コマの受領記録と原OCRが合えば画像を切り出せる。48候補で別コマ2枚を検証し、25枚186引用を0.86秒で生成した。 [改頁先の記録](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-all-0319/continuations-complete/continuations.json)

### 朱点の近接と活字の改ページ

下學集の照合シートには、外側の矢印に加えて対象の朱点を囲む青い隅印を表示する。原スキャンと切り出しのハッシュは、隅印を描く前の画像で計算する。節用集の同じ10箇所で試したところ、近接する朱点を区別しやすくなった一方、傍訓と大字の読みに不一致が残った。採録は固定原画で確かめた字形と範囲に基づく。77コマの「襖」候補は左偏と傍訓の精査を要するため公開保留。 [77コマの照合記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0354/setsuyo-77-hold.json)

大日本国語辞典の新規63候補では、原OCRから出典1,652範囲の既存所有者を1.02秒で照合し、コマをまたぐ89引用の補助画像14枚を0.87秒で作成した。原画で確認できた26項・28語義を先行登録し、項目詳細26件と匿名検索76件が一致した。 [既存出典照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-all-0346/source-owners.json) [公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-all-0346/first/published-direct.json)

### 再保留した見出しの再照合

節用集で隔離登録から保留に戻した朱点も校訂シートに表示する。確定できた項目は、前版の保留理由と詳細ハッシュを確認し、新しい原画像の判定を差分へ反映する。95コマの障碍には既存の公開IDと照合して傍訓シヤウゲを追加し、96コマの礼は同じ五常の四項と別の朱点を持つことを確かめて本登録した。 [v231の本番検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-registration-hold-markers-0416/published.json)

出典の重複検査では、相手の公開IDに加えて衝突した引用・矩形・コマ・入力フィールドを返す。下學集43コマでは、睨の「二字ノ」「義同」の二つの余白が矛の矩形と重なっていた。原画像で注記の字端を確かめて既存IDを訂正し、別朱点の矛（ム）を本登録した。 [衝突範囲の出力](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-all-marks-0354/conflict-evidence.json) [両項の公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-yari-split-0414/published-correction.json)

大日本国語辞典の次の74候補では、既存出典との照合を1.48秒、コマをまたぐ71引用の補助画像13枚の作成を0.81秒で実行した。先行20項を本登録し、112コマの「いかいか」は副詞と既存の感動詞の出典を別の矩形で確認した。 [出典照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-all-0411/source-owners.json) [先行20項の公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-all-0411/first/published-direct.json)

### 出典が競合する候補を登録前に振り分ける

原画像照合済みの承認ファイルを `scripts.register_facsimile_review` の `--partition` に渡すと、照合先のDBで候補ID・見出し・読み・出典範囲をまとめて検査する。競合がなかった項目の承認ファイルは元のファイルと同じディレクトリに作り、原画の参照先を維持する。同じ束の項目同士が競合した場合は両方を保留する。登録時にも同じ出典検査を取引内で再実行する。

大日本国語辞典12候補の検査では、斗桶と品詞の出典が重なった土桶船を1件保留し、11項を0.96秒で取り出した。187コマを開き直し、斗桶に誤って付いていた品詞と参照先を正しい出典から分け、斗桶の公開IDを維持して土桶船を独立登録した。下學集45候補では1.21秒で既存の椎を1件特定し、44見出し・4語義を本登録した。 [大日本の競合判定](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-all-0411/third/conflict-partition.json) [斗桶と土桶船の公開確認](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dain-to-oke-split-0446/published-joined.json) [下學集の公開確認](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-all-marks-0442/publication/published-direct.json)

旧IDから転送を受ける項も、承認した公開IDへの追補なら同じ出典を更新できる。「なんにも」の本登録後に、同じ承認データで既存項の追補は通り、新規登録は重複で止まることを確認した。 [旧ID転送の重複検査](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-1030/dain/nan/redirect-replacement-check.json)

### 大日本国語辞典の確認票は必要な画像領域を展開する

コマごとに見出しの座標を検証してから、確認票で使う領域だけを展開する。既存のJPEG切り出しが使えない画像はPillowで処理する。変更前後を交互に5回ずつ計測し、8コマ45候補は0.222秒から0.166秒、32コマ155候補は1.165秒から0.946秒になった。原画像・座標・原OCR範囲を含む確認票のJSONと、すべてのJPEGがバイト単位で一致した。更新後の処理で、次の12コマ60候補を0.607秒で抽出した。 [比較計測](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0143/performance/benchmark.json) [次の確認票](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0200/dain/summary.json)

### 段と見開きの境界も確認票に出す

大日本国語辞典の確認票生成で `--edge-context` を付けると、見出しの原OCR範囲を起点に文字列順と座標が大きく切り替わる箇所を探し、続きの候補画像を出す。同じ画像範囲を参照する候補は一枚にまとめ、各候補との対応・座標・画像ハッシュを `edge-context.json` に保存する。補助画像を見て見出しの帰属と続く本文を確認する。

60候補で検証し、採録した続き7箇所が補助画像に入った。通常の確認票12枚と候補一覧は追加機能の有無でバイト単位に一致。次の14コマ58候補では、補助画像12枚を含め0.60秒で用意できた。 [原画像範囲の検証](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0200/edge-verification.json)

本文と改段先の画像範囲を先に求め、同じJPEGをコマごとに一度だけ展開する。変更前後を交互に7回ずつ測った中央値は、36コマ109項で1.112秒から1.026秒、60コマ120項で0.771秒から0.711秒になった。候補一覧、出典範囲、JPEGを含む151ファイルが全回バイト単位で一致した。 [比較計測](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0530/decode-alternating.json)

### 見出しより上にある語義を確認票に含める

縦書きの辞書では、見出しの直後の語義が左隣の列の頭に続く。近くの長いOCR列の上端が揃う位置から段頭を推定し、主画像を上に広げる。34コマ107項で検証し、80項の表示範囲を拡張した。全項の公開ID・原画像ハッシュ・見出し出典と、改段用の補助画像の記録が一致した。確認票生成を変更前後で5回ずつ測った中央値はいずれも約1.08秒。 [比較計測と出典照合](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0403/row-proof.json)

### 出典を移した直後に重複検査を繰り返す

重複検査で使う一時表を、結果を取り出した時点で削除する。言海で旧項目に混ざったOCR範囲を移す際、移動前と直後の検査を同じ取引で実行した。「ぶ」「ぷ」の4範囲を既存の索引へ移し、公開3項と匿名検索8件を照合した。節用集の朱点でも、同じ取引内の2回の検査で同じ競合を検出した。 [本登録と再実行の検証](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0424/evidence.json)

### 下學集で左右の官職名が大字を共用する場合

同じコマで「左」「右」の各朱点から引き線が一つの大字列に合流するときは、見出しの出典を左右の一字と共用部分の二つに分ける。既存の共用部分の公開IDと詳細のハッシュを `shared_heading` に記録する。登録時に両方のOCR範囲を照合し、共用部分の文字範囲・座標・コマが現行の公開出典と一致した場合に限り、新しい左右の一字を出典の重複検査にかける。公開詳細には共用部分への引用も保存する。

22コマで左京大夫・右京大夫・左近衞大將・右近衞大將を本登録し、4朱点を確認済みとした。既存の近衛大将と東宮学士は出典枠を原画像に沿って限定した。 [本登録と出典の検証](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0226/kagaku-original/offices-published.json)

### 改段先の朱点は見出しの出典を順に照合する

下學集「生蘇味」は、段末の「生」と次段頭の「蘇味」が一つの見出しを構成する。次段の朱点を記録するときは、候補の出典だけでなく見出し全体の引用を読む順で固定する。現在公開されている引用一覧と一致し、連結した文字列が見出しに一致するときに改段先の朱点を確定する。引用の一部の欠落、順序の変更、文字の改変はすべて保留になることを試験した。 [改段先の本番検証](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0239/kagaku-final-near/su-published.json)

### 既存見出しに確認済みの傍訓を追補する

節用集では、本登録済みの見出しの出典記録と原画像のハッシュを照合し、読みが保留の項目に傍訓だけを追補する。大字の引用と公開IDを保持し、傍訓の座標を別に記録する。既存の読みを上書きせず、競合のある出典は保留にする。8項で本登録し、見出しと読みの匿名検索を確かめた。 [本登録の検証](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0603/ruby/published.json)

現行の不足フィールド抽出では公開詳細の部分索引を使う。同じ本番読取スナップショットで全件走査と各7回比較し、1,289項の順序と内容が全回一致した。抽出時間の中央値は6.151秒から0.444秒になった。 [実行計画と比較計測](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0603/pending-explain.json)

### 採録したOCR行だけ登録用に展開する

同じコマの判定が使う行番号をまとめ、登録データに必要な原OCRの文字範囲と座標だけを展開する。大日本国語辞典78候補で52,362行から269行に絞り、引用抽出の中央値は0.216秒から0.173秒になった。11回とも引用の文字列と座標が一致し、登録に使った承認ファイルもバイト単位で一致した。 [比較計測](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0742/dain/fragment-benchmark.json)
