# 辞書の校訂・登録の分担台帳

### 09:43 JST 出典競合の検査を高速化

公開DBに 057・058 の索引を並行作成。共通処理は巻とページで候補を抽出してから、原OCRの範囲と画像の座標を検査する。索引未導入の環境では従来の検査を使う。下學集の3バッチは既存19項に19語義を追補し、公開詳細19項・匿名検索52件が一致した。担当分と重複計上しない。[下學集の照合記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0925/kagaku-verified.json)

4辞書7バッチの通常登録・追補で競合先と根拠を比較し、14条件で一致。言海100ページでの検査は2.54秒から0.37秒になり、競合7,201件が一致した。[比較記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/register-audit-0930/comparison.json) [広範囲の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/register-audit-0930/wide.log) [ETLテスト](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/register-audit-0930/final-tests.log)

新しい出典付け替えは scripts.reassign_publication.write_reassigned_owners を使用。下學集の承認用データは scripts.supplement_facsimile_fields.save_approved_fields で原画像の検証を通してから保存する。

### 09:41 JST 大日本国語辞典・言海・下學集の本登録

Codexが大日本国語辞典の42項に46語義を追補。うち8項は別の公開見出しに混じった引用を原画像に従って分離した。元の8公開IDと残りの出典を保存し、匿名取得の詳細50件と検索152件を再確認。復元120コマ組の担当残りは58項。

言海192コマの「聞蕩」「ききとれる」に索引語義を補った。「きく」に混じった4原OCR引用を分離し、本来の6語義・旧ID転送を確認。下學集は全公開見出し3,015項と小字の位置から302行を抽出し、原画で確定した19項の語義を追補。同じ抽出で残った212見出しをCodexが担当する。

09:41:52 JSTの本番残数は大日本334語義欄、言海375項、節用集154朱点。下學集の語義空欄は2,836項で、原本に本文がない項目も含む。 [公開集計と照合記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0925/progress-proof.json) [大日本の匿名照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0925/dain-verified.json) [言海の匿名照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0925/genkai-verified.json) [下學集の匿名照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0925/kagaku-verified.json)

### 09:22 JST 確定欄の本登録と匿名検索の短縮

09時台のここまでに、Codexが大日本国語辞典の既存80項に99語義を追補。既存ID80件と匿名検索258件を再照合した。次便の原画120コマは取得済み証跡のSHA-256で7.214秒で復元し、146項の確認票は1.483秒で作成。追加47項を反映し、この確認票の残り99項はCodexが引き続き担当する。

言海は「功」と「惡意」の索引2項に原義を追補し、「いさをし」の誤帰属を訂正。旧OCRのID4件を各索引項に転送し、惡意の異表記「悪意」と従来の現代語義の下書きを保持。匿名詳細3件と検索13件を照合した。

09:22:33 JSTの本番残数は大日本376項、言海377項、節用集163朱点。Dotの節用集は公開見出し7,349項を本番で確認。

大日本国語辞典の一字見出しを含む匿名検索56件の中央値は2.69秒から0.17秒。公開詳細・検索結果・到達ページが一致。ETLテスト903件のうち900件成功、3件スキップ。 [公開件数と出典](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0914/progress-proof.json) [大日本の匿名照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0914/dain-verified.json) [言海の匿名照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0914/genkai-verified.json) [検索の比較計測](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0914/bench-search.json)

### 09:11 JST 大日本国語辞典と言海の本登録

Codexが大日本国語辞典の120コマ組から33項・38語義を追補。内訳は先行31項と追加2項。旅團司令部は語義の原画座標を訂正、井筒は脱落した原文を補い、いずれも元の公開IDを維持。競合した鎧付は保留。この組の残り31件はCodexが担当する。

言海97コマで名詞「功」に語義を補い、形容詞「いさをし」の二語義を訂正。両索引IDと検索語形を維持し、旧OCRの二つの転送を原文上の各項へ結び付けた。09:10:56 JSTの本番残数は大日本423、言海378、節用集の朱点175。 [大日本の追補](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0847/dain/publish-e.log) [出典の訂正](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0904/dain-repair/published.json) [言海の移管](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0904/genkai/published.json)

### 09:00 JST 7辞書の公開件数

09:00:13 JSTの公開DBを取得。原OCR取得済みは7辞書・5,532コマ。

| 辞書 | 原画像で確認した範囲 | 公開登録済み／対象総数 | 保留・残件 |
|---|---|---|---|
| 大日本国語辞典 | 五巻の旧未登録OCR候補751／751件を判定済み | 語義付き120,609／既登録見出し121,065 | 公開語義空欄456項、うち旧保留フラグなし109項 |
| 言海 | 一次校訂9,012／9,012候補 | 語義付き39,030／39,409 | 語義残379項 |
| 辞林 | 全巻の確定集計8,080〜8,209／31,934候補 | 38,456／全巻の目標総数は未集計 | 公開語義空欄0項 |
| 色葉字類抄 | 全巻の確定数は未集計 | 4,473項（原画像由来3,213、公開翻刻1,260）／全巻の目標総数は未集計 | 傍訓追補は下の担当別集計 |
| 育徳財団本節用集 | 8,319／8,498朱点 | 7,333見出し | 朱点保留179箇所 |
| 下學集 | 3,343／3,343朱点を判定 | 3,015／全巻の目標総数は未集計 | 全巻調査で原画像優先0箇所、帰属未確定0箇所 |
| 類聚名義抄 | 固定版10／10巻 | 32,607／32,607 | 0項 |

辞林の親候補は公開IDへの対応が3,213／26,478件、未対応23,265件。

8時台のCodexは、大日本国語辞典の既存261項を追補・訂正し、新規0項を登録。言海は索引31項の語義を登録。辞林0項、色葉字類抄0項、節用集0項、下學集1項を本登録した。全辞書の既存項の追補・訂正は263項。

Dotは大日本国語辞典の既存5項に語義を追補。本登録した新規項目は大日本国語辞典0項、言海の語義0項、辞林0項、色葉字類抄0項、節用集28項、下學集39項。既存項の追補・訂正は7項。
 [7辞書の公開集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261230-0900.md) [件数と出典の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-source-proof-20261230-0900.json)

### 08:57 JST 大日本国語辞典147項、言海13項を本登録し下學集の全朱点を再照合

大日本国語辞典は原画220コマを受領記録から復元し、147項に170語義を追補。隣接項の引用を分離した12項は旧本文と公開IDを保持した。公開語義120,609／121,065項、空欄456項。100コマ便の保留は9項。120コマ便の次の確認範囲は64項。 [100コマ便の保留](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0834/active-scope.json) [120コマ便の次の範囲](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0847/active-scope.json)

言海は「目切・目付・愛子・滅」と「無・六」など13索引の語義を本登録。旧9 IDの全文・引用・検索形を保存し、正しい索引への転送を検証した。語義付き39,030／39,409項、残379項。公開詳細172項、匿名検索540件、原OCR引用728範囲、原画だけで転写した2範囲が一致。 [本番照合の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0834/evidence-closeout.json)

下學集はDotの最終便を含めて、本番の公開3,015項から全3,343朱点の判定を独立に再現し、朱点保留は0箇所。8時台のDotの新規39見出し・既存訂正2項の匿名照合も完了。公開詳細には読み欄空欄1,332項、語義欄空欄2,855項がある。節用集はDotの直近28新規項の匿名検索を確認した。 [下學集の全朱点照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0834/kagaku-closed/summary.json)

### 08:31 JST 二便の大日本国語辞典・言海・下學集を本登録

大日本国語辞典は原画120コマを既存の受領記録から復元し、99項に114語義を追補。過物・淸吏・詩的は隣接する旧項から誤引用を分離した。二便の保留21項は担当範囲に保存。公開語義120,462／121,065項、空欄603項。 [第1便の保留](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0802/active-scope.json) [第2便の保留](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0821/active-scope.json)

言海は18索引に21語義を本登録。旧12 IDの全文・出典・検索形を保存して転送し、物憂と他動詞「止」は旧現代語義と活用形5件を保存した。語義付き39,017／39,409項、残392項。

下學集は「啘」を新規登録。Dotの同じ時間帯の27見出しは別の公開IDとして匿名再検証した。小字・句読点の重複判定2箇所を一度だけ数え、全3,343朱点中3,329判定済み、残14箇所、公開3,003項。節用集の既存承認16項は匿名検索24件と一致。 [朱点集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0802/kagaku-closeout/summary.json) [Dotの27項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/hourly-20261230-0900/dot-kagaku-preflight/verified.json) [節用集の再照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0802/setsuyo/already-published.json)

今回の本登録・訂正123公開詳細、匿名検索399件、原OCR引用494範囲を照合。9時集計は全辞書の件数と下學集の出典を一つの本番スナップショットで取得する。 [本登録の最終証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0802/evidence-final.json) [同時取得の試験結果](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0802/hour-counts.csv)

### 08:00 JST 7辞書の公開件数

08:00:21 JSTの公開DBを取得。原OCR取得済みは7辞書・5,532コマ。

| 辞書 | 原画像で確認した範囲 | 公開登録済み／対象総数 | 保留・残件 |
|---|---|---|---|
| 大日本国語辞典 | 五巻の旧未登録OCR候補751／751件を判定済み | 121,065／全巻の目標総数は未集計 | 公開語義空欄707項、うち旧保留フラグなし211項 |
| 言海 | 一次校訂9,012／9,012候補 | 語義付き38,999／39,409 | 語義残410項 |
| 辞林 | 全巻の確定集計8,080〜8,209／31,934候補 | 38,456／全巻の目標総数は未集計 | 公開語義空欄0項 |
| 色葉字類抄 | 全巻の確定数は未集計 | 4,473項（原画像由来3,213、公開翻刻1,260）／全巻の目標総数は未集計 | 傍訓追補は下の担当別集計 |
| 育徳財団本節用集 | 8,291／8,498朱点 | 7,305見出し | 朱点保留207箇所 |
| 下學集 | 3,298／3,343朱点を判定 | 2,975／全巻の目標総数は未集計 | 全巻調査で原画像優先42箇所、帰属未確定3箇所 |
| 類聚名義抄 | 固定版10／10巻 | 32,607／32,607 | 0項 |

辞林の親候補は公開IDへの対応が3,213／26,478件、未対応23,265件。

7時台のCodexの本登録は、大日本国語辞典0項、言海の語義14項、辞林0項、色葉字類抄0項、節用集0項、下學集0項。既存項の追補・訂正は185項。

Dotの本登録は、大日本国語辞典0項、言海の語義0項、辞林0項、色葉字類抄0項、節用集0項、下學集0項。既存項の追補・訂正は54項。うち大日本国語辞典の語義追補は54項。
 [7辞書の公開集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261230-0800.md) [件数と出典の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-source-proof-20261230-0800.json)

### 07:59 JST 大日本国語辞典の語義追補3項

拡大した原画でからめる・木地鉢・劍帶の4語義を追加。大日本国語辞典は同じ担当範囲で計81項・90語義を本登録し、11項を保留した。言海4項と隣接項目の訂正を含め、公開詳細88項、匿名検索269件、出典321範囲を確認した。 [最終の本番照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0742/evidence-final.json) [保留範囲](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0742/active-scope.json)

### 07:56 JST 大日本国語辞典78項と言海4項の本登録

大日本国語辞典は既存原画90コマから92候補の照合票を1.08秒で作成し、78項に86語義を追補。思廻・食逸のOCR引用が付いていた思睦・食放題の公開IDを保持し、旧全文と移した引用を保存した。担当範囲の原画境界や字形が残る14候補を保留。公開語義は120,355／121,065項、残710項。

言海はかなぐる・鐵扱・風韻・笛を本登録。笛の段またぎを確認し、旧「風題」IDから風韻に転送できることを確認した。かなぐつに混入した2項の出典を分離し、残りの引用を保持。語義付き38,999／39,409項、残410項。

公開詳細85項、匿名検索260件、本文引用308範囲を照合。 [本登録と検索確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0742/evidence.json) [確認票と座標](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0742/dain/summary.json) [保留範囲](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0742/active-scope.json)

### 07:38 JST 大日本国語辞典54項と言海6項の本登録

大日本国語辞典は54項に58語義を追補。寒九雨・近所合壁・あでうの出典を隣の旧項から分離した。公開語義空欄は810項。今回担当した79件のうち25件は保留中。馬獨活・かはらふぢ・黑支度の旧OCR項は、残る引用の公開先を確認できるまで分離保留。

言海は宅神・軈・芽出・幼心・をさなし・幼名を本登録。名詞「芽出」の語義が入っていた形容詞「めだし」を原画で訂正し、両項の検索形と旧IDの転送先を修正した。語義付き38,995／39,409項、残414項。

下學集の「七死脈」は71・72コマにまたがる見出しを保持して、72コマに列記された七語を追補。公開詳細65項、匿名検索207件、原OCR引用453範囲、七死脈の原画2範囲を照合した。 [本登録・出典・検索の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0716/evidence.json)

### 07:14 JST 大日本国語辞典・言海・下學集の原画照合

大日本国語辞典は36項に41語義を追補。一日千秋・大北方・大筈者の出典3範囲を旧項から履歴付きで分離し、「書立」の改欄箇所を「目錄書。」に訂正。公開語義空欄は887項。

言海の高料・密封・滅相・割前を本登録。旧公開ID2件の転送と旧詳細の保存、既存の別項からの出典7範囲の付け替えを確認。語義付き38,989／39,409項、残420項。

下學集70コマの十善に、続く細字の語義を原画像から追補。旧承認に語義保留の欄がない項も、旧承認のSHA-256・既存ID・原画出典を固定して追補できるようにした。

公開詳細46項、匿名検索140件、原OCR引用333範囲を照合。 [本登録・出典・検索の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0701/evidence.json)

### 07:04 JST 本登録の処理時間と選考順

06:56作業分の大日本国語辞典は、既存の原画像60枚を0.52秒で照合して121項の校訂票を作成。最初の2バッチは23項25語義、匿名検索69件を再確認した。担当者の集計に含める。[公開詳細と検索の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/register-audit-0655/verified.json)

次回の接続には priority-editorial-0656/dain/local_db.py を、集計には scripts.editorial_counts.sense_counts_sql を利用できる。全件集計では空配列と欠損を分け、登録後の集計と毎時報告で同じ条件を使う。[接続の実測](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/register-audit-0655/measure.log) [集計の比較](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/register-audit-0655/check_counts.log)

大日本国語辞典のページ索引は、全巻の原本照合を通したバッチだけに適用する。データ更新時は通常の全巻読み込みに戻る。索引を作り直すにはリポジトリ直下で `PYTHONPATH=.:etl .venv/bin/python -m scripts.review_page_index` を実行する。[全2,749ページの一致と所要時間](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/register-audit-0655/pages.log)

### 07:00 JST 7辞書の公開件数

07:00:16 JSTの公開DBを取得。原OCR取得済みは7辞書・5,532コマ。

| 辞書 | 原画像で確認した範囲 | 公開登録済み／対象総数 | 保留・残件 |
|---|---|---|---|
| 大日本国語辞典 | 五巻の旧未登録OCR候補751／751件を判定済み | 121,065／全巻の目標総数は未集計 | 公開語義空欄932項、うち旧保留フラグなし228項 |
| 言海 | 一次校訂9,012／9,012候補 | 語義付き38,985／39,409 | 語義残424項 |
| 辞林 | 全巻の確定集計8,080〜8,209／31,934候補 | 38,456／全巻の目標総数は未集計 | 公開語義空欄0項 |
| 色葉字類抄 | 全巻の確定数は未集計 | 4,473項（原画像由来3,213、公開翻刻1,260）／全巻の目標総数は未集計 | 傍訓追補は下の担当別集計 |
| 育徳財団本節用集 | 8,291／8,498朱点 | 7,305見出し | 朱点保留207箇所 |
| 下學集 | 3,298／3,343朱点を判定 | 2,975／全巻の目標総数は未集計 | 全巻調査で原画像優先42箇所、帰属未確定3箇所 |
| 類聚名義抄 | 固定版10／10巻 | 32,607／32,607 | 0項 |

辞林の親候補は公開IDへの対応が3,213／26,478件、未対応23,265件。

6時台のCodexの本登録は、大日本国語辞典0項、言海の語義8項、辞林0項、色葉字類抄0項、節用集0項、下學集1項。既存項の追補・訂正は306項。

Dotの本登録は、大日本国語辞典0項、言海の語義0項、辞林91項、色葉字類抄0項、節用集0項、下學集0項。既存項の追補・訂正は14項。うち大日本国語辞典の語義追補は14項。
 [7辞書の公開集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261230-0700.md) [件数と出典の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-source-proof-20261230-0700.json)

### 06:54 JST 大日本国語辞典の第2便と節用集傍訓

第2便は60コマから56項67語義を本登録。桔梗結で原OCRに欠けた「の」を原画像どおり追補し、果報負の出典1範囲を果報者から履歴付きで移した。2便の合計は大日本国語辞典110項126語義。公開語義空欄は941項。2便で残る10項は引き続き保留。

節用集は23コマの誓文「チカゴト」、58コマの莖立「クヽタチ」を既存IDへ追補。果李は原画像に沿って出典枠の上余白を除いた。

2便と関連する公開詳細121項、匿名検索367件、原OCR引用554範囲が一致した。 [公開・検索・出典の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0644/evidence.json)

### 06:50 JST 大日本国語辞典の画像復元と登録検査

06:44作業分の最初の3バッチは桔梗結の後続訂正を含め、48項56語義、匿名検索148件を再確認。担当側の登録数と重複して数えない。[匿名検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/register-audit-0639/verified.json)

次回の復元は priority-editorial-0644/restoration/restore.py の選定処理を使用。未選定の手元の原画像を優先し、過去の候補は優先度だけ下げる。実データで通信を止めた試験では60枚の選定と照合に0.375秒。全枚取得が必要な回は引き続き通信待ちがあり、06:44は60枚28.96秒。[手元の画像の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/register-audit-0639/local-summary.json)

校訂票と拡大票は同じページからまとめて作る。登録時は保留で再度照合対象になった旧項を検査し、DBのスナップショットが変化した場合は全体を再検査する。[再検査の実測](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/register-audit-0639/recheck_final.log)

### 06:42 JST 大日本国語辞典と言海588コマ

大日本国語辞典は復元した60コマのうち54項に59語義を追補した。炊殿・かまつか・甘露餅・草毟で旧項に混入した出典4範囲を履歴付きで分離し、公開語義空欄は1,008項。復元画像で確認できなかった6項は原画校訂を保留した。

言海588コマのモルモツト・漏洩を本登録。旧「もる」の3語義に混在していた9範囲を分離し、旧公開IDとその履歴を保持した。語義付き38,985／39,409項、残424項。

今回の公開詳細61項、匿名検索185件、原OCR引用319範囲が一致した。登録前の試験と適用は `--preview-and-apply` で通し、原画と承認の読み込みを一度にした。 [本番・照合・計測の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0633/evidence.json)

### 06:38 JST 登録処理の更新

06:33作業分の言海2項と旧項1件、大日本国語辞典の最初の2バッチ43項で匿名詳細46件・検索141件の成功を確認。件数は各担当の登録分に含む。[本登録の検証記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/register-audit-0624/applied.json)

言海の次バッチは06:33の genkai/split.py と promote.py を参照。履歴保存と索引更新は scripts.genkai_registration_batch.promote_index に集約。節用集・色葉字類抄の匿名検索は scripts.verify_published_search と scripts.register_facsimile_review で実行計画を切り替える。原画像の出典競合は節用集で8ページ以上のときだけ巻単位に切り替え、大日本国語辞典はページ単位を維持する。[匿名検証の実測](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/register-audit-0624/final_live.log) [出典検査の実測](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/register-audit-0624/pages.log)

### 06:29 JST 5辞書の原画照合を本番へ反映

大日本国語辞典55項に66語義を追補。典殿・船方・圓熟で旧項に入っていた引用3範囲を元の履歴を保持して分離した。鰯汁は190・191コマにまたがる語義を確定。公開語義空欄は1,062項。

言海の碼・兒と589コマの谷・八・乎・耶を本登録。旧「囹」の21引用範囲を4項に配分し、旧公開IDは谷への転送と全履歴を検証。語義付き38,983／39,409項。

節用集は傍訓8項を既存IDへ追補。色葉字類抄は加護・草子の傍訓を追加し、降伏・笄子の出典枠を原画に沿って限定。下學集は改欄を含む上表の見出し・傍訓・語義を本登録し、朱点保留45箇所。

公開詳細78項、匿名検索236件、原OCR264範囲が一致。 [本番登録・出典・検索の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0603/evidence.json)

### 06:22 JST 大日本国語辞典の選考漏れ119項を完了

旧キャッシュのまま再選考から外れた119項すべてに162語義を本番登録。七襲・紙變・いつつしに混入した出典も原画像で切り分けた。既存IDを維持し、鎺金の読みを「はばき-がね」、夜畫の表記を「夜晝」に訂正。匿名詳細122項一致、検索388件成功。登録記録の作成時刻で分けると、5時台が12項、6時台が107項と隣項訂正3項。[対象一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/recheck-119-0551/results.tsv) [一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/recheck-119-0551/final-check.json)

校訂待ち抽出は scripts/export_facsimile_pending_fields.sql のトランザクション設定ごと実行。担当中の項目は active-scope.json で一時除外し、完了後は空配列に戻す。言海の group589・yard・child で全件の変更検査を scripts.publication_version_check.check_versions に移行。旧行・変更対象以外の欠落や変更は引き続き拒否する。

### 06:05 JST 大日本国語辞典・節用集・言海の担当

Codexは復元した大日本国語辞典60コマのうちDotの担当と重ならない60項、節用集の傍訓保留35項、言海の碼・兒を担当。 [大日本国語辞典の対象](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0603/outcomes.json) [節用集の対象](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0603/ruby/scope.json)

### 06:00 JST 7辞書の公開件数

06:00:54 JSTの公開DBを取得。原OCR取得済みは7辞書・5,532コマ。

| 辞書 | 原画像で確認した範囲 | 公開登録済み／対象総数 | 保留・残件 |
|---|---|---|---|
| 大日本国語辞典 | 五巻の旧未登録OCR候補751／751件を判定済み | 121,065／全巻の目標総数は未集計 | 公開語義空欄1,224項、うち旧保留フラグなし294項 |
| 言海 | 一次校訂9,012／9,012候補 | 語義付き38,977／39,409 | 語義残432項 |
| 辞林 | 全巻の確定集計8,080〜8,209／31,934候補 | 38,365／全巻の目標総数は未集計 | 公開語義空欄0項 |
| 色葉字類抄 | 全巻の確定数は未集計 | 4,473項（原画像由来3,213、公開翻刻1,260）／全巻の目標総数は未集計 | 傍訓追補は下の担当別集計 |
| 育徳財団本節用集 | 8,291／8,498朱点 | 7,305見出し | 朱点保留207箇所 |
| 下學集 | 3,297／3,343朱点を判定 | 2,974／全巻の目標総数は未集計 | 全巻調査で原画像優先43箇所、帰属未確定3箇所 |
| 類聚名義抄 | 固定版10／10巻 | 32,607／32,607 | 0項 |

5時台のCodexの本登録は、大日本国語辞典0項、言海の語義6項、辞林0項、色葉字類抄0項、節用集0項、下學集3項。既存項の追補・訂正は375項。

Dotの本登録は、大日本国語辞典0項、言海の語義0項、辞林12項、色葉字類抄0項、節用集0項、下學集0項。既存項の追補・訂正は138項。うち大日本国語辞典の語義追補は138項。
 [7辞書の公開集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261230-0600.md) [件数と出典の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-source-proof-20261230-0600.json)

### 05:59 JST 大日本国語辞典の語義をさらに15項追補

今回の合計は226項256語義。公開語義空欄は1,224項。公開詳細240項、匿名検索740件、原OCR773範囲を照合した。 [本登録・出典・検索の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0530/evidence-0559.json)

### 05:57 JST 大日本国語辞典211項・言海6項・下學集1見出しを公開

大日本国語辞典の既存公開211項に241語義を追補。別項に混入していた5範囲の出典を元の公開IDと履歴を保持して付け替えた。原画像108コマを取得記録と照合して復元した。公開語義空欄は1,251項。

言海は「疾垂」「ら」「ラアケン」「四日」「やうやう」「亂鬢」の6項を本登録。旧公開項に混入した10範囲を正しい索引へ移し、二つの旧重複IDを履歴に退避した。語義付きは38,977／39,409項。

下學集43コマの「烏亂」を本登録し、78コマの「塞翁馬」本文中の朱色を非見出しと判定。3,297／3,343朱点を判定した。節用集の85・87コマで細字注にある朱点2箇所を非見出しとして確定した。

公開詳細225項、匿名検索696件、原OCR734範囲が一致した。 [本登録・出典・検索の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0530/evidence.json)

### 05:51 JST 大日本国語辞典の次の復元原画像

取得記録と一致した48コマ95項をCodexが担当。最新のDot担当IDと競合する0項を除いた。 [対象項目とコマ](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0550/dain/active-scope.json)

### 05:38 JST 言海の担当

Codexは589・595・596・602・607・609コマの未語義11項を原画像で照合。旧OCRの帰属が混在する項は公開前に分離する。 [対象の索引IDと原画像座標](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0530/genkai/selected.json)

### 05:34 JST 大日本国語辞典の復元原画像

取得記録と一致した60コマの120項をCodexが担当。最新のDot担当IDと競合する0項を除いた。 [対象項目とコマ](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0530/restored/active-scope.json)

### 05:30 JST 大日本国語辞典と下學集の担当

Codexは原本キャッシュの大日本国語辞典36コマ109項、および下學集の未確定朱点を担当。大日本国語辞典は直近のDot担当IDを候補から除外した。 [対象項目とコマ](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0530/cached/scope.json)

### 05:00 JST 7辞書の公開件数

05:00:20 JSTの公開DBを取得。原OCR取得済みは7辞書・5,532コマ。

| 辞書 | 原画像で確認した範囲 | 公開登録済み／対象総数 | 保留・残件 |
|---|---|---|---|
| 大日本国語辞典 | 五巻の旧未登録OCR候補751／751件を判定済み | 121,065／全巻の目標総数は未集計 | 公開語義空欄1,739項、うち旧保留フラグなし331項 |
| 言海 | 一次校訂9,012／9,012候補 | 語義付き38,971／39,409 | 語義残438項 |
| 辞林 | 全巻の確定集計8,080〜8,209／31,934候補 | 38,353／全巻の目標総数は未集計 | 公開語義空欄0項 |
| 色葉字類抄 | 全巻の確定数は未集計 | 4,473項（原画像由来3,213、公開翻刻1,260）／全巻の目標総数は未集計 | 傍訓追補は下の担当別集計 |
| 育徳財団本節用集 | 8,289／8,498朱点 | 7,305見出し | 朱点保留209箇所 |
| 下學集 | 3,293／3,343朱点を判定 | 2,971／全巻の目標総数は未集計 | 全巻調査で原画像優先47箇所、帰属未確定3箇所 |
| 類聚名義抄 | 固定版10／10巻 | 32,607／32,607 | 0項 |

4時台のCodexの本登録は、大日本国語辞典0項、言海の語義4項、辞林0項、色葉字類抄0項、節用集0項、下學集3項。既存項の追補・訂正は239項。

Dotの本登録は、大日本国語辞典0項、言海の語義0項、辞林0項、色葉字類抄0項、節用集0項、下學集0項。既存項の追補・訂正は288項。うち大日本国語辞典の語義追補は288項。
 [7辞書の公開集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261230-0500.md) [件数と出典の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-source-proof-20261230-0500.json)

### 05:25 JST 大日本国語辞典139項と下學集2見出しを公開

大日本国語辞典139項に151語義を追加。「四十八手」は段の続きの「裏表」を同じ公開IDで復元して2語義を登録し、別項に混入していた原OCR3範囲を正しい出典へ戻した。今回復元した60コマの120候補のうち118項を公開し、前回復元分も残りの21項をすべて公開した。「次錯酸鉛液」は定義の冒頭を採録し、用法の記述は保留。公開語義空欄は1,494項。

下學集の「十善」は改欄、「七死脈」は改ページの大字をつないで本登録した。3,295／3,343朱点を判定し、未確定48箇所。公開見出し2,973項。

公開144項、匿名検索431件、原OCR554範囲を照合した。原画像60コマの取得記録との照合は28.79秒、120候補の確認票を1.14秒で生成した。 [本登録・出典・検索の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0502/evidence.json)

### 05:05 JST 大日本国語辞典60コマの担当

Codexは取得記録と照合して復元した60コマの120項を担当。Dotの先行担当と公開済みの語義を照合した。 [対象項目とコマ](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0502/restored/active-scope.json)

### 04:00 JST 7辞書の公開件数

04:00:08 JSTの公開DBを取得。原OCR取得済みは7辞書・5,532コマ。

| 辞書 | 原画像で確認した範囲 | 公開登録済み／対象総数 | 保留・残件 |
|---|---|---|---|
| 大日本国語辞典 | 五巻の旧未登録OCR候補751／751件を判定済み | 121,065／全巻の目標総数は未集計 | 公開語義空欄2,258項、うち旧保留フラグなし356項 |
| 言海 | 一次校訂9,012／9,012候補 | 語義付き38,967／39,409 | 語義残442項 |
| 辞林 | 全巻の確定集計8,080〜8,209／31,934候補 | 38,353／全巻の目標総数は未集計 | 公開語義空欄0項 |
| 色葉字類抄 | 全巻の確定数は未集計 | 4,473項（原画像由来3,213、公開翻刻1,260）／全巻の目標総数は未集計 | 傍訓追補は下の担当別集計 |
| 育徳財団本節用集 | 8,289／8,498朱点 | 7,305見出し | 朱点保留209箇所 |
| 下學集 | 3,287／3,343朱点を判定 | 2,968／全巻の目標総数は未集計 | 全巻調査で原画像優先53箇所、帰属未確定3箇所 |
| 類聚名義抄 | 固定版10／10巻 | 32,607／32,607 | 0項 |

3時台のCodexの本登録は、大日本国語辞典0項、言海の語義1項、辞林0項、色葉字類抄0項、節用集0項、下學集0項。既存項の追補・訂正は316項。

Dotの本登録は、大日本国語辞典0項、言海の語義0項、辞林37項、色葉字類抄0項、節用集0項、下學集0項。既存項の追補・訂正は408項。うち大日本国語辞典の語義追補は408項。
 [7辞書の公開集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261230-0400.md) [件数と出典の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-source-proof-20261230-0400.json)

### 04:58 JST 復元した大日本国語辞典27項を公開

復元済み24コマの48候補から27項に28語義を追補し、21候補は確認待ち。今回の下學集3項を含め、公開30項と匿名検索86件が一致し、大日本国語辞典の原OCR73範囲を照合した。 [公開と出典の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0447/combined-evidence.json)

### 04:54 JST 下學集3項の本登録と朱点6箇所の確定

下學集の「晶」「蛣蜣」「鉇」を原画像に基づき本登録。「晶」と「鉇」は傍訓も保存した。傍注・写り3箇所を非見出しと判定。全3,343朱点のうち3,293箇所を判定済み、未確定50箇所。公開2,971見出し、今回の詳細3項と匿名検索5件が一致した。

大日本国語辞典の原画像24コマを保存時のハッシュで照合して復元。48候補の確認票から、公開済みまたはDot担当の0項を除いた48項をCodexが担当する。 [本登録と原画像の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0447/evidence.json) [担当一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0447/dain/scope.json)

### 04:53 JST 下學集の朱点確認

Codexは未判定の56朱点を原画像で再確認。大字と傍注が区別できた範囲から、17・33・57コマの見出し3箇所と45・46・62コマの傍注・写り3箇所を先行。 [朱点と原画像の照合票](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0447/kagaku/scope.json)

### 04:46 JST 大日本国語辞典100項と言海4項を公開更新

大日本国語辞典100項に113語義を追補。「器業」を原画像に従って「嚚業」に同じIDで訂正し、「剃掛」と「鍛」の原OCR2範囲を正しい出典に戻した。「取筆尻」は49・50コマをつないだ。今回の102候補のうち2項は保留。公開語義空欄は1,836項。

言海は「ぶ」「ぷ」「門鑑」「文句」の4索引を公開。518コマの4引用を正しい索引へ戻し、586・587コマは旧IDの転送と旧引用3範囲の保存を確認。語義付き38,971／39,409項、残438項。「モルモツト」と「漏洩」は旧項の出典の分離を保留した。

公開107項、匿名検索323件、原OCR413範囲が一致。重複検査を同じ取引で繰り返せるように修正し、言海の本登録と節用集の再実行で検証した。 [本登録・出典・検索の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0424/evidence.json)

### 04:23 JST 大日本国語辞典104項の語義を公開更新

34コマの107項を確認し、先行登録済みの3項を除いた104項に132語義を追補。別項に混入していた原OCR6範囲を、5項の正しい出典に戻した。4コマの原画像を復元し、改ページを含む5項を登録。小手返は冒頭の短い語義を収録し、詳説の扱いを保留した。

公開109項、匿名検索343件、原OCR456範囲が一致。公開語義空欄は2,025項。確認票の表示範囲を107項中80項で広げ、34コマの生成中央値は約1.08秒。ETL 874テストのうち871件成功、3件スキップ。 [本登録・出典・速度比較](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0403/evidence.json)

### 04:25 JST 大日本国語辞典 追加の34コマ

Codexは復元済み原画像から34コマの102項を担当。Dotの最新担当と公開済みの語義を照合した。 [対象コマと公開ID](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0424/dain/scope.json)

### 04:38 JST 言海の指定6索引

Codexは言海518・586・587・588コマの指定6索引を確認。Dotの作業中の大日本国語辞典とは別の担当。 [担当索引と公開ID](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0424/genkai/scope.json)

### 04:04 JST 大日本国語辞典 34コマの担当追加

Codexは原画像復元済みの34コマ107項を担当。04:02のDot担当32項と過去の確認済み候補を除外した。 [対象コマと公開ID](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0403/dain/scope.json)

### 03:59 JST 大日本21項の語義を追加公開

直前の集計後に大日本国語辞典21項へ23語義を追加。03:44以降のCodex分は大日本71項77語義と言海1項。公開72項と匿名検索214件が一致した。復元済み96候補の今回の確認票では、前回の登録を含め88項を追補し、8候補が次の確認対象。 [公開と確認票の照合記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0345/evidence-final.json)

### 03:56 JST 大日本50項と言海「押柄」を公開更新

大日本国語辞典50項に54語義を追補。「婆羅門敎」は444・445コマの本文をつなげて既存IDに追補した。大日本の語義空欄は2,279項。言海83コマの「押抦」は原画像に従い「押柄」に訂正し、既存索引IDで語義を公開。旧OCRの引用5範囲と旧IDの転送を検証した。言海は語義付き38,967／39,409項、残442項。

公開51項・匿名検索151件・原OCR188範囲を照合した。 [本登録・出典・検索の記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0345/evidence.json)

### 03:43 JST 大日本112項の語義と5組の出典を公開更新

大日本国語辞典112項に123語義を追補。「燗壜」「鑑別」「錯節」「信賞必罰」「龜卜」は、別の項に混入していた原OCR9範囲を戻し、公開IDを維持した。「水產組合聯合會」は243・244コマの異表記と語義を同じ仮名見出しに追補。公開117項、匿名検索346件、新たに追補した項の原OCR409範囲を確認した。大日本の本番語義空欄は2,444項。

取得を再開して原画176コマを取得記録と照合し、422候補に対応。381コマに403が返った時点で停止し、取得待ちは741コマ。別に403の2コマを保留。追加復元分から32コマ96候補を0.78秒で確認票にし、最初の17項を公開した。 [本登録・出典・原画復元の記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0331/evidence.json)

### 03:27 JST 大日本126項の語義と出典を公開更新

空欄だった大日本国語辞典126項に143語義を追補。221コマの「打廻」「氏女」「打目」の既存IDを維持し、8つの原OCR範囲を正しい項目に移した。「氏女」「打目」の読みも訂正。大日本の公開語義空欄は2,713項。今回の本番更新128項、匿名検索376件、原OCR449範囲を照合した。

旧保留印が残る語義公開済み132項を抽出対象から外した。登録直前に既に確定していた3項も除外し、同じ入稿の20項を本番登録。公開確認を同じ入稿から再開し、18項の匿名検索54件を0.44秒で再確認できた。

取得記録と一致する原画像182コマを復元し、622候補に対応。取得先が1コマで403を返した時点で外部取得を停止。復元済みの28コマ112候補は0.82秒で確認票を作成した。495コマの「龜卜」は既存「かめいばら」との出典競合を保留。 [本登録・検索・復元の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0303/evidence.json)

### 03:00 JST 7辞書の公開件数

03:00:07 JSTの公開DBを取得。原OCR取得済みは7辞書・5,532コマ。

| 辞書 | 原画像で確認した範囲 | 公開登録済み／対象総数 | 保留・残件 |
|---|---|---|---|
| 大日本国語辞典 | 五巻の旧未登録OCR候補751／751件を判定済み | 121,065／全巻の目標総数は未集計 | 公開語義空欄2,975項、うち旧保留フラグなし393項 |
| 言海 | 一次校訂9,012／9,012候補 | 語義付き38,966／39,409 | 語義残443項 |
| 辞林 | 全巻の確定集計8,080〜8,209／31,934候補 | 38,316／全巻の目標総数は未集計 | 公開語義空欄0項 |
| 色葉字類抄 | 全巻の確定数は未集計 | 4,473項（原画像由来3,213、公開翻刻1,260）／全巻の目標総数は未集計 | 傍訓追補は下の担当別集計 |
| 育徳財団本節用集 | 8,289／8,498朱点 | 7,305見出し | 朱点保留209箇所 |
| 下學集 | 3,287／3,343朱点を判定 | 2,968／全巻の目標総数は未集計 | 全巻調査で原画像優先53箇所、帰属未確定3箇所 |
| 類聚名義抄 | 固定版10／10巻 | 32,607／32,607 | 0項 |

2時台のCodexの本登録は、大日本国語辞典0項、言海の語義0項、辞林0項、色葉字類抄0項、節用集0項、下學集4項。既存項の追補・訂正は309項。

Dotの本登録は、大日本国語辞典0項、言海の語義10項、辞林264項、色葉字類抄0項、節用集0項、下學集0項。既存項の追補・訂正は0項。
 [7辞書の公開集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261230-0300.md) [件数と出典の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-source-proof-20261230-0300.json)

### 02:58 JST 大日本149項の語義と下學集2朱点を公開

大日本国語辞典は復元したコマの136候補すべてに語義を追補し、次の復元分も13項を確定。合計149項に168語義を追補し、語義空欄は2,975項。「しがー」は16・17コマをつなぎ、422コマで旧2項に混入した9範囲は正しい3項へ戻した。次の36コマは14.40秒で復元し、163候補の確認票を1.28秒で作成した。

下學集では「二業所感」を「一業所感」に同じ公開IDで訂正。「生蘇味」は二つの出典の順序と現行の公開出典を照合し、改段先の朱点を確定した。朱点の未確定は56箇所。公開153項と匿名検索451件、原OCR838範囲を確認した。 [本登録と出典の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0239/evidence-0258.json)

### 02:37 JST 大日本56項の語義と下學集の左右4官職を公開

大日本国語辞典56項へ66語義を追補し、空欄は3,124項。残件を調べ、2,324項の原画像が手元のキャッシュにないと確認。密集24コマを取得記録のSHA-256で照合して12.04秒で復元し、既照合IDを除いた136候補の確認票を用意した。

下學集の「鯛」「相副」を原画像と傍訓に従い「鯱」「相圖」に同じ公開IDで訂正。既存21朱点の帰属を確認し、10項に傍訓を追補。4朱色を非見出しと判定した。22コマでは引き線が合流する大字の出典を再利用し、左京大夫・右京大夫・左近衞大將・右近衞大將を独立項として本登録。近衛大将と東宮学士の出典枠も分けた。朱点の未確定は58箇所。公開83項・匿名検索217件・原OCR271範囲を照合した。 [本登録と出典の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0209/evidence-0237.json)

### 02:17 JST 大日本59項・下學集13項・色葉字類抄3項を公開更新

大日本国語辞典59項に73語義を追補し、語義空欄は3,180項。確認票に段・見開きの続きの候補を出す機能を加え、既に原画で確定した7箇所を再現。次の58候補と補助画像12枚を0.60秒で準備した。

下學集13項に朱点証跡を付け、うち9項に傍訓を追補。別見出しに対応しない朱色6箇所を判定し、未確定は87箇所。色葉字類抄は「造物所」と「寓直」に傍訓を追補し、「臥內」の大字出典を実際の筆画に限定した。公開75項、匿名検索216件、原OCR248範囲を照合した。 [本登録・出典・残件の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0200/evidence-0217.json)

### 02:02 JST 大日本「馬寮御監」と「めれん」の出典を分離

278コマの原画像で、旧「馬寮御監」の本文に次項「めれん」の品詞が混入していた範囲を確定。2項の公開IDを維持し、「馬寮御監」の原文語義と北山抄の引用を分け、「めれん」に品詞「名」を配置した。直前の追補を含め、公開64項と匿名検索157件を照合した。 [出典の訂正と公開確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0200/boundary/evidence.json)

### 02:00 JST 7辞書の公開件数

02:00:20 JSTの公開DBを取得。原OCR取得済みは7辞書・5,532コマ。

| 辞書 | 原画像で確認した範囲 | 公開登録済み／対象総数 | 保留・残件 |
|---|---|---|---|
| 大日本国語辞典 | 五巻の旧未登録OCR候補751／751件を判定済み | 121,065／全巻の目標総数は未集計 | 公開語義空欄3,239項、うち旧保留フラグなし409項 |
| 言海 | 一次校訂9,012／9,012候補 | 語義付き38,956／39,409 | 語義残453項 |
| 辞林 | 全巻の確定集計8,080〜8,209／31,934候補 | 38,052／全巻の目標総数は未集計 | 公開語義空欄0項 |
| 色葉字類抄 | 全巻の確定数は未集計 | 4,473項（原画像由来3,213、公開翻刻1,260）／全巻の目標総数は未集計 | 傍訓追補は下の担当別集計 |
| 育徳財団本節用集 | 8,289／8,498朱点 | 7,305見出し | 朱点保留209箇所 |
| 下學集 | 3,237／3,343朱点を判定 | 2,964／全巻の目標総数は未集計 | 全巻調査で原画像優先57箇所、帰属未確定49箇所 |
| 類聚名義抄 | 固定版10／10巻 | 32,607／32,607 | 0項 |

1時台のCodexの本登録は、大日本国語辞典1項、言海の語義0項、辞林0項、色葉字類抄0項、節用集0項、下學集0項。既存項の追補・訂正は366項。

Dotの本登録は、大日本国語辞典0項、言海の語義25項、辞林75項、色葉字類抄0項、節用集0項、下學集0項。既存項の追補・訂正は0項。
 [7辞書の公開集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261230-0200.md) [件数と出典の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-source-proof-20261230-0200.json)

### 01:58 JST 大日本43項の語義と下學集20箇所の朱点証跡を公開

大日本国語辞典43項に50語義を追補し、語義空欄は3,239項。「めん」は278コマで「めれん」と確認し、同じ公開IDで見出し・語義・検索キーを訂正。品詞は「馬寮御監」の旧引用と重複したため保留。

下學集10・20・25・31・53・56・74コマの20朱点を既存項に結び付け、7項に傍訓を追補。残りは原画優先57箇所と既存項への帰属保留49箇所。別接続で公開63項と匿名検索154件を確認し、原OCR162範囲を検証した。 [本登録と全巻監査](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0143/evidence.json)

### 01:45 JST 大日本39項の語義と下學集26項の朱点証跡を公開

大日本国語辞典の39項に50語義を追補。うち8項は、隣の縦列や次の段に続く原文を追って確定した。語義空欄は3,282項。次の45項は手元の8コマにまとめ、0.58秒で確認票を作成した。

下學集14・38・44・46・50・52コマの26朱点を既存公開IDに結び付け、16項に傍訓を追補。46コマ「訃音」の隣で別の朱点とされていた赤色1箇所を、前項を囲む朱枠の一部と確認。未確定は126箇所。2辞書の公開65項、匿名検索168件、原OCR159範囲を確認した。 [本登録と全巻の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0133/evidence.json)

### 01:34 JST 大日本42項・下學集24項・節用集3項を公開更新

大日本国語辞典は8コマの原画像から42項の52語義を本登録。うち15項は旧データで語義の保留印がなく、空欄として抽出し直したもの。語義空欄は3,321項。次の48項を手元の8コマにまとめ、0.63秒で確認票を作成した。

下學集19・22・26・27コマの24朱点を既存公開IDに結び付け、うち11項に原画像の傍訓を追補。全巻監査の未確定は153箇所。節用集5・9コマの「斑鳩」「硫磺」「英」は大字の出典枠に限定した。近接7朱点の原画像と保留理由を記録し、判定待ちは209箇所。

3辞書の公開69項、匿名検索171件、原OCR157範囲を確認。 [登録・出典・残件の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0119/evidence.json)

### 01:23 JST 大日本「學窻」を本登録、下學集27朱点の帰属を確定

大日本国語辞典では「學」に混入していた独立見出し「學窻」を原画像で確認し、別項として公開。既存44項の語義空欄を解消し、「交」「學」の出典を訂正した。語義空欄は3,363項。次の63項をキャッシュ済みの8コマにまとめ、0.70秒で確認票を作成した。

下學集17・28・60コマで、既存27項に朱点証跡を保存し、うち16項に傍訓を追補。全巻の朱点3,343箇所のうち、既存項との帰属未確定は120箇所、別に原画像優先57箇所。2辞書の公開74項、匿名検索186件、原OCR205範囲を確認した。 [本登録・出典・残件](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0110/evidence.json)

### 01:13 JST 大日本69項の語義と下學集25朱点の証跡を公開

大日本国語辞典の69項に70語義を追補し、語義空欄は3,407項。裁縫・箔置の本文を隣の既存項から分離し、「白鷗」「たち-ぬかぼ」の表記と旧OCR検索キーを同じ公開IDで訂正した。

下學集21・37コマの25朱点を既存の公開見出しに結び付け、うち11項に傍訓を追補した。全巻3,343朱点の照合では、既存見出しとの帰属が未確定の箇所は172から147、別に原画像優先57箇所。原画像と現行の出典が一致する証跡を再利用できるようにした。

2辞書の公開96項、匿名検索246件、原OCR295範囲を確認。 [本登録・出典・残件](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0058/evidence.json)

### 01:00 JST 7辞書の公開件数

01:00:33 JSTの公開DBを取得。原OCR取得済みは7辞書・5,532コマ。

| 辞書 | 原画像で確認した範囲 | 公開登録済み／対象総数 | 保留・残件 |
|---|---|---|---|
| 大日本国語辞典 | 五巻の旧未登録OCR候補751／751件を判定済み | 121,064／全巻の目標総数は未集計 | 公開語義空欄3,476項、うち旧保留フラグなし425項 |
| 言海 | 一次校訂9,012／9,012候補 | 語義付き38,931／39,409 | 語義残478項 |
| 辞林 | 全巻の確定集計8,080〜8,209／31,934候補 | 37,977／全巻の目標総数は未集計 | 公開語義空欄0項 |
| 色葉字類抄 | 全巻の確定数は未集計 | 4,473項（原画像由来3,213、公開翻刻1,260）／全巻の目標総数は未集計 | 傍訓追補は下の担当別集計 |
| 育徳財団本節用集 | 8,289／8,498朱点 | 7,305見出し | 朱点保留209箇所 |
| 下學集 | 朱点抽出済み77／77コマ | 2,964／全巻の目標総数は未集計 | 前回全巻調査の原画像優先64箇所 |
| 類聚名義抄 | 固定版10／10巻 | 32,607／32,607 | 0項 |

0時台のCodexの本登録は、大日本国語辞典0項、言海の語義0項、辞林0項、色葉字類抄0項、節用集4項、下學集0項。既存項の追補・訂正は262項。

Dotの本登録は、大日本国語辞典0項、言海の語義26項、辞林49項、色葉字類抄0項、節用集0項、下學集0項。既存項の追補・訂正は0項。
 [7辞書の公開集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261230-0100.md) [件数と出典の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-source-proof-20261230-0100.json)

### 00:57 JST 大日本59項・色葉12項を追補、節用集「黃」を本登録

大日本国語辞典の59項に語義を追補し、隣項の本文を取り込んでいた既存5項の出典も訂正。語義空欄は3,476項。色葉字類抄12項に傍訓を追補。色葉字類抄の公開4,473項の内訳は原画像由来3,213項、既存公開翻刻1,260項。

節用集84コマの「黃」を登録し、既存「義理」の出典枠を大字に限定。朱点は8,289／8,498箇所を判定済み、残209箇所。3辞書の公開78項、匿名検索216件、原OCR242範囲を確認した。手元の原画像を外部取得より先に復元するよう変更し、外部取得が失敗する試験で、保管済みの原画像9コマを先に復元できた。 [本登録・出典・残件](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0043/evidence.json)

### 00:40 JST 大日本66項・色葉16項を追補、節用集3見出しを本登録

大日本国語辞典では複数の文を含む語義を中心に66項を追補し、語義空欄は3,535項。色葉字類抄16項の傍訓を追加し、「閽人」の出典を「豪物」の傍訓から分離した。

節用集28・35コマの「鳥居」「鶴羽」「篝」は、別丁の同表記を原画像で照合したうえで公開。既存の「音聲」「負」「數」「健」の出典枠も原画像の字に合わせて訂正した。朱点は8,288／8,498箇所を判定済み、残210箇所。3辞書の公開92項、匿名検索246件、原OCR326範囲を確認した。 [本登録・出典・残件](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0022/evidence.json)

### 00:21 JST 大日本66項の語義と色葉25項の傍訓を追補

大日本国語辞典では原画で参照を確認した61項と、隣項の本文混入を分離した5項に語義を追補。語義空欄は3,601項。色葉字類抄は退避原画像5コマを取得記録のSHA-256で照合し、同じ公開IDの25項に傍訓を追補。曖昧な傍訓と末尾は保留した。公開96項、匿名検索259件、原OCR185範囲が一致した。

言海はDotの公開分を含め38,916／39,409項、残493項。1時集計は対象時間内の入稿と公開詳細を直接照合する方式に移行し、既存時点の再計算で新しい集計が止まる依存を解消した。 [公開詳細・試験・集計の記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0004/evidence.json)

### 00:00 JST 7辞書の公開件数

大日本国語辞典121,064、下學集2,964、類聚名義抄32,607、色葉字類抄4,473、節用集7,301、辞林37,928項。言海は語義付き38,905／39,409項。大日本国語辞典の未登録OCR候補751件、節用集は朱点8,285／8,498箇所判定、残213箇所、下學集の原画優先64箇所。

29日23時台の公開確認はCodexが大日本国語辞典0項、言海の語義1項、下學集0項、節用集0項、色葉字類抄3項。Dotが辞林22項、下學集4項、色葉字類抄0項、節用集0項、言海の語義37項。既存項目の辞林への語義追補は0項。ほかの既存項目の語義追補・訂正は402項。 [7辞書の0時集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261230-0000.md) [出典と集計の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-source-proof-20261230-0000.json)

### 23:55 JST 大日本国語辞典の語義追補を119項に拡大

見出しOCRの異読がある項目も旧入稿の出典と文字範囲で特定し、新たに56項の語義を原画像から本登録。23:50の63項と合わせて語義空欄119項を解消した。色葉字類抄を含む公開128項、匿名検索381件、原OCR346範囲を確認した。大日本国語辞典の語義空欄は3,667項、うち旧保留フラグがないものは425項。 [公開・出典・残りの集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-2351/evidence.json)

### 23:50 JST 大日本63項の語義を追補し、色葉「長行」「上下」を本登録

大日本国語辞典の保留フラグがなかった63項に語義を追補。「時代」を「時杙」に、柔の読みを「やはし」に訂正し、隣項に混入していた5組の引用を各出典へ分離した。色葉字類抄は「長行（チヤウカウ）」「上下（シヤウケ）」を本登録し、既存「頂戴」「勝負」の傍訓に元OCR範囲を補った。2辞書の公開72項、匿名検索214件、原OCR191範囲を照合。

大日本国語辞典の語義空欄3,723項のうち保留フラグ未付与は481項。旧入稿と同じ画像をキャッシュに復元する72コマの試験は0.175秒、外部通信0件で全画像のSHA-256が一致した。言海はDotの反映を含め38,905／39,409項。 [公開・出典・復元の記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-2341/evidence.json)

### 23:39 JST 大日本国語辞典の語義空欄128項を解消

Codexは35項の保留フラグ漏れを含む128項の語義を原画像で確認して追補した。「止喉」の旧OCR誤読、磯蓮華・御飾・片炊飯の隣項混入を同じIDで訂正し、旧引用を保存した。公開の既存131項、匿名検索393件、原OCR377範囲が一致した。

既存の語義空欄は3,786項。保留フラグ未付与で一覧から漏れていた579項を拾い直し、35項本登録後の残り544項を他の空欄とともに集計する。旧入稿の原本証跡は579項すべて所在とハッシュを確認した。言海は別担当の反映を含め38,899／39,409項、残510項。 [本登録・検索・残件の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-2323/evidence.json)

### 23:20 JST 大日本・色葉・言海の公開147項を確認

Codexは大日本国語辞典の既存144項に146語義を追補し、語義保留は3,335項。色葉字類抄22コマ「籠鳥（ロウテウ）」を本登録し、隣の「露膽」の注記「朋友」を原画どおりの範囲に訂正。言海519コマ「鱶」の語義を本登録し、旧IDの転送を確認。3辞書の147項、原OCR420範囲、匿名検索440件を一括検証した。

節用集の41・47・77・93コマは原寸で確認した20枠の保留理由と画像ハッシュを保存。朱点残213枠。下學集はDotの新規4見出しを別集計し、言海は両者の本登録を合わせて語義付き38,886／39,409項、残523項。 [本登録・判定・検索の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-2257/evidence.json)

### 23:00 JST 7辞書の公開件数

大日本国語辞典121,064、下學集2,960、類聚名義抄32,607、色葉字類抄4,470、節用集7,301、辞林37,906項。言海は語義付き38,867／39,409項。大日本国語辞典の未登録OCR候補751件、節用集は朱点8,285／8,498箇所判定、残213箇所、下學集の原画優先64箇所。

22時台の公開確認はCodexが大日本国語辞典1項、言海の語義4項、下學集0項、節用集0項、色葉字類抄0項。Dotが辞林0項、下學集7項、色葉字類抄0項、節用集0項、言海の語義50項。既存項目の辞林への語義追補は200項。ほかの既存項目の語義追補・訂正は289項。 [7辞書の23時集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261229-2300.md) [出典と集計の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-source-proof-20261229-2300.json)

### 22:56 JST 大日本・言海・色葉の150項を本登録し辞林の空欄解消を確認

大日本国語辞典では143項の語義を追補し、別見出し「潮水」を登録、「鹽水」の旧引用混入を訂正。語義保留は3,479項。言海336コマ「𥢶」を本登録し、語義付き38,865／39,409項、残544項。色葉字類抄の「不朽」「滴瀝」の傍訓を公開し、「浮華」「田實」の矩形を各大字に限定。節用集の傍注1枠を判定し、朱点残213枠。

並行校訂を合わせて公開327項・匿名検索1,028件・原OCR914範囲を照合。辞林の語義空欄162項の解消と既存15項の訂正を同じ公開詳細で確認した。入稿生成の巻別の原OCR共有は、同じ入稿の中央値を3.78秒から2.50秒に短縮。 [本登録・検索・速度の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-2236/evidence.json)

### 22:45 JST 辞林の語義空欄162項を解消

原画と引用を照合して再校訂134項に176語義、通常の抽出を外れた28項に34語義、計210語義を本登録。既存の15項で隣欄から混入した語義・出典を訂正し、旧IDと変更前の記録を保持した。匿名詳細177項、匿名検索577件を再照合。辞林37,906項の語義空欄0項。22:35に確認した68項はこの162項に含む。新規見出しの増加は0項。空欄解消後も複数語義の未採録分と旧OCR誤読は別途確認対象。[登録語義一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/jirin-recheck-2218/results.html) [公開ID・出典・確認記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/jirin-recheck-2218/evidence.json) [訂正前後](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/jirin-recheck-2218/batch-08/snapshot.json)

### 22:35 JST 3辞書の公開141項と節用集2枠の判定を確認

大日本国語辞典70項を語義追補し、語義保留は3,622項。言海の211・212・223コマで3項・4語義を本登録し、旧3IDの転送を検証。言海は38,846／39,409項、残563項。節用集は55・106コマの2枠を非見出しと確定し、朱点残214枠。辞林の並行校訂では3バッチ68項を個別の登録証跡で確認。3辞書計141項、匿名検索450件、原OCR380範囲を一括照合した。

確定入稿と同じ資料・候補ID・見出し・原OCRの全文字が一致する未関連候補を、登録工程で公開IDに関連付ける。ロールバック試験の135候補中42件を関連付け、残る93件は不一致として保留。 [本登録と処理の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-2218/evidence.json)

### 22:29 JST 辞林の再校訂範囲

Codexが辞林の語義空欄162項を担当。対象は jirin-recheck-2218 の再校訂134項と、本文境界・別コマの確認待ち28項。原画確認後に予行、本登録、匿名検索の順で検証する。

### 22:20 JST 辞林の保留134項を再校訂に戻した

22:18の本DBで語義空欄162項を確認。以前の確認票に載ったため選外になっていた134項を37コマ、6組に分けた。[画像とOCRの再校訂票](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/jirin-recheck-2218/index.html) と [再校訂待ち一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/jirin-recheck-2218/queue.json) の batch-01 から順に、各組の manifest.json、wide-fragments.json、wide-sheet-*.jpg を使う。各組で番号が1から始まる。担当時に公開済みIDと先行担当を照合し、確認済みの語義だけを登録する。残り28項は本文境界・次見出し・別コマの確認が必要。確認票を作成しただけの項目を完了扱いしない。大日本国語辞典の原OCRは scripts.review_sources.decision_fragments で巻ごとに取得する。

### 22:17 JST 語義・傍訓94項を本登録し、公開後の検索を一括確認

Codexは大日本国語辞典70項に72語義（語義保留残3,692項）、辞林23項に23語義（語義空欄残162項）を追補。節用集61コマ「屋祢」に傍訓ヤネを追加。3辞書の既存ID94項、原OCR237範囲と匿名検索283件を確認。大日本国語辞典2項は小字参照、辞林2項は次コマに続くため保留。Dotの下學集7見出しは別の入稿証跡と匿名検索で確認。

検索検証は同じ資料・語・種別のページを共有し、複数ページを照合した試験の中央値を2.37秒から0.41秒に短縮。 [本登録と検索の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-2205/evidence.json)

### 22:00 JST 7辞書の公開件数

大日本国語辞典121,063、下學集2,953、類聚名義抄32,607、色葉字類抄4,470、節用集7,301、辞林37,906項。言海は語義付き38,813／39,409項。大日本国語辞典の未登録OCR候補751件、節用集は朱点8,282／8,498箇所判定、残216箇所、下學集の原画優先64箇所。

21時台の公開確認はCodexが大日本国語辞典0項、言海の語義6項、下學集4項、節用集8項、色葉字類抄5項。Dotが辞林0項、色葉字類抄1項、節用集1項、言海の語義15項。既存項目の辞林への語義追補は30項。ほかの既存項目の語義追補・訂正は185項。 [7辞書の22時集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261229-2200.md) [出典と集計の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-source-proof-20261229-2200.json)

### 21:58 JST 公開96項の校訂と検索処理の検証

大日本国語辞典は短文語義の候補1,086項を抽出、先行72項を原画像で照合し71項に語義を追補。残3,762項。辞林15項を追補し、残185項。両辞書の原OCR224範囲を照合。言海は行在・あつに・干支・椒4項を本登録。全体38,813／39,409項、残596項。節用集は屋祢・鵶を本登録し、鴉・鴨・貝・蟹の4つの旧引用枠を各大字に限定。朱点残216枠。今回の公開96項と匿名検索282件を確認。

検索表示、語義検索の実行計画、検索画面の通信順序を修正して比較試験を実施。 [校訂・検索の試験結果](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-2135/evidence.json)

### 21:34 JST 6辞書の142項を本登録・追補・訂正

大日本国語辞典は104項に参照語義を追補、残3,833項。辞林は15項に語義を追補、残200項。2辞書で一致した原OCRは255範囲。公開142項と匿名検索395件を検証。

言海は金・韓の全7語義を本登録し、両者の合計で38,807／39,409項、残602項。節用集は6項を本登録、旧5項の出典枠を訂正、1枠を非見出しと判定。全体8,280／8,498枠、残218枠。下學集は贍・棗・被袖・嘲を本登録し、櫁の語義出典を訂正。3枠を非見出しと判定し、原画優先残64枠。色葉字類抄は出典枠が近接する原画を照合し、不朽・嬰兒・滴瀝・拔刀・鐵鍋を本登録し、鐵鍋の傍訓カナヘを採録。 [出典と検索の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-2104/evidence.json)

### 21:07 JST 節用集と既存語義欄の照合範囲

節用集9・12・16・18・19・23・24・30・32・69・71・103コマの未判定枠と、辞林・大日本国語辞典の指定IDをCodexが担当。言海は前回担当表の174・186コマの「金」「韓」を継続。 [節用集](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-2104/setsuyo/scope.json) [辞林](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-2104/jirin/scope.json) [大日本国語辞典](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-2104/dain/scope.json)

### 21:02 JST 節用集13コマの出典訂正と慈尊の本登録

玉帝花を原文の玉帶花に訂正。玉帶花・庭櫻の既存IDと出典原記録を保全し、引用矩形を各見出しに限定した。同コマの慈尊を独立見出しとして本登録。朱点残230枠。今回の185項・匿名検索551件を検証。 [公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-2035/followup/final-evidence.json)

### 21:00 JST 7辞書の公開件数

大日本国語辞典121,063、下學集2,949、類聚名義抄32,607、色葉字類抄4,464、節用集7,292、辞林37,906項。言海は語義付き38,792／39,409項。大日本国語辞典の未登録OCR候補751件、節用集は朱点8,268／8,498箇所判定、残230箇所、下學集の原画優先71箇所。

20時台の公開確認はCodexが大日本国語辞典0項、言海の語義9項、下學集6項、節用集4項、色葉字類抄0項。Dotが辞林0項、色葉字類抄0項、節用集4項、言海の語義38項。既存項目の辞林への語義追補は46項。ほかの既存項目の語義追補・訂正は344項。 [7辞書の21時集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261229-2100.md) [出典と集計の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-source-proof-20261229-2100.json)

### 20:57 JST 辞林17項を追加し公開182項を再検証

辞林53項のうち50項にOCRの見出しと本文の間の空白1字があった。従来の抽出では対象0項。空白を許容して36項を抽出し、24項を原画像で照合した。追加17項に19語義を追補し、辞林の残る語義空欄は215項。節用集13・81コマの3枠を非見出しと判定、残231枠。慈尊は玉帝花・庭櫻の旧出典枠と競合し保留。玉帝花の版面上の表記は玉帶花と確認した。今回の全182項と匿名検索548件を一括検証。 [確認票、出典、残件の記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-2035/followup/evidence.json)

### 20:51 JST 5辞書165項を本登録・追補

大日本国語辞典143項に150語義を追補し、語義保留は3,937項。辞林11項に語義を追補し、残232項。両辞書の原OCR388範囲と全バッチの匿名検索495件を確認。

言海は押掛・後・冠を本登録し、両者の合計で語義付き38,777／39,409項、残632項。節用集の柵・佑を本登録し、4枠を非見出しと判定。8,264／8,498枠を判定済み、残234枠。下學集は16・29・34・40・53・78コマの6項を本登録、43・78コマの2枠を非見出しと判定。原画優先は71枠。箕・鷓鴣は他コマの同表記も照合して出典位置を区別した。 [検証記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-2035/evidence.json)

### 20:36 JST 節用集22枠・辞林24項・大日本国語辞典の語義欄を確認開始

節用集53・65・68・73・79・82・84・87・88・90・95・105コマの22枠と、辞林・大日本国語辞典の指定IDをCodexが担当。言海は既存の指定16索引から先行照合済みの残範囲を継続。 [節用集](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-2035/setsuyo-scope.json) [辞林](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-2035/jirin/scope.json) [大日本国語辞典](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-2035/dain/scope.json)

### 20:32 JST 5辞書の公開221項を検証

大日本国語辞典は当初の159項と短い参照35項、計194項に203語義を追補。原OCRの566範囲を照合し、語義保留は4,080項。短い参照は2,899項を位置で照合して候補192件を抽出し、36件の確認票作成まで2.48秒。九品臺1項は既存の旧引用との競合で保留。

辞林はOCR句点を選定の必須条件から外し、残っていた候補115項から24項を再確認。既存18項に19語義を追補し、残る語義空欄は243項。

言海は6項を本登録し、語義付き38,767／39,409項、残642項。節用集は勝余を本登録、3枠を非見出しと判定。判定8,258／8,498枠、残240枠。色葉字類抄は機感の出典を大字の枠に限定し、機緣の傍訓「キエン」を公開。匿名検索686件を確認。 [本登録と残件の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-2006/evidence.json)

### 20:24 JST 大日本国語辞典の短い参照36項の原画を確認

見出しの直後にある短い参照語義を5巻から位置で抽出し、指定36項をCodexが担当。 [公開IDと範囲](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-2006/dain/reference-scope.json)

### 20:18 JST 辞林の既存24項を照合開始

辞林の225・242・246・252コマから、原文語義が空の既存24項をCodexが担当。Dotの先行範囲と照合した。 [対象コマと項目ID](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-2006/jirin/scope.json)

### 20:07 JST 節用集9コマ・言海16索引・大日本国語辞典42項を確認開始

節用集8・42・49・55・56・57・66・74・76コマの未判定枠、言海の指定16索引、大日本国語辞典の119・483コマ42項をCodexが担当。 [節用集](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-2006/setsuyo-scope.json) [言海](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-2006/genkai/scope.json) [大日本国語辞典](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-2006/dain/scope.json)

### 20:05 JST 大日本国語辞典「袖留木」を本登録

「香（めたる）」は「袖留木」の語義から生じた誤抽出と原画像で確認。旧ID・検索形2件・旧引用5範囲を保全し、「袖留木」の既存IDへ転送。公開121,063項、語義保留4,274項。次の159項を原画像8コマにまとめ、確認票生成は1.49秒。 [旧ID保全と確認票](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-1954/after-2000.json)

### 20:00 JST 7辞書の公開件数

大日本国語辞典121,064、下學集2,943、類聚名義抄32,607、色葉字類抄4,464、節用集7,284、辞林37,906項。言海は語義付き38,745／39,409項。大日本国語辞典の未登録OCR候補751件、節用集は朱点8,249／8,498箇所判定、残249箇所、下學集の原画優先79箇所。

19時台の公開確認はCodexが大日本国語辞典0項、言海の語義31項、下學集5項、節用集2項、色葉字類抄19項。Dotが辞林0項、色葉字類抄0項、節用集3項、言海の語義57項。既存項目の辞林への語義追補は65項。ほかの既存項目の語義追補・訂正は125項。 [7辞書の20時集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261229-2000.md) [出典と集計の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-source-proof-20261229-2000.json)

### 19:59 JST 大日本国語辞典の既存22項に語義を追補

367コマの「袖」に関する22項へ23語義を本登録。原OCR62範囲と匿名検索67件を検証。語義保留4,275項。「袖留木」の末尾が別の旧公開項「香」の引用に含まれるため1項は保留。節用集では15・31コマの2枠を小書きと確認。朱点候補8,249／8,498枠判定済み、残249枠。 [本登録と残件](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-1954/evidence.json)

### 19:56 JST 節用集6コマの朱点を照合開始

節用集の15・31・33・34・35・61コマにある19枠をCodexが担当。 [担当範囲](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-1954/setsuyo-scope.json)

### 19:53 JST 語義・見出し109項を本番に反映

言海は15項に語義を登録。289コマの「弑虐」「撿」「秋海棠」は旧2IDの16引用を保持し、欄外柱2箇所の帰属と旧ID転送を確認した。語義付き38,735／39,409項、残674項。

節用集は9コマ36枠のうち8枠を細字・反復符号と判定。朱点候補8,247／8,498枠判定済み、残251枠。下學集は左馬頭・螘・蚣梁・坐・礎の5項を追加し、朱点2枠を除外。全公開2,943項、原画優先79箇所。

色葉字類抄は大字19項と傍訓7件を登録。「機緣」の傍訓は「機感」の既存出典枠と競合。大日本国語辞典は既存47項に53語義を追加、語義保留4,297項。辞林は既存23項に32語義を追補、語義が空の項目261項。公開詳細109項と匿名検索359件を確認。 [本DBと原OCR引用の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-setsuyo-genkai-1930/evidence.json)

### 19:44 JST 辞林の既存23項を照合開始

辞林の217・220・238・244・245・255・256・257・260・277・279・280・282・285・286・288・297・300コマから、原文語義が空の既存23項をCodexが担当。Dotの先行範囲と照合した。 [対象コマと項目ID](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-setsuyo-genkai-1930/jirin/scope.json)

### 19:42 JST 言海289コマの旧引用を再分割

Codexが「撿」「秋海棠」の原画像と旧OCRの全4引用を照合。 [担当索引](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-setsuyo-genkai-1930/genkai-p289/scope.json)

### 19:31 JST 節用集36朱点・言海18索引・色葉字類抄28項を照合開始

節用集の10・21・28・36・37・52・63・78・80コマの対象朱点と言海の指定索引をCodexが担当。大日本国語辞典246コマの既存項と、色葉字類抄の既存公開出典と競合しなかった候補も確認する。 [節用集](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-setsuyo-genkai-1930/setsuyo-scope.json) [言海](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-setsuyo-genkai-1930/genkai-independent/scope.json) [色葉字類抄](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-setsuyo-genkai-1930/iroha/scope.json)

### 19:30 JST 言海8項・節用集2項を本登録

言海は「長官」「河原蓬」の次段を含む8項に語義を登録。原OCRの45範囲を確認。語義付き38,699／39,409項、残710項。

節用集は「利見」「陶」を登録し、注記・朱線5枠と「壺」の重複検出1枠を判定。重複検出枠を含む候補台帳の判定は8,239／8,498枠、残259枠。残候補を同じコマの公開済み朱点と一括照合し、枠の重複は追加0件。

大日本国語辞典は既存26項に28語義を追補、語義欄の保留4,344項。辞林は既存20項に29語義を追補、語義が空の既存は284項。更新56項と既存「壺」の公開詳細、匿名検索190件を確認。 [公開と残件の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-setsuyo-genkai-1914/evidence.json)

### 19:22 JST 辞林の既存24項を照合開始

辞林の223・228・236・240・249・259・274・289コマから、原文語義が空の既存24項をCodexが担当。Dotの先行範囲と照合した。 [対象コマと項目ID](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-setsuyo-genkai-1914/jirin/scope.json)

### 19:16 JST 節用集7コマ・言海12索引の照合を開始

節用集の6・20・22・44・46・77・106コマの未確定朱点、言海の73・94・96・102・133・148・176・180・182・184・187・289コマの指定12索引をCodexが担当。 [節用集の担当コマ](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-setsuyo-genkai-1914/setsuyo-scope.json) [言海の担当索引](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-setsuyo-genkai-1914/genkai-independent/scope.json)

### 19:11 JST 言海11項・大日本国語辞典26項・辞林22項の原文語義を本登録

言海74・75コマをまたいだ旧OCRを「論」「揚豆腐」「明荷」に分割し、欄外柱と旧引用を保全。447コマの「就中」「眺」は、「霖」の原画傍訓を同じ公開出典に関連付けて分割。独立6項も本登録し、語義付きは38,667／39,409項、残742項。

節用集は91・98・99コマの10朱点を非見出しと確定。原画像判定は8,229／8,498朱点、本登録7,257、非見出し972、残269。96コマ「大失正理」は先行の見出し境界保留を維持。

大日本国語辞典335コマの既存26項に27語義を追加し、語義欄の保留は4,370項。辞林の既存22項に33語義を追加し、原OCRの56範囲を照合。語義欄が空の既存項は304項。公開詳細59項と匿名検索205件を確認。 [公開と残件の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-setsuyo-genkai-1854/evidence.json) [19時の7辞書集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261229-1900.md)

### 19:09 JST 辞林の既存24項を照合開始

辞林の218・222・227・237・262・290コマから、原文語義が空の既存24項をCodexが担当。Dotの先行範囲と照合した。 [対象コマと項目ID](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/jirin-overview-first-senses-1818/first/scope.json)

### 19:04 JST 言海の独立11索引を原画像照合

89〜541コマの11索引をCodex担当に追加。Dotの直近担当コマを除外。 [索引IDと出典](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-setsuyo-genkai-1854/genkai-independent/scope.json)

### 19:00 JST 7辞書の公開件数

大日本国語辞典121,064、下學集2,938、類聚名義抄32,607、色葉字類抄4,445、節用集7,279、辞林37,906項。言海は語義付き38,657／39,409項。大日本国語辞典の未登録OCR候補751件、節用集は朱点8,226／8,498箇所判定、残272箇所、下學集の原画優先86箇所。

18時台の公開確認はCodexが大日本国語辞典0項、言海の語義32項、下學集2項、節用集3項、色葉字類抄16項。Dotが辞林0項、色葉字類抄0項、節用集7項、言海の語義20項。既存項目の辞林への語義追補は44項。ほかの既存項目の語義追補・訂正は139項。 [7辞書の19時集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261229-1900.md) [出典と集計の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-source-proof-20261229-1900.json)

### 18:54 JST 節用集91・93・96・98・99コマを照合開始

節用集の残る朱点をCodexが担当。各コマの公開済み項目と過去の非見出し判定は照合済みとして除外。 [対象コマ](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-setsuyo-genkai-1854/setsuyo-scope.json)

### 18:51 JST 言海25項と節用集3項を本登録

言海は原画像で25項に語義を追補。旧OCRの連結を分割し、旧14 IDからの転送、旧引用・検索語形の保持を確認した。公開語義付き38,648／39,409項、残761項。残件の一括照合から、158コマ316項の確認票171枚を1.53秒で生成した。

節用集は「大臣殿」「山門」「難」を本登録し、既存5項の大字の引用矩形を原画に沿って限定した。旧公開ID・引用文字列・OCR文字範囲・検索語形を保持。45・60・70・72コマの8朱点は非見出しと確定した。朱点の判定8,215／8,498箇所、本登録7,256箇所、非見出し959箇所、残283箇所。Dot分を含む本DBの集計。公開詳細33項と匿名検索119件を確認。 [本登録と残件の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-setsuyo-genkai-1833/evidence.json)

### 18:35 JST 言海の短い語義15項を照合開始

76〜504コマから担当を索引IDで指定。Dotの直近担当範囲を除外。 [原画と対象索引](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-setsuyo-genkai-1833/genkai-short/scope.json)

### 18:33 JST 節用集45・47・60・70・72コマを照合開始

Dotが進める11・12・23・29・41コマを除き、Codexは45・47・60・70・72コマの未確定朱点を担当。 [対象範囲](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-setsuyo-genkai-1833/setsuyo-scope.json)

### 18:31 JST 節用集と言海の完了を優先

節用集は朱点の判定8,202／8,498箇所。本登録7,252箇所、非見出し950箇所、残296箇所。Codexの64・102・104コマでは7箇所を非見出しと確認。102コマ「難」の大字は既存「標」「言」と引用枠が競合して保留。すでに公開済みの57候補を同じ原画像と朱点の公開IDに関連付け、未登録候補との同一ID重複は0件。匿名検索80件を検証。

言海は74・83コマの「鐙」「惡對」「扇拍子」「芥」4項に原文語義を追加。旧4項を出典付きで保全し、公開IDへの転送を検証。語義付きは38,623／39,409項、残786項。Dotの登録も合算済み。

大日本国語辞典の既存134項に152語義、辞林の既存44項に60語義を追補。色葉字類抄16項と下學集2項を新規登録。5辞書の公開詳細200項と匿名検索602件を検証。 [本登録と現在の件数](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-setsuyo-genkai-1821/evidence.json)

### 18:24 JST 言海74・83コマの8項を照合開始

属するコマの全体ではなく、この8索引をCodexが担当。既存の作業範囲195〜252コマと併行し、直近のDot担当コマと重複しない。 [対象索引と原画](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-setsuyo-genkai-1821/genkai-74-83/scope.json)

### 18:22 JST 節用集の64・102・104コマを照合開始

節用集と言海の完了を優先。節用集64・102・104コマの未確定朱点はCodex担当。Dotが直前に確認中の4・30・40コマと19コマを除く。 [担当範囲](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-setsuyo-genkai-1821/setsuyo-scope.json)

### 18:06 JST 辞林の既存54項を照合開始

辞林の228・229・234・239・247・248・253・258・263・264・291・292コマから、原文語義が空の既存54項をCodexが担当。Dotの先行範囲と照合した。 [対象コマと項目ID](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/jirin-overview-first-senses-1755/second/scope.json)

### 18:00 JST 7辞書の公開件数

大日本国語辞典121,064、下學集2,936、類聚名義抄32,607、色葉字類抄4,429、節用集7,269、辞林37,906項。言海は語義付き38,605／39,409項。大日本国語辞典の未登録OCR候補751件、節用集の未解決260件、下學集の原画優先91箇所。

17時台の公開確認はCodexが大日本国語辞典213項、言海の語義5項、下學集0項、節用集0項、色葉字類抄32項。Dotが辞林0項、色葉字類抄0項、言海の語義43項。既存項目の辞林への語義追補は136項。ほかの既存項目の語義追補・訂正は19項。 [7辞書の17時集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261229-1800.md) [出典と集計の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-source-proof-20261229-1800.json)

### 17:58 JST 辞林の語義を追加

3コマで確認した16項に18語義を本登録。原OCRの27範囲と匿名検索50件が一致。語義欄が空の既存項は370件。 [登録と原OCR引用の検証](.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1758/evidence.json)

### 17:58 JST 辞林の既存18項を照合開始

辞林の224・241・292コマから、原文語義が空の既存18項をCodexが担当。Dotの先行範囲と照合した。 [対象コマと項目ID](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/jirin-overview-first-senses-1755/first/scope.json)

### 17:56 JST 色葉字類抄32項を本登録

原画から大字32項を本登録し、5項は傍訓からも検索可能。大字・欄境界の4候補と、既存の出典枠と重なる草子の傍訓は保留。辞林の次の72項は14コマにまとめて準備した。 今回分の公開詳細254項と匿名検索652件を検証。 [公開検証](.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1756/evidence.json)

### 17:51 JST 大日本国語辞典の現行OCR候補を全件判定

未照合121件と保留40件を原画で照合し、新規135項・86語義を本登録。2候補は読み・出典を既存公開IDに追補し、24候補は本文・用例・図注として除外。本DB上に残る751候補は全件を原画で対象外と確認し、現行台帳の未照合・保留は0件。公開121,064項。旧15項の誤配引用32箇所を原画に沿って移管し、既存の詳細と検索フォームを履歴に保存した。OCRから漏れた見出しと、すでに登録した欄の残る精査は全巻照合で扱う。

辞林の既存70項に88語義を本登録し、原OCRの154範囲を照合。語義が空の既存項は456件から386件。公開詳細222項と匿名検索615件で登録結果を確認。 [登録と残候補の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1751/evidence.json)

### 17:38 JST 辞林の既存72項を照合開始

辞林の219・226・231・233・235・243・246・251・252コマから、原文語義が空の既存72項をCodexが担当。Dotの先行範囲と照合した。 [対象コマと項目ID](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/jirin-overview-first-senses-1711/scope.json)

### 17:32 JST 大日本国語辞典の残る未照合121件を準備

Dotの過去の担当をコマ全体で除く代わりに、同じ候補IDを照合した。未照合121件は重複せず、75コマの原画像から確認票を3.43秒で作成。Codexの照合範囲とする。 [候補IDと担当](.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dain-all-open-originals-1732/scope.json)

### 17:30 JST 大日本国語辞典78項、言海5項を本登録

大日本国語辞典の新規78項・62語義を本登録し、同一の原画位置にある9候補を既存の公開IDに関連付けた。第3巻412コマでは旧項目2件の引用を原画に沿って訂正し、新規2項の読みとして登録した。座標由来のID照合を241候補で94.82秒から0.18秒に短縮し、広域照会で得た4一致を再現。原画像131コマから残候補154件の確認票を作成。現在の残候補は未照合121件、保留40件。

辞林は既存50項に61語義を追加し、元OCRの106範囲を照合。既存の語義未登録は456項。言海208コマは5項を本登録し、旧4行の27引用を保持。旧ID4件の公開転送を検証。 公開詳細144項と匿名検索426件を確認。 [本番検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1730/evidence.json)

### 17:03 JST 辞林の既存54項を照合開始

辞林の225・227・230・232・242・254コマから、原文語義が空の既存54項をCodexが担当。Dotの先行範囲と照合した。 [対象コマと項目ID](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/jirin-overview-first-senses-1657/second/scope.json)

### 17:00 JST 7辞書の公開件数

大日本国語辞典120,851、下學集2,936、類聚名義抄32,607、色葉字類抄4,397、節用集7,268、辞林37,906項。言海は語義付き38,557／39,409項。大日本国語辞典の未登録OCR候補975件、節用集の未解決260件、下學集の原画優先91箇所。

16時台の公開確認はCodexが大日本国語辞典304項、言海の語義3項、下學集6項、節用集1項、色葉字類抄65項。Dotが辞林0項、色葉字類抄0項、言海の語義104項。既存項目の辞林への語義追補は172項。ほかの既存項目の語義追補・訂正は3項。 [7辞書の16時集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261229-1700.md) [出典と集計の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-source-proof-20261229-1700.json)

### 16:58 JST 辞林18項の語義を追加

辞林は抽出範囲を最初の語義までに絞り、照合対象72項を7コマに集約。先行した2コマの18項に20語義を本登録し、原OCRの29範囲を照合した。残る語義未登録の既存見出しは506項。色葉字類抄の銚子に原画の傍訓テウシを追補し、今回の傍訓追加は計8項。大日本国語辞典は次の候補100件を83コマから3.99秒で準備した。 3辞書の公開詳細160項、匿名検索454件が一致。 [本番検証の証跡](.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1658/evidence.json)

### 16:58 JST 辞林の既存18項を照合開始

辞林の242・250コマから、原文語義が空の既存18項をCodexが担当。Dotの先行範囲と照合した。 [対象コマと項目ID](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/jirin-overview-first-senses-1657/first/scope.json)

### 16:53 JST 大日本国語辞典65項、色葉字類抄28項を本登録

大日本国語辞典は65項・66語義を本登録し、公開は120,851項。候補144件中、本文・引用・図の断片64件を原画で除外し、15件を保留。既存出典との重複が認められた2件は、確定した欄を先に登録した。残るOCR候補975件は座標キャッシュを再利用して0.150秒で照合した。内訳は原画で除外済み649件、未照合295件、保留31件。

色葉字類抄は原画の大字28項を本登録し、うち7項は傍訓を追加。8候補と既存出典に重なる傍訓2件を保留。辞林は既存49項に73語義を追加し、元の引用131範囲を検証。語義が空の既存項は573件から524件。3辞書の公開詳細142項と匿名検索397件で一致。 [本番検証の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1653/evidence.json)

### 16:44 JST 辞林の既存54項を照合開始

辞林の217・219・226・228・229・233・234・238・239・241・243・246・249・252・253・254・255・258・264コマから、原文語義が空の既存54項をCodexが担当。Dotの先行範囲と照合した。 [対象コマと項目ID](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/jirin-wide-sense-reuse-1641/scope.json)

### 16:40 JST 大日本国語辞典140項、色葉字類抄33項を本登録

大日本国語辞典は144候補から140項・159語義を本登録。公開120,786項。未登録OCR候補1,040件を既存の判定と照合し、原画像で本文・引用・図注と確認済みの585件を分けた。未照合375件、保留80件。色葉字類抄は33項を追加し、うち7項は原画像の傍訓からも検索できる。公開4,369項。

辞林は既存52項に71語義を追補し、原OCRの140範囲を確認。語義欄が空の既存見出しは625項から573項。言海の杵と黍に語義を登録し、別項のきねときびの該当語義を元の索引IDで復元。原OCRの引用と旧検索情報を保存し、旧OCRの重複1項も転送を確認した。 公開詳細229項と匿名検索661件が一致。 [本番検証の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1640/evidence.json)

### 16:21 JST 辞林の既存54項を照合開始

辞林の222・223・225・227・231・232・235・242・243・251・257コマから、原文語義が空の既存54項をCodexが担当。Dotの先行範囲と照合した。 [対象コマと項目ID](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/jirin-wide-sense-reuse-1621/scope.json)

### 16:19 JST 大日本国語辞典99項、色葉字類抄4項、下學集6項、節用集1項を本登録

大日本国語辞典の140候補は99項・126語義を本登録。本文・引用・図注37件を除外し、見出し2件と出典競合2件を保留した。公開120,646項、未登録OCR候補1,180件。

辞林は54候補から既存53項に79語義を追補し、原OCRの158範囲を照合。語義が空の既存見出しは678項から625項。色葉字類抄の4項のうち「不肖」は72・110コマの別項を匿名検索で照合。公開4,336項。下學集は朱点6箇所を本登録し、公開2,936項、原画優先91箇所。

節用集103コマの青闈は、同じ版面の朱点なし官名7項の原画範囲と別の位置にあると確認し、本登録した。公開7,268項、未解決260件。版241は scripts/verify-editorial 241 --since 240 を通過。言海212コマの蝮は混入した隣項の傍訓を旧引用に保管し、本登録と旧IDの転送を確認した。 公開詳細165項と匿名検索522件が一致。 [本番検証の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1618/evidence.json)

### 16:07 JST 辞林の既存54項を照合開始

辞林の224・230・231・236・247・248・250コマから、原文語義が空の既存54項をCodexが担当。Dotの先行範囲と照合した。 [対象コマと項目ID](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/jirin-wide-sense-reuse-1607/scope.json)

### 16:00 JST 7辞書の公開件数

大日本国語辞典120,547、下學集2,930、類聚名義抄32,607、色葉字類抄4,332、節用集7,267、辞林37,906項。言海は語義付き38,450／39,409項。大日本国語辞典の未登録OCR候補1,279件、節用集の未解決261件、下學集の原画優先97箇所。

15時台の公開確認はCodexが大日本国語辞典513項、言海の語義6項、下學集0項、節用集0項、色葉字類抄20項。Dotが辞林0項、色葉字類抄0項、言海の語義149項。既存項目の辞林への語義追補は135項。ほかの既存項目の語義追補・訂正は2項。 [7辞書の16時集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261229-1600.md) [出典と集計の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-source-proof-20261229-1600.json)

### 15:56 JST 隔離検証済みの大日本国語辞典3項を本登録

過去の検証済みレシートと現行の未登録候補を0.53秒で突合し、13項を抽出。以呂波假名・濟口證文・取附環の3項・3語義を本登録し、出典が競合した10件は保留した。公開120,547項、未登録OCR候補1,279件。今回の公開詳細は336項、匿名検索は1,020件。 [登録と照合の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1556/evidence.json)

### 15:54 JST 化學の「なふとーる」へ語義を追補

今回公開した化學見出しに、隔離検証済みの語義1件を追補。同形の植物見出しは別ID・別出典で保全した。大日本国語辞典の今回の237項に含め、公開件数への加算は一度。大日本・辞林・言海の公開詳細333項と匿名検索1,011件が一致した。 [本番確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1554/evidence.json)

### 15:50 JST 大日本国語辞典237項、言海の語義3項を本登録

大日本国語辞典は取得済みの原画像から288候補を照合し、237項・255語義を公開。本文・引用・図注45件を除外し、字形2件と登録時の出典競合4件を保留した。公開120,544項、未登録OCR候補1,282件。以下／已下などの4項は同じ公開IDのまま異表記5件でも検索可能にした。

辞林は94候補のうち既存93項へ100語義を追補し、出典競合1件を保留した。原OCRの181範囲が一致し、見出し確定済みで語義欄が空の対象は771項から678項。言海199コマの筋・磬・きんは、交差していた旧引用を対象の項目ごとに分け、旧ID2件からの転送を確認。公開詳細333項と匿名検索1,010件が一致。 [本登録と照合の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1547/evidence.json)

### 15:43 JST 辞林の既存46項を照合開始

辞林の218・219・220・221・229・239・249・255・257・258・260・261・262・263・264・274・278・284・286・287・290・292・300コマから、原文語義が空の既存46項をCodexが担当。Dotの先行範囲と照合した。 [対象コマと項目ID](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/jirin-confirmed-heading-senses-1541/scope.json)

### 15:34 JST 辞林の既存48項を照合開始

辞林の226・227・228・231・238・240・242・245・254・259・289コマから、原文語義が空の既存48項をCodexが担当。Dotの先行範囲と照合した。 [対象コマと項目ID](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/jirin-confirmed-heading-senses-1530/scope.json)

### 15:29 JST 大日本国語辞典135項、色葉字類抄20項、言海の語義3項を本登録

大日本国語辞典の144候補は公開135項、本文・引用9件。金葉と薩摩琵琶は別項として新規公開し、禁厭とさつまはぜは既存IDを保って語義の境界を訂正した。下鬘は拡大画像で字形を訂正し、同じIDで語義も公開。公開120,307項、未登録OCR候補1,519件。

辞林は48候補のうち42項に43語義を追補。公開IDを保持し、原OCRの出典80範囲が一致した。見出し確定済みで語義欄が空の対象は813項から771項。言海は叩・杖・河豚の3項・10語義を公開し、原OCRの23範囲を照合。語義付きは38,416／39,409項。

色葉字類抄の47候補は公開20項、分類標18箇所、保留9件。別出典の既存同表記10項と新規20項を匿名検索。公開4,332項。今回の本番反映340項と既存同表記10項の公開詳細を照合した。 [本登録と照合の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1529/evidence.json)

### 15:10 JST 大日本国語辞典138項を本登録、辞林の48項を照合開始

取得済み18コマの146候補は公開138項・212語義、本文・引用5件、字形保留2件、見出し競合1件。未登録OCR候補1,654件。公開詳細138項と匿名検索480件が一致した。 [本登録と照合の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1511/evidence.json)

辞林の219・222・223・230・241・247・250・256コマのうち、見出しと読みが公開済みで語義が未登録の48項をCodexが担当。Dotの先行作業に含まれない項目IDを照合票に固定した。 [対象コマと項目ID](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/jirin-confirmed-heading-senses-1510/scope.json)

### 15:00 JST 7辞書の公開件数

大日本国語辞典120,034、下學集2,930、類聚名義抄32,607、色葉字類抄4,312、節用集7,267、辞林37,906項。言海は語義付き38,295／39,409項。大日本国語辞典の未登録OCR候補1,792件、節用集の未解決261件、下學集の原画優先97箇所。

14時台の公開確認はCodexが大日本国語辞典837項、言海の語義5項、下學集4項、節用集2項。Dotが辞林0項、色葉字類抄0項、言海の語義143項。既存項目の辞林への語義追補は0項。ほかの既存項目の語義追補・訂正は125項。 [7辞書の15時集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/hourly-20261229-1500/report-corrected.md) [出典と集計の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/hourly-20261229-1500/report-corrected-proof.json)

今回の更新全体では公開詳細616項と匿名検索1,522件が一致。次の146候補は取得済み18コマを再利用し、照合票を1.39秒で生成した。 [今回の公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1458/verified-turn.json)

### 14:58 JST 大日本国語辞典130項を本登録

取得済み22コマの145候補のうち130項・97語義を公開。本文・引用10件を除外し、欄境界1件と出典競合4件を保留した。未登録OCR候補1,792件。公開詳細130項と匿名検索347件を0.86秒で確認した。 [本登録と照合の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1458/evidence.json)

### 14:53 JST 大日本国語辞典111項、言海の語義3項、下學集3項を本登録

大日本国語辞典の128候補は公開111項、本文・引用15件、字形保留2件。言海の島・萎・ひじはは原画15箇所を照合し、既存索引IDを保持して旧ID2件の転送も検証した。下學集は関板・搗栗・別コマの梅花を公開し、公開2,930項、原画優先97箇所。公開詳細117項と匿名検索273件を1.26秒で照合した。

大日本国語辞典の未登録OCR候補は1,922件。過去41回分の校訂票から判定636件を現行OCRに0.41秒で結び直し、うち本文・引用194件を再確認の対象から外した。次の145候補は取得済みの22コマから選び、照合票を1.61秒で生成した。 [本登録と照合の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1453/evidence.json)

### 14:42 JST 大日本国語辞典333項、節用集「可準」を本登録

大日本国語辞典の390候補は本登録333項、本文・引用53件、字形・欄境界保留4件。曲庵は隣の項目から分け、摩醯首羅天王の見出しと語義を既存IDで訂正した。既存34項に34語義を追補し、出典が競合した7件は保留した。未登録OCR候補2,033件のうち305件は同じOCR範囲ですでに本文・引用等と判定済み。

節用集95コマの「可準」を登録し、公開7,267項、未解決261件。傍訓は保留。版240は `scripts/verify-editorial 240 --since 239` を通過。今回の公開詳細369項と匿名検索902件を3.21秒で照合した。 [本登録と照合の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1442/evidence.json)

### 14:24 JST 大日本国語辞典159項、言海2項、下學集1項を公開

大日本国語辞典の190候補は、公開159項、本文・引用など30件、字形保留1件。煮賣・煮賣酒屋を欄順に分け、既存の煮賣はIDを保持して読みと語義を訂正した。未登録OCR候補は2,366件。言海は橘・ひめの2項に語義を登録し、出典15箇所と旧ID1件の転送が一致した。下學集は茹物を追加し、公開2,927項・原画優先100箇所。

今回の公開詳細356項と匿名検索1,088件が2.93秒で一致した。OCRの見出し幅などで確認順を付け直し、既判定の5組を順に検証に回したところ、上位412件の公開可能数は379件から402件に増えた。この順序で次の135コマ・218候補の照合票を8.62秒で生成した。 [本登録と照合の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1424/evidence.json)

### 14:11 JST 大日本国語辞典104項を本登録し、89項を更新

60コマの120候補から104項・109語義を本登録した。本文・引用15件を除外し、字形1件を保留。未登録OCR候補は2,525件。先行公開済み87項に原文126語義を追補し、他項の出典と競合した2項を保留した。別の2項は原画像の欄またぎを確認して祖母子結・三割劒酸漿草に訂正し、既存IDを保持した。

公開詳細193項と匿名検索607件が一致した。次の原画像100コマ・190候補の照合票を5.93秒で生成した。 [本登録と照合の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1410/evidence.json)

### 14:02 JST 節用集「杖」を本登録

82コマの朱点直下にある「杖」を原画像で確認して本登録した。傍訓は保留。公開7,266項、未解決262件。版239は `scripts/verify-editorial 239 --since 238` を通過した。

大日本国語辞典・言海・下學集・節用集の今回の公開詳細499項と匿名検索1,171件をまとめて照合し、すべて一致した。大日本国語辞典は先行公開した見出しのうち、語義追補候補108項・原画像48コマの照合票を用意した。 [本登録と照合の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-fields-1358/evidence.json)

### 14:00 JST 7辞書の公開件数

大日本国語辞典119,197、下學集2,926、類聚名義抄32,607、色葉字類抄3,052、節用集7,265、辞林37,906項。言海は語義付き38,147／39,409項。大日本国語辞典の未登録OCR候補2,629件、節用集の未解決263件、下學集の原画優先101箇所。

13時台の公開確認はCodexが大日本国語辞典966項、言海の語義15項、下學集5項、節用集0項。Dotが辞林0項、色葉字類抄0項、言海の語義116項。既存項目の辞林への語義追補は0項。ほかの既存項目の語義追補・訂正は56項。 [7辞書の14時集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261229-1400.md) [出典と集計の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-source-proof-20261229-1400.json)

### 13:57 JST 大日本国語辞典111項を追加公開

追加60コマの120候補から111項・77語義を本登録した。字形と出典競合は各1件を保留し、本文・引用の7件を除外した。全巻の未登録OCR候補は2,629件。13時35分以降に反映した3辞書の公開詳細498項と匿名検索1,170件はすべて一致した。

原画像ごとに一度だけ展開し、候補ごとの出典、見出し一覧、拡大一覧をまとめて生成した。同じ60コマ・120候補を交互に3回測定し、出力10ファイルの全バイト一致を確認。生成時間の中央値は7.54秒から3.19秒に短縮した。 [本登録と速度計測の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1357/evidence.json)

### 13:50 JST 大日本国語辞典346項、言海5項、下學集1項を反映

大日本国語辞典の追加173コマで394候補を照合し、346項・93語義を本登録した。16候補は字形・境界・出典競合で保留し、32候補は本文や引用として対象外とした。先行公開済み35項に原文48語義を既存IDで追補し、競合した10項は保留した。全巻の未登録OCR候補は2,740件。過去の判定と原OCRハッシュを照合し、うち200件は対象外の記録を再利用、134件は保留と確認した。

言海は担当範囲の5項に原文語義を追加し、出典20箇所と旧公開ID5件の転送を照合した。下學集は51コマの膾（ナマス）を本登録し、32コマの鱠（ナマス）の詳細が一致することを確認した。全巻の原画優先箇所は101。3辞書の公開詳細387項と匿名検索881件が5.78秒で一致した。 [本登録と照合の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1350/evidence.json)

### 13:32 JST 大日本国語辞典40項、言海5項を追加し、大日本国語辞典21項に語義を追補

大日本国語辞典の拡大照合で40項・28語義を本登録し、全巻の未登録OCR候補は3,086件。原画像150コマの421候補は公開337項、字形・境界の保留28件、出典競合1件、本文・引用など対象外55件。先行公開した21項には原文28語義を既存IDで追補した。次の148コマ・344候補の照合票を作成し、NDLが再試行時も取得を拒否した2コマの4候補は保留した。

言海は既存索引5項に6語義を本登録し、原文出典26箇所と旧公開ID5件の転送を確認した。今回の3辞書の公開詳細471項と匿名検索1,221件が追補後の状態で一致した。 [本登録と照合の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1331/evidence.json)

### 13:21 JST 大日本国語辞典297項、下學集4項を追加公開

大日本国語辞典は原画像150コマの421候補を判定し、297項・161語義を本登録した。うち179項は見出しなど確定欄を先行公開した。字形・項目境界は68件、既存出典との競合は1件を保留し、本文・引用など55件を除外した。全巻の未登録OCR候補は3,126件。

下學集は五臟・師子身中虫・鬭諍・文庫（アゼクラ）の4項を本登録した。文庫は27・28コマの両方で印刷位置を照合し、先に公開した28コマの出典を保持した。全巻の朱点3,343箇所を照合し、公開2,925項、原画優先102箇所。前便を含めた3辞書の公開詳細426項と匿名検索1,064件は全件一致した。 [本登録と照合の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1320/evidence.json)

### 13:08 JST 大日本国語辞典120項、言海5項を追加公開

大日本国語辞典の残り150候補から120項・81語義を本登録した。うち57項は見出しなど確定欄を先行公開した。この300候補の内訳は公開233項、保留49件、本文・引用で対象外18件。全巻の未登録OCR候補は3,423件。

言海は索引5項に8語義を追加し、出典31箇所を照合。本登録時点は語義付き38,004／39,409項。2辞書の公開詳細125項と匿名検索340件が一致した。次の大日本国語辞典421候補は150コマから照合票を作成した。 [本登録と照合の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1307/evidence.json)

### 13:01 JST 大日本国語辞典52項を追加公開

13時集計の後、追加52項・30語義を本登録した。原画像100コマの300候補中、判定済み150件は公開113項、保留25件、本文・引用で対象外12件。残る150候補は照合票を準備済み。全巻の未登録OCR候補は3,543件。

今回の作業で大日本国語辞典589項・210語義、言海6項・9語義を追加した。公開詳細595項と匿名検索1,356件が全件一致した。 [本登録と照合の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1301/evidence.json)

### 13:00 JST 7辞書の公開件数

大日本国語辞典118,231、下學集2,921、類聚名義抄32,607、色葉字類抄3,052、節用集7,265、辞林37,906項。言海は語義付き37,984／39,409項。大日本国語辞典の未登録OCR候補3,595件、節用集の未解決263件、下學集の原画優先106箇所。

12時台の公開確認はCodexが大日本国語辞典1101項、言海の語義23項、下學集0項、節用集0項。Dotが辞林0項、色葉字類抄0項、言海の語義191項。既存項目の辞林への語義追補は0項。ほかの既存項目の語義追補・訂正は0項。 [7辞書の13時集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261229-1300.md) [出典と集計の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-source-proof-20261229-1300.json)

### 12:57 JST 大日本国語辞典85項を追加公開

拡大再照合で保留24項・21語義を本登録した。別の1候補は既存項目の見出しと引用範囲が一致したため登録から除外した。新規100コマの300候補を準備し、先頭76候補から61項・25語義を追加した。そのほか10件は確認待ち、5件は本文・引用で対象外。次の224候補は照合票を作成した。全巻の未登録OCR候補は3,595件。

今回の作業で大日本国語辞典537項・180語義、言海6項・9語義を追加した。公開詳細543項と匿名検索1,227件は全件一致した。 [本登録と照合の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1256/evidence.json)

### 12:52 JST 大日本国語辞典265項を追加公開

新規100コマの317候補を判定し、265項・77語義を本登録した。204項は見出しなど確定欄を先行公開した。字形・項目境界は29件保留、本文・引用・図注は23件除外。出典が重なる欄は保留し、同じ項目にある確定見出しを公開した。全巻の未登録OCR候補は3,680件。

直前の大日本国語辞典187項・言海6項と合わせ、公開詳細458項と匿名検索1,028件を3.18秒で照合し、全件一致した。 [本登録と照合の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1251/evidence.json)

### 12:45 JST 大日本国語辞典187項、言海6項を追加公開

大日本国語辞典は新規60コマの208候補を判定し、187項・57語義を本登録した。139項は見出しなど確定欄を先行公開した。本文・引用は18件、字形・境界の保留は3件。全巻の未登録OCR候補は3,945件。

言海は原画像の確定6項に9語義を登録し、原OCR出典20箇所が一致した。本登録時の語義付き公開は37,950／39,409項。大日本国語辞典と合わせた193項の公開詳細と匿名検索446件が一致した。

次の317候補を原画像100コマでまとめて準備した。原画像の取得前に同じ巻のIIIFキャンバス情報をまとめる処理へ変更した。100コマの画像URL・OCRハッシュ・巻・画像寸法が全件一致し、メタデータ照合は中央値0.756秒から0.629秒になった。 [今回の本登録と照合の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1239/evidence.json)

### 12:30 JST 大日本国語辞典126項、言海10項を追加公開

保存済みの原画像を拡大し、大日本国語辞典の保留から126項・66語義を本登録した。うち75項は見出しなど確定欄を先行公開した。全巻の未登録OCR候補は4,132件。言海は10項・13語義を追加し、原本の出典31箇所を照合した。隣接する公開済み6項の詳細は前後で一致した。

言海の事前照合は、画像だけの転写本文内の文字位置を原OCRの範囲として扱わないよう修正した。同一スナップショットで担当57項を比較すると、独立候補は0件から35件、分割候補は2件から17件に増えた。確定した5項を本登録し、残りは原画像の照合票を生成した。今回の公開詳細136項と匿名検索365件は全件一致した。 [登録と確認の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1230/evidence.json)

### 12:15 JST 大日本国語辞典383項、言海6項を追加公開

大日本国語辞典は380候補と270候補の判定を終えた。380候補は公開271項、270候補は公開167項。12時01分の報告以降は383項・88語義を追加し、うち302項は見出しなど確定欄を先行公開した。2組に残る212候補は字形・境界の要確認156件、既存出典との競合2件、本文・引用の文字列54件。全巻の未登録OCR候補は4,258件。

言海は散樂・手纒・玉箒・團子火矢・飄石・火取玉の6項に原文7語義を追加し、出典14箇所の一致を確認した。2辞書の詳細389項と匿名検索840件が一致した。 [登録と確認の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1215/evidence.json)

### 12:01 JST 大日本国語辞典55項、言海1項を追加公開

新たに取得した95コマの380候補から、先頭81候補を判定した。55項・5語義を本登録し、残る299候補の照合票を用意した。全五巻で未登録のOCR候補は4,641件。言海の「撫子」は原文2語義を本登録し、出典9箇所を確認した。

11時55分の大日本国語辞典466項を含む今回の公開詳細522項、匿名検索1,154件を一括で照合した。12時の集計は別に固定した。 [登録と確認の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1201/evidence.json)

### 12:00 JST 7辞書の公開件数

大日本国語辞典117,130、下學集2,921、類聚名義抄32,607、色葉字類抄3,052、節用集7,265、辞林37,906項。言海は語義付き37,770／39,409項。大日本国語辞典の未登録OCR候補4,696件、節用集の未解決263件、下學集の原画優先106箇所。

11時台の公開確認はCodexが大日本国語辞典2198項、言海の語義5項、下學集16項、節用集3項。Dotが辞林0項、色葉字類抄0項、言海の語義216項。既存項目の辞林への語義追補は0項。ほかの既存項目の語義追補・訂正は0項。 [7辞書の12時集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261229-1200.md) [出典と集計の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-source-proof-20261229-1200.json)

### 11:55 JST 大日本国語辞典466項を追加公開

原画像115コマの802候補すべてを判定した。7便で655項・200語義を本登録し、前回の報告以降は466項・131語義を追加した。追加分の336項は、見出しや読みなど原画で確定した欄を先行公開した。802候補のうち残る147件は字形・境界の再確認125件、既存出典との競合1件、本文・引用の文字列21件。全巻の未登録OCR候補は4,696件。

新規466項の公開詳細と匿名検索1,048件を一括で照合し、全件一致した。 [登録と確認の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1155/evidence.json)

### 11:49 JST 大日本国語辞典189項、節用集3項を追加公開

全五巻の原画像115コマを追加し、802候補の照合票を作成した。先頭234候補から189項・69語義を本登録し、うち127項は見出し欄を先行公開した。字形・境界の再確認40件、既存出典との競合1件、本文・引用の文字列4件。残る568候補の照合票は用意済み。全巻の未登録OCR候補は5,162件。

節用集の奧藏、絳、粧粉を版238で本登録し、公開7,265項、未解決263件。「粧粉」は17コマのベニと別に、93コマのシャウフンを出典付きで登録した。大日本国語辞典の先行分と下學集も含め、3辞書の公開詳細636項と匿名検索1,410件をまとめて照合した。 [登録と確認の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1150/evidence.json)

### 11:41 JST 大日本国語辞典440項、下學集4項を追加公開

保存済みの48コマを使って大日本国語辞典483候補を確認した。3便で440項・100語義を本登録し、うち350項は見出し、読みなど確定欄を先行公開した。残る43候補は字形・境界の再確認28件、出典・重複の競合6件、本文・引用の文字列9件。候補ID・原画像・座標を記録した。全五巻の未登録OCR候補は5,351件。原OCR位置の再照合は0.254秒。

下學集は蛇・舄・通玄寺・筍干の4項を本登録し、公開2,921項、原画優先106箇所。2辞書の公開詳細444項と匿名検索975件を一括で検証した。 [登録と確認の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1145/evidence.json)

### 11:30 JST 大日本国語辞典974項、言海5項、下學集8項を追加公開

大日本国語辞典は213コマの1,285候補を判定し、9便で1,103項・304語義を本登録。うち799項は見出し欄を先行公開した。11時08分の報告後は974項・251語義を追加。字形・境界などの保留97件、出典・重複の競合5件、本文・引用の文字列80件を、候補IDと画像座標付きで記録した。未登録OCR候補は5,791件。

更新版の言海校訂コマンドで、担当範囲の14候補を13枚の原画像にまとめた。確定した5項・10語義を本登録し、原本引用29箇所と旧公開ID5件の転送を確認。下學集は朱点の見出し8項を本登録し、公開2,917項、原画優先110箇所。3辞書の詳細987項と匿名検索2,192件を一括検証した。6辞書の校訂一覧を更新し、既存の公開語義との関連738件を照合した。 [登録と確認の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1130/evidence.json)

### 11:08 JST 大日本国語辞典129項、下學集4項を追加公開

大日本国語辞典は次の候補群の先頭146件を照合し、129項・53語義を本登録。76項は確認済みの見出し欄を先行公開した。未登録OCR候補は6,765件。次の候補群は取得済み213コマから1,285候補を用意し、短い画像で見出しが切れる可能性のある484候補は広い画像も生成した。取得できなかった2コマの10候補は別に記録した。

下學集は鰹・柚子・諡号・蛾を本登録し、公開2,909項。朱点の原画優先箇所は118、既存見出し近傍の確認候補は172箇所。10時59分の言海6項は11時集計に含めた。3辞書の公開詳細139項と匿名検索315件をまとめて確認。 [公開検証と残件](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1105/evidence.json)

### 11:00 JST 7辞書の公開件数

大日本国語辞典114,932、下學集2,905、類聚名義抄32,607、色葉字類抄3,052、節用集7,262、辞林37,906項。言海は語義付き37,500／39,409項。大日本国語辞典の未登録OCR候補6,894件、節用集は版237の未解決266件、下學集の原画優先122箇所。11時の集計表は版236の268件を表示したため、公開済みの版237の2項を照合して台帳を訂正した。 [節用集の版差分](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/hourly-20261229-1100/setsuyo-v237-reconciliation.json)

10時台の公開確認はCodexが大日本国語辞典1888項、言海の語義65項、節用集2項。Dotが辞林0項、色葉字類抄0項、言海の語義163項。既存項目の辞林への語義追補は0項。ほかの既存項目の語義追補・訂正は0項。 [7辞書の11時集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261229-1100.md) [出典と集計の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-source-proof-20261229-1100.json)

### 10:55 JST 大日本国語辞典909候補を処理し755項を本登録

5巻175コマの909候補を欄別に確認し、755項・225語義を本登録。うち530項は見出し欄を先行公開し、語義を保留した。字形・境界などの再確認98件、既存出典または同便内の競合6件、本文・引用の文字列50件を、候補ID・原画像・座標付きで記録。公開詳細755項、同じIDが返る匿名検索1,696件を確認。未登録OCR候補は6,894件で、原OCR上の座標は全件照合済み。 [候補ごとの判定と公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1055/evidence.json)

### 10:41 JST 大日本国語辞典650項、言海27項、節用集2項を追加公開

大日本国語辞典は保存済み原画像252コマの847候補を判定し、6便で785項・184語義を本登録。うち601項は見出し欄を先行公開し、語義を保留した。原字・境界の再確認40件、既存出典との競合1件、本文中の文字列21件を、候補ID・原画像・座標付きで記録。10時22分の135項以降に650項・153語義を追加し、未登録OCR候補は7,649件。

言海は381〜540コマの担当範囲で27項・31語義を本登録。原本引用88箇所と旧公開ID11件の転送を確認。全巻の語義付きは37,395／39,409項、残り2,014項。節用集は莠・芳條を新規公開し、版237の未解決266件、公開7,262項。3辞書の公開詳細679項・匿名検索1,539件を確認。 [847候補の処理結果と公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1040/evidence.json)

### 10:22 JST 大日本国語辞典135項を追加公開

保存済みの原画像252コマから847候補を抽出し、812候補の見出し欄を原本上の位置と組み合わせて9.66秒で表示用に準備した。先頭148候補を照合し、135項・31語義を本登録。104項は見出し欄を先に公開して語義を保留した。13候補は見出しの境界・字形または本文中の文字列として記録した。今回の匿名検索285件を確認。未登録OCR候補は8,299件。 [確定欄・原本位置・検索の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1022/evidence.json)

### 10:18 JST 大日本国語辞典336項と言海32項を追加公開

大日本国語辞典は見出し欄の画像をまとめて切り出し、144候補から134項、191候補から167項を本登録。両便の190項は見出し欄を先行公開し、語義を保留した。先行便35項を合わせて336項・150語義。未登録OCR候補は8,434件で、全五巻の原OCR座標照合は0.315秒。

言海381〜540コマの担当内から32項・35語義を本登録し、原本引用78箇所と旧公開ID21件の転送を確認。全巻は語義付き37,290／39,409項、残り2,119項。今回の公開詳細368項・匿名検索911件を確認。 [候補単位の登録・保留と検索の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1017/evidence.json)

### 10:01 JST 大日本国語辞典12項を追加公開

12項・10語義を本登録し、公開詳細12項と匿名検索34件を確認。出典が競合した「欲聞氣」は見出しと読みを公開し、品詞と語義を保留した。別の2項は段末・頁末の語義を保留。未登録OCR候補は8,767件。 [本登録と残件の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1001/evidence.json)

### 10:00 JST 7辞書の公開件数

大日本国語辞典113,044、下學集2,905、類聚名義抄32,607、色葉字類抄3,052、節用集7,260、辞林37,906項。言海は語義付き37,219／39,409項。大日本国語辞典の未登録OCR候補8,779件、節用集の未解決268件、下學集の原画優先122箇所。

9時台の公開確認はCodexが大日本国語辞典268項、言海の語義134項、節用集0項。Dotが辞林0項、色葉字類抄0項、言海の語義153項。既存項目の辞林への語義追補は0項。ほかの既存項目の語義追補・訂正は0項。 [7辞書の10時集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261229-1000.md) [出典と集計の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-source-proof-20261229-1000.json)

### 09:58 JST 言海35項を追加公開

言海は381〜540コマの第1便32項と、206コマで旧OCRの引用が三つの項目に分断されていた切味・綺麗・木綿の3項に、41語義を本登録した。旧公開ID12件の転送と匿名検索157件を確認。全巻は語義付き37,219／39,409項、残り2,190項。195〜252コマには未語義が15件ある。 [原本引用と公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0958/evidence.json)

### 09:51 JST 大日本国語辞典61項と言海18項を追加公開

大日本国語辞典は原画像の60候補に、隣の独立見出し「函數」を加え、61項・61語義を本登録した。既存出典と競合した3項は確定欄を公開し、競合欄を保留。別の2項は本文の境界を保留した。未登録OCR候補は8,779件。

言海は253〜380コマの18項・33語義を本登録した。125箇所の原本引用と旧公開ID8件の転送を確認。253〜380コマの未語義は77件。全巻は語義付き37,163／39,409項、残り2,246項。今回の2辞書の公開詳細79項・匿名検索260件を確認。 [登録検証の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0951/evidence.json)

**分担更新**。Codexは従来の担当に加え、言海381〜540コマのうちDotの選択範囲を除いた159索引を担当する。158項の原画像を3.15秒で照合用に準備し、別段にまたがる1項を個別確認に残した。 [対象索引の一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-p381-p540-0950/scope.json)

### 09:40 JST 言海47項と大日本国語辞典35項を追加公開

言海の253〜380コマで確定した47項を本登録。全巻の語義付きは37,117／39,409項、残り2,292項。253〜380コマの未語義は142件から95件。同範囲で先に割り当てた78索引のうち47項を公開。今回の言海全体は60項に72語義を追加した。

大日本国語辞典は既存OCRに対応する479候補の原画像120コマを照合用に準備。先頭36候補から35項・34語義を本登録し、1候補の競合を保留した。今回の大日本国語辞典は2便で71項・73語義。未登録OCR候補は8,839件。両辞書の公開詳細131項・匿名検索476件を確認。 [出典・公開・検索の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0940/evidence.json)

### 09:31 JST 言海の連結引用を分割して本登録

言海の195〜252コマは13項の語義を本登録し、未語義31件から18件。うち6項は4つの旧OCR項目に分断・連結されていた。全引用を原本の帰属先へ割り当て、旧公開IDの転送を確認。別の5項は、隣項に属する傍訓を旧資料の履歴に残し、確定本文を公開した。全巻は語義付き37,045／39,409項。

**分担更新**。Codexは195〜252コマの残件に加え、253〜380コマのうちDotの選択記録と重複しない78索引を担当する。 [対象索引の一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-p253-p380-0929/scope.json)

大日本国語辞典は36項・39語義を本登録。既存出典と競合した1候補と、別の1項の読みを保留した。未登録OCR候補8,874件。今回の公開詳細49項・匿名検索169件を確認した。 [登録と検証の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0931/evidence.json)

### 09:18 JST 146候補の欄別本登録と言海の語義追補

大日本国語辞典146候補を原画像で照合し、確定欄をまとめて136項、137語義本登録した。字形疑義2候補と出典競合2候補は保留、6候補は本文中の文字列。公開した項目でも、出典が重なる品詞などは欄単位で保留。全五巻の未登録OCR候補8,908件の出典座標を0.325秒で更新した。次の保存原画37候補も照合用に切り出した。

言海の195〜252コマは、既存索引19項に31語義を公開し、統合した旧暫定項目14件のURLを検証した。この担当範囲の未語義項は50件から31件。09:18時点の全巻は語義付き36,999／39,409項。今回のCodex分は匿名詳細155項・検索489件を確認。Dotの9時台の語義公開46項は別集計。クラウドの3要求は起動時にエラーとなったため、原画像をローカルで照合した。 [出典・登録・検索の記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0918/evidence.json)

### 09:04 JST 言海の表記・読み訂正と語義の本登録

衣被の読みを「きぬかづき」、木凡殿の表示を原本どおり「木丸殿」に訂正し、元の公開IDに4語義を追加した。原資料の索引表記は出典に保存し、表示と検索に確定した表記を使用。語義付き36,947／39,409項。今回の大日本国語辞典62項と言海7項は、匿名詳細69項・検索216件を確認した。大日本国語辞典の次の原画像146候補を用意した。 [登録と検索の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0904/evidence.json)

### 09:00 JST 7辞書の公開件数

大日本国語辞典112,776、下學集2,905、類聚名義抄32,607、色葉字類抄3,052、節用集7,260、辞林37,906項。言海は語義付き36,932／39,409項。大日本国語辞典の未登録OCR候補9,044件、節用集の未解決268件、下學集の原画優先122箇所。

8時台の公開確認はCodexが大日本国語辞典452項、言海の語義15項、節用集3項。Dotが辞林53項、色葉字類抄112項、言海の語義16項。既存項目の辞林への語義追補は123項。ほかの既存項目の語義追補・訂正は104項。 [7辞書の9時集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261229-0900.md) [出典と集計の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-source-proof-20261229-0900.json)

### 08:57 JST 確定した見出し・語義の追加登録

大日本国語辞典は66候補をまとめて原画像で照合し、62項を本登録した。59語義を同時公開し、3候補は既存項目との出典競合で保留。1候補は前項の本文。未登録OCR候補9,044件。言海は氣違・草摺・鍬形・毛蟲・弘法麥の既存5項に7語義を追加し、原OCR引用21件と一致。今回のCodex分は匿名詳細67項・検索205件を確認した。 [公開・出典の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0857/evidence.json)

### 08:49 JST 原画像で確定した欄の追加登録

大日本国語辞典96項を新規公開し、うち手元の原画像から回収した35項に30語義を含めた。先行公開38項にも同じ公開IDで43語義を追補した。大日本国語辞典の未登録OCR候補9,104件。言海は吉上・狐薊・金魚・麒麟角・怪我の5項に6語義を追補し、語義付き36,911／39,409項。節用集は某・巓・透羅波羅草を原本から確定し、差分検証済みの版236として公開。公開7,260項、保留268件。

今回のCodex分は匿名詳細142項・検索345件を確認。Dotの辞林14項を別に検証し、9時の集計に追加した。 [原画像・本登録・検索の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0848/evidence.json)

### 08:31 JST 確定欄の登録と既存IDへの語義追補

大日本国語辞典125項の見出しと確定欄を追加し、先行公開42項の同じIDに語義を追補した。新規92項の登録処理は2.36秒。大日本国語辞典の未登録OCR候補は全五巻で9,200件。言海は既存索引5項へ語義を追加し、語義付き36,906／39,409項。下學集は朱点の見出し143箇所を既存項目に対応付け、原本表記24項を訂正した。今回のCodex分は匿名詳細196項と検索425件を確認。Dotは辞林39項、色葉字類抄112項を独立に確認し、7時台の後着86項は別に記録した。 [今回の公開と出典](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0831/evidence.json)

### 08:17 JST 確定欄の一括本登録

大日本国語辞典154項を本登録し、確定した原文語義35件と匿名検索320件を確認。うち115項は見出しを先行登録し、原画像で確定した読み101件と品詞85件も同時に公開した。115項の語義は原本での範囲確認待ち。既存出典の一部と重なっていた9項も、根拠を独立に確認できた欄を再検査して登録した。残る未確定欄は公開IDと出典を一覧化した。 [登録・検索の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/field-publication-0815/evidence.json) [保留欄の一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/field-publication-0815/pending.jsonl)

### 08:01 JST 大日本国語辞典の第四便

8時集計の後に研學・見學など15項を追加し、16語義を公開。クラウド照合248候補のうち、原画像から追認した96候補は85項公開、11件保留。今回の大日本国語辞典85項、言海11項、下學集の既存訂正18項を対象に、匿名詳細114項・検索342件を再検証した。大日本国語辞典の未登録OCR候補9,471件は、全五巻の位置索引を0.381秒で更新した。 [本登録記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0801/evidence.json) [公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0801/verified.json)

### 08:00 JST 7辞書の公開件数

大日本国語辞典112,324、下學集2,905、類聚名義抄32,607、色葉字類抄2,940、節用集7,257、辞林37,853項。言海は語義付き36,901／39,409項。大日本国語辞典の未登録OCR候補9,486件、節用集の未解決271件、下學集の原画優先122箇所。

今回の追加は大日本国語辞典70項、言海11項の語義、下學集18項の既存訂正。匿名詳細99項と検索296件を確認。色葉字類抄の受領記録のうち、公開出典と照合できなかった4件は当時間の合計から除外した。 [今回の本登録記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0758/evidence.json)

7時台の公開確認はCodex307項、Dot辞林8項、Dot色葉字類抄490項。既存項目の訂正は59項。 [7辞書の8時集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261229-0800.md) [出典と集計の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-source-proof-20261229-0800.json)

### 07:40 JST 原画照合と本番登録

大日本国語辞典は今回の原画像179候補から170項を本登録。8項は既存出典の競合を保留し、1件は本文中の文字列と確認した。別途、旧OCRの出典を分割して5項を追加し、麻衣・麻實・淺野扇・布袋・翠峰・溫習の既存IDを保持して訂正した。残る未登録OCR候補9,556件の位置照合は全五巻で0.369秒。

言海は閻浮提金・かきがね・風切に語義を付け、語義付き36,890／39,409項。下學集は96朱点のうち93箇所を公開出典に照合し、旧項目35項の原本表記・傍訓・小字注を更新した。Codex分は匿名詳細219項と検索627件、Dotの辞林は今回受領した8項を別に確認した。 [公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0737/verified.json) [本番件数](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0737/live-counts.csv) [179候補の登録と保留](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0737/dain-batch-179.json)

### 07:08 JST 大日本国語辞典127項の照合結果

7時2分の記録以降に26項を本登録した。この組の本登録は累計116項。11項の原画本文は確認済みで、既存項目の出典に重なるため出典の分割または訂正を保留した。未登録OCR候補は9,727件。全五巻の位置照合は0.420秒。今回の大日本国語辞典・言海・下學集の匿名詳細153項、公開検索454件を確認した。 [候補ごとの照合結果](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0707/dain-cohort-final.json) [公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0707/verified.json)

### 07:02 JST 原画照合と本番登録

大日本国語辞典90項を本登録し、言海11項に語義を追加した。大日本国語辞典22項は7時報告以降。全五巻の未登録OCR候補9,753件を0.412秒で位置照合した。下學集は朱点85箇所と公開出典の対応を確認し、既存26項の傍訓・小字注・原本表記を更新した。原画優先候補のうち5箇所を見出し外として確認した。3辞書127項の匿名詳細と検索381件を検証した。 [公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0701/verified.json) [下學集の全朱点集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-all-marks-0658/summary.json)

### 07:00 JST 7辞書の公開件数

大日本国語辞典112,031、下學集2,905、類聚名義抄32,607、色葉字類抄2,364、節用集7,257、辞林37,829項。言海は語義付き36,887／39,409項。大日本国語辞典の未登録OCR候補9,775件、節用集の未解決271件、下學集の原画優先127箇所。

6時台の公開確認はCodex239項、Dot辞林241項。既存項目の訂正は84項。 [7辞書の7時集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261229-0700.md) [出典と集計の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-source-proof-20261229-0700.json)

### 06:38 JST 4辞書の本番校訂と7時集計の準備

大日本国語辞典は137候補の原画像を確認し、133項・194語義を本登録。安達絹、徒烟、壇法は既存IDを維持して別項の出典を分離した。公開111,963項、未登録OCR候補9,842件。五巻の位置照合は0.392秒。團兵衞船・金口木舌の既存出典との衝突と、銭貨2項の不鮮明な字形は保留した。

言海は25項に36語義を追加し、語義付き36,876／39,409項。下學集は既存見出しと照合した朱点69箇所を確定し、55項の傍訓・原字・出典を更新した。原画優先127箇所、既存見出し近傍587箇所。節用集は緋權・氣條を本登録し、公開7,257項、版235の未解決271件。Codexの公開詳細218件と匿名検索725件が一致した。Dotの辞林0600〜0635の188項は別集計。 [本番一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0636/verified.json) [版235差分検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-holds-recheck-0610/verify.log)

### 06:00 JST 7辞書の公開件数

大日本国語辞典111,830、下學集2,905、類聚名義抄32,607、色葉字類抄2,364、節用集7,255、辞林37,579項。言海は語義付き36,851／39,409項。大日本国語辞典の未登録OCR候補9,975件、節用集の未解決273件、下學集の原画優先127箇所。

5時台はCodexの4辞書285項、Dotの辞林199項を本番で確認した。既存8項の出典または傍訓を訂正した。 [7辞書の6時集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261229-0600.md) [出典と集計の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-source-proof-20261229-0600.json)

### 05:48 JST 4辞書の本番129項と既存2項の訂正

大日本国語辞典の79候補のうち77見出し・122語義を本登録し、公開111,814項。大雨・吹棄噴棄は既存IDを保ち、大宇宙・吹送に本来の出典を付け直した。全巻の未登録OCR候補は9,975件で、五巻の既存索引を再利用した位置照合は0.407秒。金絲入の出典を巻き込んだ103コマの「えふ」は紙面上では金枝の定義末尾で、関連する独立見出しを調査中。

言海は15見出しに29語義を追加し、語義付き36,851／39,409項。下學集は35見出し・3語義を本登録して2,881項。全3,343朱点で原画確認の優先170箇所、公開見出し近傍656箇所。節用集は將軍・自賛を本登録して7,255項、版234の未解決273件。Codexの公開詳細131件と匿名検索432件が一致し、Dotの辞林0525〜0545の100項を別に確認した。 [本番一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0548/verified.json) [版234の差分検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-holds-recheck-0543/verify.log)

### 05:22 JST 4辞書の本番116項と出典訂正3項

大日本国語辞典59項・64語義を本登録し、公開111,737項。ぐり・卓衣・薯蕷粥は公開IDを維持して隣項の出典を分離した。全巻の未登録OCR候補10,052件の位置再照合は0.394秒。言海は14見出し・16語義を追加して語義付き36,836／39,409項。下學集は40見出し・6語義を追加し、公開2,846項。原画像確認の優先は206箇所。

節用集は明隙・捩・周迊を本登録して公開7,253項、版233の未解決275件。公開詳細119件と匿名検索329件が一致した。Dotの辞林0500〜0520の54項は別に確認した。 [本番一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0522/verified.json) [版233の差分検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-holds-recheck-0512/verify.log)

### 05:00 JST 7辞書の公開件数

大日本国語辞典111,678、下學集2,806、類聚名義抄32,607、色葉字類抄2,364、節用集7,250、辞林37,380項。言海は語義付き36,822／39,409項。大日本国語辞典の未登録OCR候補10,111件、節用集の未解決278件、下學集の原画優先246箇所。

4時台はCodexの4辞書261項、Dotの辞林172項を本番で確認した。既存3項の出典または傍訓を訂正した。 [7辞書の5時集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261229-0500.md) [出典と集計の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-source-proof-20261229-0500.json)

### 04:49 JST 4辞書の本番92項と既存出典1項の訂正

大日本国語辞典43項・51語義を本登録し、公開111,675項。187コマでは斗桶の出典を公開IDを維持して訂正し、土桶船を独立登録した。言海は14見出し・24語義を追加して語義付き36,811／39,409項。下學集は34見出し・3語義を追加し、公開2,762項。原画像確認の優先は290箇所。節用集は榁（ムロ）を本登録して7,250項、版232の未解決278件。

公開IDの詳細93件と匿名検索283件が一致した。Dotの辞林0425〜0445の61項は別に確認した。 [本番一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0449/verified.json) [版232の差分検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-muro-0441/verify.log)

### 04:29 JST 4辞書の本番111項と出典・傍訓の訂正

大日本国語辞典は46項・57語義を追加して公開111,632項。112コマの「いかいか」は副詞と感動詞の出典座標を別々に指定した。言海は33項・58語義を追加して語義付き36,797／39,409項。「黄疽」は原画像の「黃疸」に訂正して公開IDを維持した。下學集は31見出し・3語義を追加して公開2,728項。43コマの睨は注記の原画像範囲を詰め、矛を独立登録した。原画優先324箇所、既存見出し近傍655箇所。

節用集は礼を本登録し、既存の障碍に傍訓シヤウゲを追加して公開7,249項。77コマの字形未確定項は前版の詳細を保存して隔離版でも保留とした。v231の未解決279件。匿名詳細113項、検索373件が一致。Dotの辞林0400〜0420の87項は別計上。 [本番一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0429/verified.json) [節用集v231の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-registration-hold-markers-0416/verify.log)

### 04:00 JST 7辞書の公開件数

大日本国語辞典111,586、下學集2,697、類聚名義抄32,607、色葉字類抄2,364、節用集7,248、辞林37,208項。言海は語義付き36,764／39,409項、残り2,645項。3時台はCodexの4辞書277項と、Dotの辞林215項を本番で確認した。大日本国語辞典の既存7項を公開IDを保持して訂正した。 [7辞書の4時集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261229-0400.md) [出典と集計の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-source-proof-20261229-0400.json)

### 03:57 JST 4辞書の本番139項と既存訂正2項

大日本国語辞典は67項を登録。馬寮と轉官の公開IDを維持して出典を訂正し、馬蛭と展觀を独立登録した。色無草と蹄鐵工假免狀には、次コマの引用を本文と結び付けた。公開は111,586項。言海は34項に50語義を追加し、語義付き36,764／39,409項。下學集は31見出しを追加して公開2,697項、次の照合は原画優先355箇所。節用集は7見出しを追加して公開7,248項、v229の未解決280件。

匿名詳細141項と検索442件を確認。Dotの辞林0330〜0350の96項は別計上。 [本番一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0354/verified-final.json) [4辞書の公開件数](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0354/live-counts-final.csv) [節用集v229の差分検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-holds-dense-0344/verify-editorial.log)

### 03:28 JST 4辞書の本番138項と既存訂正5項

大日本国語辞典は39項・43語義を追加し、公開111,519項。既存の鉛錢・以呂波譬・反腦・上揃・上差箭を公開IDを保持して訂正した。未登録OCR候補10,269件。次の48候補は照合前に既存出典1,398範囲を0.90秒で検索し、キャッシュの別コマ2枚を含む補助画像25枚を揃えた。言海は28項に33語義を本登録し、語義付き36,730／39,409項、残り2,679項。 [大日本の出典照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-all-0319/source-owners.json) [言海625・629コマの登録確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-p625-p629-0317/verified.json)

下學集は61見出し・4語義を本登録し、公開2,666項。原画確認の優先387箇所、既存出典近傍654箇所。33コマの蟬（コウロキ）は同じコマにある既存の蟬と位置・傍訓を分けた。節用集は10見出しを本登録し、公開7,241項、v227の未解決287件。匿名詳細143項、検索376件が一致。Dotの辞林95項は別に確認した。 [版227の差分検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-holds-dense-0301/verify.log) [本番一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0328/verified.json)

### 03:00 JST 7辞書の公開件数

大日本国語辞典111,480、下學集2,605、類聚名義抄32,607、色葉字類抄2,364、節用集7,231、辞林36,993項。言海は語義付き36,702／39,409項、残り2,707項。2時台はCodexの4辞書307項と、Dotの辞林209項を本番で確認した。大日本国語辞典の既存2項を公開IDを保持して訂正した。 [7辞書の3時集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261229-0300.md) [出典と集計の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-source-proof-20261229-0300.json)

### 02:54 JST 4辞書の本番98項と既存訂正1項

大日本国語辞典は48項・50語義を本登録し、公開111,444項、未登録のOCR候補10,344件。「小父人」に誤結合した「をちの方。」を原画像で分離し、既存IDを維持して訂正した。独立登録した「彼方方」は48項に含む。言海は14項に22語義を追加し、語義付き36,702／39,409項、残り2,707項。572コマの保留5項は追加の文脈で解消し、「六指」は573コマの項末まで確認した。 [大日本の分離記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dain-wochitsukata-mixed-0244/published-527.json) [言海の改頁記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-p572-continues-0249/verified.json)

下學集は30見出し・5語義を本登録し、公開2,605項。原画像の確認優先448箇所、既存見出し近傍654箇所。節用集は6見出しを本登録し、公開7,231項、v226の未解決297件。匿名詳細99項・検索288件が一致。Dotの辞林90項は別に照合した。 [版226の差分検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-holds-dense-0235/verify.log) [本番一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0248/verified.json)

### 02:30 JST 4辞書89項を本番で確認

大日本国語辞典37項・39語義を本登録。補助画像で「薄墨」の三義と「敎員檢定委員」の段送りを確認した。第二巻68コマの「享保一分判金」は別段の本文と出典まで確認し、保留を解消した。公開111,396項、未登録OCR候補10,392件。言海14項に21語義を追加し、語義付き36,688／39,409項。残り2,721項。「生憎」は隣項の参照と原文見出しを照合し、同じ公開IDで「あやにくは」に訂正した。 [改段の出典](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dain-kyoho-0229/final/published-direct.json) [読み訂正の確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-ayanikuha-0227/verified.json)

下學集は原画照合から33見出し・3語義を本登録し、公開2,575項。朱点の原画優先478箇所、既存見出し近くの要確認654箇所。「瓶子」「頓首」など既登録の注や見出しを含む5箇所は矩形を原寸で分けた。節用集は5見出しを本登録し、公開7,225項、版225の未解決303件。旧式朱点を本番の候補抽出から原画照合まで1コマンドで処理し、過去2便の証明と一致した。匿名詳細89項・検索244件が一致。Dotの辞林44項は別に検証した。 [版225の差分検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-holds-dense-0218/verify.log) [本番一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0230/verified.json)

### 02:13 JST 4辞書84項を本登録、既存1項を訂正

大日本国語辞典は36項・39語義を新規登録し、公開111,359項、五巻の未登録OCR候補10,429件。175コマでは「邪蒿」に混入していた「言樣」を独立項として登録し、「邪蒿」の公開IDを維持した。「敎育召集令狀」「敎育學」「地廻船」「水月」は同じ原画の別段に続く本文まで確認した。補助画像の自動切り出しで、主画像に無かった35引用を6枚に0.36秒でまとめた。 [混入の訂正](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dain-ifuyau-mixed-0208/published-175.json) [改段先の原画像照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-all-0200/extra-windows-final/continuations.json)

言海は75・77コマの13項に20語義を登録し、語義付き36,674／39,409項。残り2,735項。「葦鹿」は改段を結合できたが、体色記述の1字を保留。下學集は32見出しを本登録し、公開2,542項。既存の注記や見出しと接する「糒」「酤」「餞別」は原寸で範囲を分けた。原画優先511箇所、既存に近い要確認654箇所。節用集は3見出しを本登録し、4箇所の細字注を対象外とした。公開7,220項、版224の未解決308件。今回の匿名詳細85項と検索229件が一致。Dotの辞林63項は別に検証した。 [言海の出典検査](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-p75-p77-0200/verified.json) [下學集の隣接3項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-separate-marks-0212/final/published-direct.json) [版224の差分検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-holds-dense-0201/verify.log) [本番一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0213/verified.json)

### 02:00 JST 7辞書の公開件数

大日本国語辞典111,323、下學集2,510、類聚名義抄32,607、色葉字類抄2,364、節用集7,217、辞林36,784項。言海は語義付き36,661／39,409項、残り2,748項。1時台はCodexの4辞書221項、Dotの辞林293項を本番で確認し、公開IDを一度ずつ集計した。 [7辞書の2時集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261229-0200.md) [出典と集計の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-source-proof-20261229-0200.json)

### 01:58 JST 4辞書77項を本番で確認

大日本国語辞典は37項・38語義を本登録。68コマの「競買申込人」「競賣申立人」は隣の欄にある末字まで出典を確認した。「あーむすとろんぐはう」は公開IDを維持して仮名見出しに訂正した。公開111,323項、五巻の未登録OCR候補10,465件。言海は606・616コマの6項に8語義を登録。「よよ」の副詞は既存の名詞「夜夜」と別の原文位置・公開IDで確認した。語義付き36,661／39,409項、残り2,748項。 [大日本の改欄](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-join-0156/final/published-direct.json) [言海の同音別項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-yoyo-0151/verified.json)

下學集は36箇所の原画照合から33見出し・5語義を本登録し、公開2,510項。全巻3,343朱点から原画優先544箇所、既存見出し近くで要確認653箇所。下學集33項の匿名詳細・検索64件は、全件一致したまま中央値7.44秒から0.40秒へ短縮した。節用集は56コマの「監器」を本登録し、公開7,217項。91コマの細字注1箇所を除外し、版223の未解決は315件。今回の匿名詳細77項、検索198件が一致。 [検索計測](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0152/public-search-plan-comparison.json) [版223の差分検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-holds-dense-0146/verify.log) [本番の一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0158/verified.json)

### 01:41 JST 4辞書60項を本番反映

言海557・573コマの14項に19語義を追加。557コマの「賓客（まらうど）」は索引表示の「賓」を同じ公開IDで訂正した。言海は語義付き36,655／39,409項、残2,754項。大日本国語辞典は21項・25語義を本登録し、公開111,286項。「清算一覽帳」「製產原地證明書」は版面・段をまたぐ語義を原画像で結合した。 [賓客の出典](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-maraudo-0138/verified.json) [大日本の登録記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-all-0122/final/published-direct.json)

大日本国語辞典の未登録10,523候補で、同じOCRと引用範囲に対する座標の再利用は3回中央値で8.09秒から0.39秒。出力は完全一致。引用を変更した検証では該当巻だけを読み直し、不一致候補を保留した。本番登録後は0.41秒で再集計し、完了21項だけが外れて残り10,502候補。 [実測と引用変更の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dain-anchor-reuse-0124/comparison.json) [登録後の残件](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0134/dain-anchors/summary.json)

下學集の21見出し・3語義を本登録し、公開2,477項。原画優先578箇所、既存に近く要照合652箇所。節用集は4見出しを本登録し、公開7,216項。既登録「讓」「厭」は朱点原簿と保存原画で位置を確認し、新規候補の重複検査に反映した。版222の未解決317件、今回の小字注1箇所を対象外とした。今回の匿名詳細60項、検索176件が一致。Dotの1時台の辞林187項は別集計。 [版222の差分検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-holds-dense-0122/verify.log) [本番一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0139/verified.json)

### 01:20 JST 4辞書84項を本番反映

言海86・98コマの14項に20語義を追加。語義付き36,641／39,409項、残り2,768項。「石灰」は下段の続き、第二義、別表記まで確認した。大日本国語辞典は全巻座標から選んだ38候補の全項を登録し、42語義を追加。次段を確認した「敎授」の三義と「四鬼」の用例を含む。公開111,265項。 [言海の出典](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-p86-p98-0103/verified.json) [大日本の段境界](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-tail-0117/final/published-direct.json)

下學集は24見出し・4語義を本登録し、公開2,456項。原画優先599箇所、既存に近く要照合652箇所。機械抽出の再集計で戻った既照合38箇所はコマ・画像ハッシュ・座標で除き、次の24箇所をすべて初回照合にした。従来の上位24箇所は既照合19、初回5。 [重複比較](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-all-marks-0108/dedupe-comparison.json) [全巻朱点](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-all-marks-0104/summary.json)

節用集は92・94・95・13コマの8項を本登録。既登録の「障碍」「靴」の朱点を原本と登録詳細で照合し、同じコマの新規候補と別位置であることを確認した。公開7,212項、版221の未解決322件。同字注1箇所を対象外にした。今回の匿名詳細84項・検索253件が一致。Dotの1時台の辞林110項は別集計。 [版221の差分確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-holds-dense-0103/verify.log) [本番一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0118/verified.json)

### 01:00 JST 7辞書の公開件数

大日本国語辞典111,227、下學集2,432、類聚名義抄32,607、色葉字類抄2,364、節用集7,204、辞林36,491項。言海は語義付き36,627／39,409項で、残り2,782項。0時台の確認はCodexの4辞書174項とDotの辞林331項。公開IDが重複しないことを確認した。 [7辞書の1時集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261229-0100.md) [出典と集計の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-source-proof-20261229-0100.json)

### 00:42 JST 4辞書43項を本登録

言海92・608コマの11項に17語義を追加。語義付き36,626／39,409項で残り2,783項。下學集は19見出し、傍訓として確定した14項、原文語義2項を追加し、公開2,422項。下學集の朱点3,343箇所を再照合し、原画優先634箇所。 [言海の原文出典](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-p92-p608-0029/verified.json) [下學集の全巻照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-all-marks-0030/summary.json)

大日本国語辞典は155字までだった候補抽出を420字まで広げ、11項・15語義を本登録。うち8項は従来の文字数上限を超える候補。公開111,190項。さらに全巻の未登録候補10,598項の位置を原OCRと8.59秒で全数照合し、旧台帳の1,639項も一致した。これらの座標は追加の原画像校訂に使う。 [長い語義の登録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-after-0029/final/published-direct.json) [位置の全数照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dain-all-live-anchors-0039/summary.json)

節用集58・63コマの君澤・臣事言を傍訓付きで本登録。公開7,200項、検証版219の未解決338件。今回の匿名詳細43項、検索136件が一致。Dotの0時台の辞林220項は別集計。 [版219の差分確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-holds-dense-0030/verify.log) [本番一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0038/verified.json)

### 00:26 JST 節用集4見出しを本登録

節用集34・35・41・47コマの20候補から、鰄・梗槩・鐁・絾を本登録。3項に傍訓、16候補は字形や小字の所属を保留。公開7,198項、検証版218の未解決340件。 [版218の差分確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-holds-dense-0021/verify.log)

今回の言海・下學集・大日本国語辞典・節用集79項で、匿名詳細と検索295件が一致。Dotの0時台の辞林134項は別集計。 [本番一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0025/verified.json)

### 00:22 JST 言海36項・下學集21項・大日本18項を本登録

言海の36項に原文語義を追加。索引に本文が混じった「まんろく」は同音の「漫錄」と切り分け、既存IDを維持。「忠實」は556から557コマに続く三義を登録。「赤目」の第二義は99コマと字体を照合して「いせごひ」と確定し、伊勢鯉・伊勢蝦も別項で登録。語義付き36,615／39,409項、残り2,794項。 [改頁の出典](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-mame-0004/verified.json) [魚名の出典](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-akame-ise-0016/verified.json)

公開語義数は登録差分で更新する。16項・28語義の比較で132.55ミリ秒から1.34ミリ秒へ、98.8倍。72・584コマの17項・34語義で適用し、別接続の全件再計数と一致した。 [件数計測](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/release-count-probe-0008/bench.json) [本登録後の件数](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-p72-p584-0009/global-after.jsonl)

下學集は21見出し、うち傍訓19項、原文語義3項を追加。公開2,403項。「募」「奇麗」の隣の項に2〜4ピクセル掛かった切り出しの余白を原画で訂正。全3,343朱点を本番出典と照合して原画優先653箇所、他に今回の字体保留3箇所。 [全巻出典照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-all-marks-0010/summary.json)

大日本国語辞典は18項・19語義。OCRが落とした「あかくり」末尾の「じ。」と「急急」の「至急。」を原画座標で補った。公開111,179項。 [大日本の登録検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-after-0015/final/published-direct.json)

三辞書75項の匿名詳細と検索288件が一致。Dotの0時台の辞林112項は別集計。 [本番一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0020/verified.json)

### 00:00 JST 7辞書の公開件数

大日本国語辞典111,161、下學集2,382、類聚名義抄32,607、色葉字類抄2,364、節用集7,194、辞林36,160項。言海は語義付き36,579／39,409項で、残り2,830項。辞林の全頁照合分は8,080〜8,209／31,934候補で、原画像から個別に本登録した分は別記録。 [7辞書の0時集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261229-0000.md) [集計の出典と検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-source-proof-20261229-0000.json)

23時台の最終便で言海617コマの3項を本登録し、原文出典6箇所と匿名検索12件を確認した。今回の4辞書を合わせて新規59項・既存訂正2項、現行版の匿名検索197件が一致。 [本番一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-2358/verified.json)

### 23:56 JST 節用集5項を本登録、舋を既存IDで訂正

節用集12・14・21・23コマの20候補から、四病・峰・瘖・毳・怳を本登録。瘖と毳に傍訓。23コマの同じ朱点に「豐」で登録されていた項目は、原画から「舋（チヌル）」に訂正し、公開IDと初回登録の記録を保持。新規5項は公開7,194項に反映。版217の未解決344件、今回の同字注1箇所を対象外とした。 [版217の差分確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-holds-dense-2347/verify.log) [舋の訂正証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-shin-2352/published.json)

今回の言海・大日本・下學集・節用集を合わせ、新規56項と既存訂正2項の匿名詳細58項・検索185件が一致。Dotの23時台の辞林381項は別集計。 [本番一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-2354/verified.json)

### 23:51 JST 言海20項・下學集17項・大日本14項を本登録

言海585・599コマで20項の語義を既存IDへ反映。物忌の3義と物差の段またぎを原画で確認。語義付き36,576／39,409項、残り2,833項。20項150矩形の原画画素は段分割の前後で一致し、確認用JPEGは4.50 MBから3.48 MB。 [出典・匿名検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-p585-p599-2335/verified.json) [画像と所要時間の比較](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-p585-p599-2335/segment-sheet-benchmark.json)

下學集は新規17見出しのうち12項に傍訓。「倭國」に「指日本國」の語義、「稽首」に「稽ハ至也」の小字注を原画から追補。判読保留7箇所。公開2,382項。全3,343朱点を公開出典と再照合し、原画優先674箇所。 [原文追補の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-dense-notes-2344/published.json) [全巻照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-all-marks-2341/summary.json)

大日本国語辞典は新規14項で公開111,161項。「循環順序」の続きが「準禁治產者」の引用に混入していたため分離。後者の公開IDと語義IDを保持し、原文と読み「じゅんきんちさんしゃ」を確定。 [同時訂正の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dain-junkan-2344/published-149.json)

今回の本登録51項と既存訂正1項で匿名詳細52項・検索176件を確認。Dotの23時台の辞林359項は別計上。 [本番一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-2341/verified.json) [本番集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-2341/live-counts.csv)

### 23:34 JST 言海23項・大日本17項・節用集5項を本登録

言海570・594コマで原画を照合した対象23項を既存IDへ反映。索引の「藪瞰」を「藪睨」に訂正し、「やぶる」は規則一と規則二の本文を別の見出しとして照合した。語義付き36,556／39,409項、残り2,853項。21項201断片の出典照合は同じ結果で2.659ミリ秒から0.519ミリ秒、5.12倍。 [出典照合の実測](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-p570-p594-2319/position-benchmark.json)

大日本国語辞典は五巻17項。前に扱ったコマから候補ID単位で回収した11項を含む。「教規」は239コマの下段に続く「範。」と引用を照合。同じ頁内の語義本文のみの「こと」1候補を独立見出しから除外判定。公開111,147項。 [教規の段またぎ原画](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-after-2315/kyo-next-band.jpg)

節用集は4コマ23候補を照合し、見出し5項を本登録。うち2項に傍訓を付け、同字などの注記3箇所を除外、15候補を保留。公開7,189項、検証版216の未解決351件。 [登録後確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-holds-dense-2325/verify.log)

三辞書45項の匿名詳細と検索178件が一致。Dotの23時台の辞林278項は別集計し、匿名詳細と検索を確認した。 [本番一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-2331/verified.json) [本番集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-2331/live-counts.csv)

### 23:17 JST 言海20項・下學集21項を本登録

言海627・628コマの17項を本登録し、同じ18範囲の切り出しは原画像の展開を18回から2回に削減。画素のSHA-256が一致し、所要時間の中央値は0.403秒から0.054秒。「をことてん」は628コマの訓点図全体の座標と原画像に由来する切り出しのSHA-256を公開出典に保持。原画141・509コマで「隱」「晴」の誤りを「穩」「睛」に訂正し、既存公開IDで語義を追加。言海は語義付き36,533／39,409項、残り2,876項。 [切り出しの実測](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-p627-p628-2302/decode-benchmark.json) [訓点図の原画像](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-wokototen-2310/wokototen-diagram.png) [見出し訂正の検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-title-p141-p509-2312/verified.json)

下學集は21見出しを本登録。うち11項に傍訓、「夙習」に原文語義「前生ノ習也」。蛤の傍訓は既存「蚌」の大字と原寸で切り分けた。公開2,365項。全巻3,343朱点を再照合し、原画優先691箇所。 [下學集の登録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-all-marks-2302/published/published-direct.json) [全巻の出典照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-all-marks-2309/summary.json)

本番41項の詳細と匿名検索129件を検証した。Dotの23時台の辞林115項は別に匿名詳細を確認。 [本番の一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-2315/verified.json)

### 23:00 JST 7辞書の公開件数

大日本国語辞典111,130、下學集2,344、類聚名義抄32,607、色葉字類抄2,364、節用集7,184、辞林35,750項。言海は語義付き36,512／39,409項で、残り2,897項。辞林の全頁照合分は8,080〜8,209／31,934候補で、原画像から個別に本登録した分は別記録。 [7辞書の23時集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261228-2300.md) [集計の出典と検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-source-proof-20261228-2300.json)

辞林は23時の公開数35,750項に含まれる直前の本登録34項も、集計後に候補IDと匿名検索102件を照合した。22時台のDotによる新規登録は計570項。 [辞林34項の追確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dot-public-closure-2259/verified.json)

23時台に言海314コマの「しめじめと」を本登録。原画と既存の独立照合記録を付き合わせ、匿名検索3件を確認した。語義付き36,513／39,409項、残り2,896項。 [言海314コマの照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-refined-receipts-2258/verified.json)

### 22:57 JST 言海18項・節用集4項・大日本国語辞典24項を本登録

言海は18項に19語義を追加し、語義付き36,512／39,409項、残り2,897項。残りには未校訂の本文候補または参照記録がある。節用集は「高然暉」「夏珪」「求」「痔」を本登録して公開7,184項。前後の小字注に含まれる朱点3箇所を対象外とし、隔離版215の未解決は359件。 [言海の出典と検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-exact-2239/verified.json) [節用集の版215](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-holds-dense-2242/verify.log)

大日本国語辞典は五巻16項、段またぎで確認した「海上」、再選定の7項を本登録して公開111,130項。「海上」に属する語義と竹取の用例を既存「右馬寮」から分離し、旧IDを維持した。コマ単位除外を候補ID単位に改め、同じ本番スナップショットで既照合コマに残る38候補を復元した。次の19候補に復元分17項が入り、「篠葉分」「近戰」など7項を原画照合して本登録した。 [候補範囲の比較](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dain-candidate-coverage-2250/selection-summary.json) [右馬寮と海上の出典訂正](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dain-kaijo-2249/published-240.json)

今回の新規46項・既存訂正1項は匿名検索153件で確認。Dotの辞林は前報後130項を別照合し、この時点の22時台で503項。 [本番の一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-2254/verified.json)

### 22:40 JST 大日本国語辞典22項・下學集18項を本登録

大日本国語辞典は五巻の20項に加え、「うねる」と「出上手」を本登録し、公開111,106項。旧「うねり」に混じった自動四の出典を「うねる」に分け、既存IDと最初の語義IDを維持した。「出上手」は232コマ末「識見・力量、相」と233コマ冒頭「手よりまさる。」を連結。 [うねりとうねるの登録証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dain-uneri-2234/published-230.json) [出上手の233コマ原画](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dain-dejo-2235/continuation-233.png)

下學集は新規18見出しを本登録し、うち15項に傍訓を記録。公開2,344項。48コマ「鈍色」はドンシキ、68コマの既存項目はニブイロと原画から確認し、既存IDを保って傍訓を追補した。全3,343朱点の再照合で原画優先712箇所、既存見出しの近くで要確認651箇所。 [傍訓の追補](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-donshiki-reading-2237/published.json) [朱点の再照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-all-marks-2238/summary.json)

新規40項と既存の訂正・追補2項で匿名検索104件を確認。Dotの辞林127項を追加照合し、この時点の22時台は373項を別計上。 [公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-2238/verified.json) [辞林の追加照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dot-public-closure-2238/verified.json)

### 22:28 JST 言海23項・節用集6項・大日本国語辞典1項を本登録

言海550〜627コマの23項に24語義を追加。587コマの「股立」は段をまたぐ記述まで原画で照合。索引39,409項のうち語義付き36,494項、残り2,915項は未校訂の参照または本文候補を公開済み。 [言海の出典32件と匿名検索96件](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-dense-2220/verified.json)

節用集は4コマ27候補から「富」「御多羅枝」「夢」「拾」「客櫓」「棟丸」を本登録。独立見出しに対応しない朱線1箇所を対象外とし、20箇所は保留。全公開7,180項。隔離版214の未解決は366件。 [本番登録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-holds-dense-2220/published.json) [版214の差分確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-holds-dense-2220/verify.log)

大日本国語辞典「運年」は151コマの段末「海士の」から次段「釣船年を運びて」までをつなぎ、後続の見出しとの境界を確認。全五巻の公開111,084項。今回の30項は匿名検索106件を通し確認した。Dotの辞林は追加117項を別照合し、22時台はこの時点で246項を別計上。 [三辞書の検索結果](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-2227/verified.json) [Dotの辞林117項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dot-public-closure-2226/verified.json)

### 22:18 JST 言海14項・大日本国語辞典20項・下學集17項を本登録

言海は14項に原文語義を追加し、語義付き36,471／39,409項、残り2,938項。原OCRが完全一致した語義候補16項を原画で照合し、12項で語源注・別名・用例を別途記録。青斑猫の語義末尾「マダラムシ。」も補った。境界と字形が未確定の2項は保留。 [言海の出典と検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-direct-2207/verified.json)

大日本国語辞典は五巻20項・22語義を本登録し、公開111,083項。初回の切り出しで次の列が画面外だった箇所は、範囲を広げて原画像を再確認。牛小角の引用と運年の段末用例は保留。下學集は新規17見出しのうち11項に傍訓、2項に語義を登録し、公開2,326項。全3,343朱点の再照合で原画優先731、既存見出しの近傍で要確認650箇所。 [51項の匿名検索149件](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-2217/verified.json) [下學集の朱点照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-all-marks-2217/summary.json)

辞林の同時間帯はDotが本登録した129項の匿名詳細を別計上。 [辞林の照合記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dot-public-closure-2213/verified.json) [辞林の追加照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dot-public-closure-2216/verified.json)

### 22:03 JST 校訂資料の10回比較と新方式の本登録

言海781候補の校訂資料準備は0.351秒から0.091秒。候補ごとの本番索引取得は0.344秒から0.044秒。同じ候補・出典で文字範囲、公開詳細、索引情報が一致した。781候補中、語義単位で原OCRに一意の範囲を示せたのは80件、近似位置の提示は854件。判読の確定は原画像で行う。 [10回比較](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/zero-base-2154/report.md)

資料を使って言海537・610コマの「捧物」「離緣狀」を本登録し、匿名検索10件を確認した。言海は語義付き36,457／39,409項、残り2,952項。22時の集計はこれら2項の本番反映前。 [公開出典と検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-hints-pilot-2201/verified.json) [22時の7辞書集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261228-2200.md)

### 22:00 JST 7辞書の公開件数

大日本国語辞典111,063、下學集2,309、類聚名義抄32,607、色葉字類抄2,364、節用集7,174、辞林35,180項。言海は語義付き36,455／39,409項で、残り2,954項。辞林の全頁照合分は8,080〜8,209／31,934候補で、原画像から個別に本登録した分は別記録。 [7辞書の22時集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261228-2200.md) [集計の出典と検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-source-proof-20261228-2200.json)

### 21:49 JST 言海24項・下學集21項・節用集5項を本番反映

言海558・576・589コマの24項に37語義を追加し、語義付き36,439／39,409項、残り2,970項。「まろむし」の語義は210コマ、「榲桲」の「榠樝」は88コマの同じ活字と照合した。 [言海24項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-p558-576-589-2131/verified.json) [同じ版の字形を再照合した2項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-558-held-2139/verified.json)

下學集の21見出しと「楊弓」の語義「小弓也」を追加。公開2,309項、朱点の原画優先749箇所。節用集は「茂加籬」「揉」「空乾」「姿」「水纖」を本登録し、公開7,174項。小字注1件を除外し、隔離版213の保留は373件。指定コマンドで公開前に詳細11,687行と差分検索9件を確認した。 [下學集の出典](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-all-marks-2138/summary.json) [節用集の本番証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-holds-wide-2142/published.json) [隔離版213](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-holds-wide-2142/verify.log)

21時台は公開詳細126項・匿名検索453件を通し確認した。Dotの色葉字類抄は別計上し、確認済み623見出し。 [本番の通し検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-2149/final-audit.json)

### 21:30 JST 言海100・571・621コマの23項に語義を追加

原画像で確認した23項・36語義を本登録し、言海は語義付き36,415／39,409項、残り2,994項。621コマ「わたたび」は機械転記が「世間ノ古名」になっていた箇所を原画像と枠位置で確認し、「蒟醤ノ古名。」「木天蓼ノ古名。」の二義を登録した。今日21時台の公開詳細76項・匿名検索286件を確認済み。 [通し検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-2129/final-audit.json) [わたたびの公開出典](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-watatabi-621-2129/public-input.json)

Dotの色葉字類抄の新規見出し84項と既存4項への傍訓追補を別々に確認した。21時台に独立確認したDotの色葉新規見出しは計379項。 [Dotの本番検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dot-public-closure-2129/verified.json)

### 21:24 JST 言海・下學集・大日本国語辞典の本番反映

言海82・611コマの15索引に語義を追加。語義付き36,392／39,409項、残り3,017項。「臨時祭」は611コマ末の「六月十五」から612コマ冒頭の「日。」まで両コマを引用した。次の照合票は100・571・621コマの23項。 [言海の改ページ出典](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-p611-crosspage-2111/public-input.json) [照合票](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-p571-621-100-2124/packets.json)

下學集は77コマの朱点3,343箇所と本番の出典を一括照合し、「椅子」「拔群」「綸言如汗」など15見出しを追加した。12項は傍訓も確認し、小字注は保留。公開2,288項。原画優先の朱点は785から770箇所、既存見出しの近くにある649箇所は個別の出典確認対象。 [全朱点の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-all-marks-2115/summary.json)

大日本国語辞典は五巻22項・27語義を追加し、公開111,063項。「僞」の自動詞項は旧引用の混入を除き、公開IDと語義IDを保持。原画の別位置にある他動詞項を追加した。69コマの「兆」は名詞と数詞をそれぞれの位置で登録。見出し候補の原OCRと矩形を登録前に照合する検査は、過去の24項で既知の誤った欄への割り当て1件を検出した。 [位置検査](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-2122/dain-anchor-regression.json)

公開詳細53項と匿名検索169件を確認し、節用集を含む隔離版は指定コマンドで詳細11,682項・差分検索4件を再検証。Dotの色葉字類抄295項は別計上し、うち24項は傍訓あり、271項は見出しのみ。 [本番の通し検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-2122/final-audit.json) [隔離版の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-2122/verify-editorial-212.log)

### 21:00 JST 7辞書の公開件数

大日本国語辞典111,041、下學集2,273、類聚名義抄32,607、色葉字類抄1,685、節用集7,169、辞林35,118項。言海は語義付き36,377／39,409項で、残り3,032項。辞林の全頁照合分は8,080〜8,209／31,934候補で、原画像から個別に本登録した分は別記録。 [7辞書の21時集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261228-2100.md) [集計の出典と検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-source-proof-20261228-2100.json)

### 20:58 JST 言海・下學集82項を本登録

言海566・620・631コマの28索引に原文語義38件を追加し、原OCR引用72箇所と公開IDを照合した。語義付き36,377／39,409項、残り3,032項。631コマの「隱座」は原本「穩座」と索引の字形が異なるため保留。 [言海566・620・631コマ](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-p566-620-631-2043/verified.json) [言海の保留](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-p566-620-631-2043/holds.json) [次の言海候補](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-2057/genkai-cloud-next-pages.jsonl)

下學集は54見出し・3語義を追加し、公開2,273項。「生蘇味」と「人間萬事塞翁馬」は段をまたぐ両位置を引用した。OCR枠に対応する466朱点は公開出典460箇所、残り6箇所。出典が一致した項のうち傍訓保留は169箇所。公開詳細82項と匿名検索242件を確認した。 [朱点の公開出典](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-live-heading-audit-2057/v41/summary.json) [下學集の残る6箇所](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-2057/kagaku-pending-6.json) [公開詳細と匿名検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-2057/final-audit.json)

Dotの色葉字類抄107項、辞林39項は別計上し、今回のCodex作業と公開IDが重ならないことを確認した。 [Dot色葉107項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dot-public-closure-2051/verified.json) [Dot辞林13項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dot-public-closure-2055/verified.json) [Dot辞林26項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dot-public-closure-2057/verified.json) [公開件数](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-2057/current-counts.csv)

### 20:40 JST 言海・下學集・大日本国語辞典72項を本登録

言海604・624コマの22索引に原文語義26件を追加し、語義付き36,349／39,409項、残り3,060項。下學集は33〜47コマから25見出し・5語義を追加し、公開2,219項。OCR枠に対応する466朱点のうち、公開出典406箇所、残り60箇所。「說草」を後続の「祭文」から切り分けた引用も朱点の公開集計で検出できるようにした。 [言海604・624コマ](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-p604-624-2020/verified.json) [下學集25項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-red-61-88-2020/published/published-direct.json) [下學集朱点](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-live-heading-audit-2028/v41-clipped/summary.json)

大日本国語辞典は五巻の25項・26語義を追加し、公開111,041項。349コマ「背戾」は公開IDと語義・出典を保持したまま候補位置を直し、旧候補の座標が指していた語義の見出し「悖禮」を独立項として公開した。3辞書合計72項と匿名検索237件を再検証した。 [大日本国語辞典五巻](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-geometry-2027/published-direct.json) [大日本国語辞典349コマ](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dain-p349-anchor-2037/applied.json) [本番詳細と匿名検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-2033/final-audit-2040.json)

節用集は保留中に公開済みの9件を同一IDで確認し、「傍余」「厭」「樣」「久闊」を原画像で再確認した。隔離v212の保留は379件。公開4項の検索を確認し、公開件数は7,169項。Dotの色葉字類抄280項は別集計。 [節用集公開4項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-hold-live-reconcile-2032/public-verified.json) [節用集v212検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-hold-live-reconcile-2032/verify.log) [節用集残りの照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-hold-live-reconcile-2032/held-after-image.json) [Dot色葉168項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dot-public-closure-2031/verified.json) [Dot色葉40項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dot-public-closure-2033/verified.json) [Dot色葉34項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dot-public-closure-2036/verified.json) [Dot色葉38項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dot-public-closure-2039/verified.json) [辞書別の公開件数](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-2033/current-counts-2040.csv)

### 20:18 JST 言海・下學集40項を本登録

言海71コマの対象12項と310〜324コマの5項に原文語義を追加した。原OCRの引用80箇所が一致し、旧IDを維持。314コマ「しめじめと」の語義先頭1字は原画再確認に回した。語義付き36,327／39,409項で、残り3,082項。 [言海71コマ](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-p71-independent-2004/verified.json) [言海310〜324コマ](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-cloud-p310-324-2011/verified.json) [言海しめじめとの保留](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-cloud-p310-324-2011/holds.json)

下學集は23見出しを本登録し、「蒲盧」に原文語義を付けた。「柳營」は18・19コマ両方、「大舍人」は21コマの二欄を引用した。「啄木」は既存55コマとは別の30コマの見出し。公開は2,194項。OCR枠と対応する466朱点のうち、公開出典381箇所、残り85箇所。今回のCodex作業は公開詳細40項、匿名検索129件を確認した。 [下學集の本番登録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-p18-21-context-2004/published/published-direct.json) [下學集の朱点再照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-live-heading-audit-2012/v41/summary.json) [本番詳細と匿名検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-2012/final-audit.json)

Cloudで言海961候補すべての一次判定を取得した。旧失敗・照合不一致86件は再実行で解消。そのうち本番で語義がまだ付いていない909候補は295コマに分けて原画像照合を進める。Dotが別に追加した色葉字類抄94項はCodexの40項と公開IDが重ならないことを確認した。 [言海Cloud961候補](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-2012/genkai-cloud-reconciled.json) [Dot色葉24項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dot-public-closure-2010/verified.json) [Dot色葉34項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dot-public-closure-2013/verified.json) [Dot色葉36項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dot-public-closure-2014/verified.json) [公開件数](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-2012/current-counts.csv)

### 20:00 JST 7辞書の公開件数

大日本国語辞典111,016、下學集2,171、類聚名義抄32,607、色葉字類抄1,178、節用集7,169、辞林35,079項。言海は語義付き36,310／39,409項で、残り3,099項。辞林の全頁照合分は8,080〜8,209／31,934候補で、原画像から個別に本登録した分は別記録。 [7辞書の20時集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261228-2000.md) [集計の出典と検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-source-proof-20261228-2000.json)

### 19:57 JST 校訂処理を10回比較し、81項を本登録

候補表と原OCRの一括読込、原画像の範囲検索、旧引用の結合、匿名検索の初回結果の共有など10回の比較を行い、改善した8件を反映した。961候補の画像399枚と出典301件をバイト単位で維持し、資料生成を10.91秒から4.15秒に短縮。全巻の旧引用照合は12,046件の同一判定を保ち6.04秒から2.61秒になった。 [10回の比較](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/ten-bottlenecks-1949/report.md)

この回は言海21項、下學集29項、色葉字類抄11項、大日本国語辞典19項、節用集1項を本登録した。下學集の既存「聟」を段の続きから「祖父」に訂正し、別位置の「婿」は独立項として追加した。色葉字類抄は分類標8件も確認した。節用集は「佗事」を公開し、既存「讓」と隔離版の字形が食い違った1項をv211で保留に戻して履歴を保存した。公開詳細82項と匿名検索223件を確認済み。 [通し検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1957/final-audit.json) [祖父・婿](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-sofu-muko-1944/published-correction.json) [節用集の隔離差分](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-review-hold-v211-1944/applied.json)

言海は語義付き36,310／39,409項、残り3,099項。一括Cloud照合の961候補のうち875件で有効な判定を受け取り、84件はCloudの開始エラー、2件は応答の範囲不一致を保留した。下學集は公開2,171項。OCR枠と対応する466朱点の出典確認は358箇所、残り108箇所。Dotの別作業は辞林24項、色葉字類抄36項。 [最新件数](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1957/current-counts.csv) [Cloud一次判読](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/whole-genkai-batches-1907/independent-phase/cloud-progress.json) [下學の朱点](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-live-heading-audit-1946/v41/summary.json) [Dotの別作業](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dot-public-closure-1957/verified.json)

### 19:20 JST 言海630コマ14項と下學集12項を本登録

言海の旧引用に競合しない範囲から630コマを先行し、原画像で確定した14項を本登録した。同音候補と字形で2項を保留。語義付き36,289／39,409項、残り3,120項。下學集の149朱点はCloudで判読済み。OCRと一致した15箇所を原画でも確認し、範囲が確定した12見出しを追加した。「左大」「春宮大」「八大龍」は段末で途切れるため続きの確認に回した。下學集は公開2,142項。OCR枠付き朱点466箇所のうち、公開出典329箇所、残り137箇所。 [言海630コマの本登録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-p630-independent-1914/verified.json) [下學12見出し](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-remaining-1911/fast-public/published-direct.json) [朱点照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-live-heading-audit-1920/v41/summary.json)

この工程に切り替えた後の本登録は言海20項、下學集37項。公開詳細57項と匿名検索154件を本番で通し確認した。言海の原画一次照合961候補は並行処理中。 [匿名検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1920/final-audit.json) [最新公開件数](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1920/current-counts.csv) [言海の一次照合進捗](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/whole-genkai-batches-1907/independent-phase/cloud-progress.json)

### 19:10 JST 言海全巻の登録単位を作成し、言海・下學集31項を本登録

言海の残件全体を一括で出典照合する方式に変更した。3,140索引の処理順を0.37秒で作成。全巻の旧引用判定は12,062件の一致を確認し、12.04秒から4.70秒に短縮した。残り3,134索引のうち、旧項と重ならないのは995項、単独の旧項と重なるのは1,532項、旧項を複数候補で分ける対象は457項、既存の索引語義と範囲が重なるのは149項、複数旧項の確認が必要な単独索引は1項。 [実測](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/whole-genkai-batches-1856/overlap-plan/verified-comparison.json) [登録単位](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/whole-genkai-batches-1907/independent-plan/summary.json)

全巻キューの先行分から言海6項を本登録した。惡靈と明朝、戲と嘲笑をそれぞれ原本の境界で分け、旧URL4件を保持。下學集8・14・40・49コマでは25見出しと「玉兔」「金烏」の語義2件を登録し、字形3箇所を保留した。新規31項の公開詳細と匿名検索74件を確認済み。言海は語義付き36,275／39,409項、下學集は公開2,130項、朱点466箇所中317箇所を公開出典で確認した。 [旧項の分割](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/whole-genkai-first-partitions-1905/published.json) [下學集25項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-pending-8-14-40-49-1853/published-direct.json) [匿名検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1910/final-audit.json)

Dotの別作業は辞林29項、色葉字類抄34項、下學集16項。Codexの言海作業は旧引用と重ならない未照合961索引を識別子単位で進行中。下學集は本番出典が見つかっていない149朱点を処理中。既存IDとの重複を検査し、原画像の語義と境界が確定したものを本登録する。 [Dotの3辞書](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dot-public-closure-1910/verified.json) [言海作業対象961項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/whole-genkai-batches-1907/independent-phase/ranked-ranges.jsonl) [下學集の149朱点](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-remaining-1911/packet.json)

### 19:00 JST 7辞書の公開件数

大日本国語辞典110,997、下學集2,089、類聚名義抄32,607、色葉字類抄1,097、節用集7,168、辞林34,989項。言海は語義付き36,269／39,409項で、残り3,140項。辞林の全頁照合分は8,080〜8,209／31,934候補で、原画像から個別に本登録した分は別記録。 [7辞書の19時集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261228-1900.md) [集計の出典と検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-source-proof-20261228-1900.json)

### 18:53 JST 言海595・619コマと下學集41・74・75コマを本登録

言海619コマの対象25候補をすべて本登録。595コマは周辺のやますげを含め20項に語義を追加し、同じ原本見出しを指す2索引を保留した。今回追加した原文語義は63件。旧URL31件を保持し、OCRから漏れた「掖」の末尾と、脇腹に混ざった欄外の柱を原画像から拾い直した。 [対象47索引の内訳](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1853/scope.json) [脇腹・わぎへ](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-p619-mixed-1853/published.json)

下學集は23見出しを本登録し、2箇所を保留。朱点とOCR枠を確認した466箇所のうち本番出典に結び付くのは283箇所。今回のCodex作業は公開詳細68項、匿名検索257件を確認済み。 [下學集の登録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-pending-41-74-75-1840/published-direct.json) [朱点照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-live-heading-audit-1847/v41/summary.json) [通し検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1853/final-audit.json)

Dotの別作業は辞林21項、色葉字類抄18項、下學集9項、節用集新規1項と既存出典訂正1項。言海は語義付き36,269／39,409項。残り3,140項の出典と既存校訂案を一括で検証し、424コマの処理順と原画像照合の候補を出力した。 [Dotの4辞書](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dot-public-closure-1847/verified.json) [公開件数](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1853/current-counts.csv) [言海の全残件](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/whole-genkai-batches-1856/plan/summary.json)

### 18:34 JST 言海567・569コマの42候補完了、色葉・下學28項を本登録

567・569コマの言海42候補すべてに原文語義を追加した。水門・港と見晴・見張は、旧OCRが連結した本文から各索引に分け、旧URL24件を保持。三冬に混ざっていた身振の本文は身振へ移し、三冬の公開IDと神無月・霜月・極月の語義は保持した。Codexの公開詳細71項と匿名検索239件を確認した。 [42候補の完了範囲](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1833/scope.json) [水門・港と見晴・見張](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-p567-mixed-1828/published.json) [三冬と身振](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-p567-mifuyu-1830/published.json) [匿名検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1833/final-audit.json)

色葉字類抄の上15・中20・下15コマで13見出しを本登録した。中18・20コマの「壁」は別々の原画像出典として確認。大字の部立て6箇所を確認し、境界の不明な5箇所は保留。下學集35・43コマでは15項を本登録、綴じ目付近の1箇所を保留。朱点466箇所の再照合で登録済み252、確認待ち214箇所。 [色葉三巻13項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-iroha-wide-1820/published-direct.json) [色葉の部立て六箇所](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/section-review-20261228-1828.json) [下學35・43コマ](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-pending-35-43-1831/published-direct.json) [下學朱点の再照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-live-heading-audit-1833/v41/summary.json)

Dotの別作業は言海5項、辞林24項、色葉字類抄15項、下學集12項。最新の公開件数は大日本国語辞典110,997、下學集2,057、類聚名義抄32,607、色葉字類抄1,079、節用集7,167、辞林34,968。言海は語義付き36,224／39,409、残り3,185項には校訂に使える本文出典がある。 [Dotの4辞書](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dot-public-closure-1834/verified.json) [公開件数](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1833/current-counts.csv)

### 18:17 JST 言海564・565コマの42候補を完了、下學集19項を本登録

言海564・565コマの42候補と別枠の水溜・承鞚に原文語義を登録した。三道具・密陀僧・密陀油など、同じ旧OCRに混ざった見出しを分け、旧URL24件を保持。別項「みづき」に誤って付いていた稚木の原文を移し、元の安定IDには刊本の「承鞚ノ條ヲ見ヨ。」を戻した。蜜蜂の表記と水洟の読みも訂正。Codex作業の公開詳細64項と匿名検索243件を通しで確認した。 [42候補の完了範囲](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1815/scope.json) [言海旧OCR5項分割](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-p564-565-mixed-1805/published.json) [みづき・稚木・承鞚](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-p564-mizuki-1810/published.json) [蜜蜂と水洟の訂正](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-p565-index-proof-1813/published.json) [匿名検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1815/final-audit.json)

下學集26・64コマで19見出しを本登録し、11項は傍訓も確認。下學集の朱点466箇所は、登録済み228箇所、確認待ち238箇所。言海の同一矩形にあるOCR範囲を確認時にまとめて索引化し、42候補の判定を保ったまま中央値を4.77ミリ秒から0.83ミリ秒に短縮した。 [下學26・64](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-pending-26-64-1801/published-direct.json) [下學朱点の再照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-live-heading-audit-1815/v41/summary.json) [矩形照合の計測](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/performance-genkai-scan-positions-1817/verified.json)

Dotの別作業は言海7項、節用集3項、大日本国語辞典の既存4項の語義追補。辞林22項は18時の公開総数に反映済み。公開件数は大日本国語辞典110,997、下學集2,030、類聚名義抄32,607、色葉字類抄1,051、節用集7,167、辞林34,944。言海は語義付き36,177／39,409、残り3,232項には本文の校訂用出典がある。 [Dot言海・辞林・節用集](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dot-public-closure-1816/verified.json) [Dot大日本国語辞典](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dain-dot-closure-1813/verified.json) [公開件数](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1815/current-counts.csv)

### 18:00 JST 7辞書の公開件数

大日本国語辞典110,997、下學集2,011、類聚名義抄32,607、色葉字類抄1,051、節用集7,164、辞林34,944項。言海は語義付き36,126／39,409項で、残り3,283項。辞林の全頁照合分は8,080〜8,209／31,934候補で、原画像から個別に本登録した分は別記録。 [7辞書の18時集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261228-1800.md) [集計の出典と検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-source-proof-20261228-1800.json)

### 17:55 JST 大日本国語辞典・下學集68項と言海23項を本登録

大日本国語辞典の五巻30項に原文33語義を登録。「一洗」「內治」「內通」は原本の語義番号を保持し、「搔眉根」は別段に続く本文と由来を接続した。言海561・580コマの23項に原文24語義を追加。水竿と操、見と身過など、旧OCRが結合していた項目を分割した。旧URL15件を保持。Codex作業の公開詳細91項と匿名検索260件を通しで確認した。 [大日本五巻28項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-geometry-1740/published-direct.json) [大日本段送り2項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dain-cross-band-1753/published-direct.json) [言海561見出し分割](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-p561-partitions-1741/published.json) [言海580見出し分割](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-p580-partitions-1746/published.json) [匿名検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1755/final-audit.json)

下學集59・76コマと50・54コマの見出し38項を登録。50・54コマは字形2箇所を保留した。短檠は別項目のOCRが割り当てられていたため、原本の朱点座標・大字・傍訓から登録し、楾の旧出典を保持した。朱点466箇所の再照合で登録済み209箇所、確認待ち257箇所。言海580コマでは、旧OCRの順序が上段に戻る場合も段ごとに分け、出典138範囲を保ったままJPEGを従来の段分割から14.8%軽くした。 [下學59・76](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-pending-59-76-1739/published-direct.json) [下學50・54](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-pending-50-54-1749/published-direct.json) [短檠の出典照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-live-heading-audit-1754/verification.json) [下學朱点照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-live-heading-audit-1754/v41/summary.json) [段送りの切り出し計測](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-review-sheet-bands-1745/verified.json)

Dotの別作業は節用集10項。朱点あり6項と朱点なしの官名4項をそれぞれ確認。公開件数は大日本国語辞典110,997、下學集2,011、類聚名義抄32,607、色葉字類抄1,051、節用集7,164、辞林34,922。言海は語義付き36,126／39,409、残り3,283項には未校訂の本文出典がある。 [Dot節用集6項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-public-closure-1742/verified.json) [Dot節用集4項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-public-closure-1752/verified.json) [公開件数](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1755/current-counts.csv)

### 17:36 JST 言海561・578コマと下學集66・77コマを本登録

言海578コマの22項、561コマの13項に原文語義54件を追加した。578コマの「廻」は自動詞五義と名詞七義を別々の索引に収録。「桂・目鬘」と「目聰・目障」は各一つの旧OCRから原本の境界で分けた。旧URL25件を保持。下學集の20項は朱点直下の見出しを本登録した。16項は刊本の傍訓も確認。朱点466箇所の再照合で、登録済み171箇所、確認待ち295箇所。Codex作業の公開詳細55項と匿名検索209件を通しで確認した。 [言海578語義分割](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-p578-multisense-1730/verified.json) [言海578見出し分割](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-p578-partitions-1730/published.json) [言海561](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-p561-1734/verified.json) [下學集20項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-pending-66-77-1723/published-direct.json) [登録後の朱点照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-live-heading-audit-1734/v41/summary.json) [匿名検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1735/final-audit.json)

Dotの別バッチは言海7項、節用集103コマの朱点なし「前堂・前資」2項。節用集の2項は朱点候補7,752件とは別に集計した。公開件数は大日本国語辞典110,967、下學集1,973、類聚名義抄32,607、色葉字類抄1,051、節用集7,154、辞林34,922。言海は語義付き36,103／39,409、残り3,306項には未校訂の本文出典がある。 [Dot言海7項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-public-closure-1721/verified.json) [Dot節用集2項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-public-closure-1732/verified.json) [公開件数](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1735/current-counts.csv)

言海の旧引用の重複照合は、22候補の28件の判定を保ち、中央値3.752秒から0.042秒に短縮した。段をまたぐ出典画像を原寸で分割し、561・578コマのOCR引用313範囲をすべて保持。Cloudへ渡すJPEGを561コマで24.2%、578コマで50.9%軽くした。 [重複照合計測](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/performance-genkai-review-overlaps-1728/verified.json) [段ごとの切り出し比較](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-page-review-sheets-1731/verified.json)

### 17:19 JST 下學集・節用集27項と言海602コマの語義15項

下學集51・80コマの21項、節用集v209の6項を本登録した。「增水」は原本の小字「糝也」を追補。下學集の朱点466箇所を本番出典で照合し、登録済み151箇所、確認待ち315箇所。節用集は20候補のうち小字注2箇所を対象外とし、12候補を保留。既存候補の未解決は384件。v209の標準検証で既存10,281項を保持し、匿名詳細11,677件を確認。本番との差分は77コマの字形未確定1項。 [下學集21項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-pending-51-80-1702/published-direct.json) [增水の語義](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-p51-zousui-1711/published.json) [節用集v209](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-production-v209-1710/published.json) [隔離版との差分](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/qa-live-v209-1714/remaining.jsonl)

言海602コマの語義15項を公開した。「よか」は餘暇と句に、「よく」は名詞「欲」と規一・規二の「避」に分けた。横の二義、横路の三義を各索引に戻した。「軸」の同一画像矩形の重複枠や「沃土」の末尾に混じった翌年の傍訓は、変更前の履歴で保持した。旧URL11件を照合し、今回の原文語義20件、匿名検索115件を確認。Dotの別バッチ16項は計36出典、旧URL9件、匿名検索66件を検証し、Dotに計上した。 [旧OCRの分割](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-p602-repair-1702/partitions/published.json) [横・横路](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-p602-multisense-1717/verified.json) [42項の本番検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1718/final-audit.json) [Dot17時12分](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-public-closure-1712/verified.json) [Dot17時16分](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-public-closure-1716/verified.json)

公開件数は大日本国語辞典110,967、下學集1,953、類聚名義抄32,607、色葉字類抄1,051、節用集7,152、辞林34,922項。言海は語義付き36,061／39,409項。残る3,348項には未校訂の本文出典がある。原OCRの取得を必要なコマに絞り、参照先の索引を追加した。言海・節用集の実データ11項で一致を確認し、照合の中央値を2.321秒から0.0011秒に短縮した。 [公開件数](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1718/current-counts.csv) [索引追加後の計測](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/performance-target-source-pages-1708/verified.json)

### 17:00 JST 7辞書の公開件数

大日本国語辞典110,967、下學集1,916、類聚名義抄32,607、色葉字類抄1,034、節用集7,146、辞林34,922項。言海は語義付き36,030／39,409項で、残り3,379項。辞林の全頁照合分は8,080〜8,209／31,934候補で、原画像から個別に本登録した分は別記録。 [7辞書の17時集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261228-1700.md) [集計の出典と検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-source-proof-20261228-1700.json)

### 16:58 JST 言海の全索引に本文出典・下學集21項を本登録

言海で本文出典が未確定だった4項を解消した。172コマの「鐵木」は索引の「かなぎ」と原本の「なぎ」を記録し、537コマの「忽微」は中段左端から下段右端への語義をつないだ。273コマは他動詞「差」の17義を「指御子」「刺股」と分け、旧OCRの38引用を3項へ配分した。612コマでは「凜然」「龍膽」「厘揉」を分け、「厘揉」を614コマの「釐等具」へ結んだ。 [言海全索引の出典](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1658/genkai-coverage.json) [言海273コマ](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-coverage-1637/p273/published.json) [言海612コマ](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-coverage-1637/p612/published.json)

602コマは1コマの12候補をまとめて照合し、7項の語義を本登録した。旧OCRが複数項にまたがる5候補は保留した。今回の言海は計15項の語義を追加し、旧ID・旧URLを10件保持。16時56分にDotが公開した4項は出典17箇所・匿名検索16件を確認し、別に計上した。言海の語義付きは36,030／39,409項。残る3,379項には未校訂の本文候補または校訂案の出典がある。 [602コマの登録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-p602-1654/verified.json) [602コマの保留](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-p602-1654/held-peer-evidence.jsonl) [Dotの言海4項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-public-closure-1656/verified.json)

下學集48・52コマの21項を本登録し、「孔方兄」「青蚨」「龜鶴臺」に小字の原文語義を追補した。朱点466箇所のうち120箇所は本番出典が一致し、346箇所が確認待ち。言海・下學集を合わせた原文語義は35件、匿名検証は36項・119検索。公開語義総数の集計は、同じ230,548語義で一致したまま中央値2.101秒から0.210秒。 [下學集21項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-pending-48-52-1637/published-direct.json) [36項の匿名検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1658/final-audit.json) [集計の計測](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-coverage-1637/performance-counts/verified.json)

### 16:36 JST 下學集・節用集31項と言海の語義6項

下學集18・63コマの23箇所から22項を本登録した。「物忌令」の語義「書ノ名」と「藍」の語義「染草」は小字二列を原画像からつないだ。「柳」は欄末から次のコマへの続きが未確定。朱点466箇所の本番照合では99箇所が登録済み、367箇所が確認待ち。節用集v208は42候補から9項を本登録し、33候補を保留した。既存候補の未解決は392件。標準検証では登録10,281項、匿名詳細11,671件、検索11件。本番との差分は77コマの字形未確定1項。 [下學集22項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-pending-18-63-1620/published-direct.json) [節用集v208](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-production-v208-1626/published.json) [本番との差分](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/qa-live-v208-1630/remaining.jsonl)

言海214・236・294・308・333コマの6項に原文語義を登録した。二つの「こ」は「處。」と糸を数える助数語に分け、二つの旧OCR IDから各索引IDへ移した。「しじ」は隣欄の「四時」から区別し、333コマの「ず」は自動詞を登録した。214コマの「くねくねし」は466コマの「佞」の活字と照合し、次欄冒頭の「カシ。」まで語義をつないだ。旧OCR ID3件と元のURLを保持した。今回の匿名検索は重複を除いて75件。 [言海236コマ](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-p236-ko-split-1620/verified.json) [言海294・308・333コマ](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-uncovered-1629/verified.json) [言海214コマ](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-kunekuneshi-1634/verified.json) [37項の本番照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1636/final-audit.json)

公開件数は大日本国語辞典110,967、下學集1,895、類聚名義抄32,607、色葉字類抄1,034、節用集7,146、辞林34,901項。言海は語義付き36,011／39,409項で残り3,398項。そのうち3,394項に未校訂OCRや校訂案の本文出典があり、残る4項の出典位置は確認中。登録時の重複検査は236コマの実データで競合判定が一致したまま、中央値を3.286秒から0.024秒に短縮した。 [公開件数](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1636/current-counts.csv) [出典確認を要する4項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1636/genkai-coverage-holes.jsonl) [計測記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/performance-1620-genkai-page-filter/verified.json)

### 16:18 JST 大日本国語辞典・下學集49項を本登録

大日本国語辞典26項、下學集23項を本登録した。追加した原文語義は28件。第3巻399コマの「大倉署」「大倉丞」は、語義末が見出しに誤認された旧OCRを分割し、旧ID・語義IDと変更前の詳細を保存した。新規49項と既存訂正2項を匿名で照合し、検索125件を確認した。 [本番の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1616/final-audit.json) [大倉署・大倉丞](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dain-okura-boundary-1612/published-399.json)

大日本国語辞典は各巻2コマの30候補を照合し、25項を新規収録。3件は図版説明、1件は前項の用例末、1件は魚名の字形保留。「せんちあーる」は別枠で、334コマの次欄冒頭「一。」まで語義につないだ。下學集では32・45コマの24箇所から23項を収録し、魚偏の見出し1箇所を保留した。「左蒼龍」は欄末と左隣の欄頭をつなぎ、「右白虎」と合わせて小字の語義を収録した。朱点の本番出典照合は466箇所中77箇所が登録済み、389箇所が確認待ち。 [第3巻334コマ](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dain-sentiare-1604/published-direct.json) [下學集の語義](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-p45-guardian-senses-1611/published.json) [次の照合範囲](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-live-heading-audit-1614/v41/summary.json)

公開DBの最新照合では大日本国語辞典110,964、下學集1,873、類聚名義抄32,607、色葉字類抄1,034、節用集7,137、辞林34,876項。言海は語義付き36,005／39,409項で、残り3,404項。Dotの言海3項は原文引用13箇所と匿名検索11件を確認し、Dotに計上した。節用集v207の標準検証は登録10,272項、匿名詳細11,662件と検索8件。 [公開件数](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1616/current-counts.csv) [Dotの言海3項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-public-closure-1614/verified.json) [v207標準検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/verification-rZxWD7Ol/codex-registration-http-delta-v207.json)

### 16:00 JST 7辞書の公開件数

大日本国語辞典110,918、下學集1,830、類聚名義抄32,607、色葉字類抄1,014、節用集7,137、辞林34,853項。言海は語義付き36,002／39,409項で、残り3,407項。辞林の全頁照合分は8,080〜8,209／31,934候補で、原画像から個別に本登録した分は別記録。 [7辞書の16時集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261228-1600.md) [集計の出典と検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-source-proof-20261228-1600.json)

### 15:56 JST 4辞書55項の本登録と言海の語義2項

下學集22項、色葉字類抄15項、節用集6項、辞林12項を本登録した。原文語義は既存項への追加分を含め20件、匿名検索121件を確認。辞林は9コマの16候補を照合し、7コマの12項を公開した。全頁照合の件数には加えていない。色葉字類抄では「壁」と「乳」をOCRの連結枠から分け、分類標2件を別に記録した。 [辞林12項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-jirin-cached-1551/published-direct.json) [色葉字類抄15項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-iroha-wide-1537/published-direct.json)

下學集では37・42コマで20項、42コマの「臈次」「加級」をさらに2項登録。既存の「陞座」「起單」に傍訓を、「灌頂」に原文語義を追補し、旧見出し「昇進」は「一級」の語義に戻して旧IDと変更前の詳細を保存した。v41のOCR枠付き候補466箇所を本番と突き合わせ、29箇所を登録済みと確認。新規候補437箇所、近くにOCR枠がない朱点120箇所。 [下學集20項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-pending-37-42-1537/published-direct.json) [臈次・加級](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-p42-boundary-1550/published-direct.json) [下學集既存3項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-p42-enrichment-1548/published.json) [一級の訂正](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-p42-boundary-1550/published-42.json) [本番出典照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-live-heading-audit-1553/v41/summary.json)

言海は「かうや」「面倒」の語義を公開し、旧ID1件を保持した。未校訂の本文候補にも出典が紐づいていなかった索引項目は12から10に減った。節用集v207は橙橘・蠧・木鋒・裾・給・虎を公開し、7,137項。標準検証で既存10,266項と匿名詳細11,662件を確認。本番との差分は77コマの字形保留1項。 [言海2項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-uncovered-1539/verified.json) [節用集6項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-production-v207-1547/published.json) [本番との差分](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/qa-live-v207-1554/remaining.jsonl) [更新した校訂一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1555/summary.json)

### 15:36 JST 下學集・節用集の64項を本登録

下學集60項、節用集4項を本登録した。追加の原文語義は3件。既存の下學集16項に傍訓を追補し、新旧のIDと出典を照合した。「忩劇」は75・79コマの見出しと傍訓を同じ公開項目に結び付けた。今回の匿名検索は計149件。 [欄をまたぐ見出しを含む11項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-wide-priority-1510/published-direct.json) [53・60コマの21項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-ocr-geometry-1511/published-direct.json) [44・79コマの28項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-pending-44-79-1527/published-direct.json) [忩劇の出典](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-sokogeki-attestation-1532/published.json)

下學集v40は、OCR見出し枠が近くにない未確認朱点120箇所、近傍の境界確認663箇所。OCR枠付きの残り489箇所を本番と突き合わせ、出典が一致する25箇所を特定し、次の新規登録候補を464箇所に絞った。登録済み25項のうち傍訓の確認待ちは8項。節用集v206は既存10,262項を保持し、匿名詳細11,656件を標準検証。初回群の未解決は407件。本番との差分は77コマの字形未確定1項。 [下學集の出典一致](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-live-heading-audit-1534/v40/summary.json) [節用集4項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-production-v206-1527/published.json) [本番との差分](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/qa-live-v206-1534/remaining.jsonl)

15:35の本番DBで、大日本国語辞典110,918、下學集1,793、類聚名義抄32,607、色葉字類抄962、節用集7,131、辞林34,790項。言海は語義付き36,000／39,409項で残り3,409項。Dotの追加7項は原OCR引用31箇所、旧ID5件、匿名検索31件を検証してDotに計上した。 [7辞書の公開件数](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/qa-live-v206-1534/confirmed-source-counts.csv) [更新後の校訂一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1534/summary.json)

### 15:00 JST 7辞書の公開件数と次の照合範囲

15:00の本番DBでは、大日本国語辞典110,873項、下學集1,720項、類聚名義抄32,607項、色葉字類抄943項、節用集7,127項、辞林34,765項。言海は索引39,409項中35,989項が語義付きで、残り3,420項。隔離DB v205の10,262項を本番と照合し、公開との差分は節用集77コマの字形が未確定の1項。 [7辞書の15時集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261228-1500.md) [隔離と本番の差分](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/qa-live-inventory-v205-1459/remaining.jsonl)

15時の集計後に、大日本国語辞典の第1巻43・147、第2巻133・406、第3巻160・334、第4巻187・261、第5巻211・469コマの32候補を原画像照合し、28項を本登録した。新規29語義、匿名検索87件を確認。第4巻261コマの「納戶方」を「納戶頭」から分け、納戶頭の旧ID・語義ID・変更前の詳細を保存した。字形・欄境界を確定できなかった4候補と、本文の後続箇所・細字の一部は保留した。 [27項の本登録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-geometry-1459/published-direct.json) [納戶頭・納戶方の出典分割](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dain-boundary-1505/published-261.json) [更新後の校訂一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1506/summary.json)

15:09に言海の索引39,409項から語義付き35,993項、残り3,416項を確認した。15時集計後にDotが公開した4項は原OCR引用11箇所と匿名検索15件を検証し、Dotへ計上した。 [言海4項の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-public-closure-1506/verified.json) [15:09時点の言海](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1506/final-genkai-count.json)

### 14:58 JST 4辞書44項の本登録と判定照合の高速化

辞林19項・20語義、下學集10項、色葉字類抄11項、節用集4項を本登録し、匿名検索100件を確認した。辞林の短い語義の照合は原本17コマに分布し、全頁照合の集計とは別記録。686・687コマの「飛揚」は同一版面にあり、687コマの1項を採録した。色葉字類抄では上100・中8・下8コマを照合し、分類標「飲食付」1件、小字の反切注1件、保留8件を記録した。 [辞林19項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-jirin-cached-1438/published-direct.json) [色葉字類抄11項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-iroha-wide-1444/published-direct.json)

下學集は近くにOCR見出し枠がない朱点を141から131箇所に絞った。残り54コマ131箇所の画像をコマごとに切り出した。24候補で最大メモリの中央値が3.17 GBから0.30 GBに減り、シートと座標記録はバイト単位で一致した。辞林の判定表を索引化し、12,000候補の判定照合は5.25秒から0.21秒。実際の承認記録417項で結果が一致した。 [下學集10項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-wide-priority-1435/published-direct.json) [朱点131箇所](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-next-v38-1451/packet.json) [辞林の計測](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/performance-1442-overlap/jirin-decision-comparison.json)

節用集v205は諸夏・鏑・能路志・極を公開し、公開見出し7,127項。今回の36候補のうち32件は保留。標準検証で既存10,258項を保持し、匿名詳細11,652件と検索6件を確認した。言海はDotの追加10項を、原OCR引用40箇所、旧ID5件、匿名検索44件で照合し、Dotへ計上した。 [節用集v205](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-production-v205-1456/published.json) [標準検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-21-29-33-34-56-64-1451/verify.log) [言海の最新3項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-public-closure-1452/verified.json) [7辞書の校訂一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1457/summary.json)

### 14:32 JST 4辞書50項の本登録と節用集v204の確認

辞林21項・23語義、下學集15項・4語釈、色葉字類抄12項・3語釈、節用集2項を本登録し、匿名検索123件を確認した。辞林の442・447・454・726・812コマは個別照合分に計上し、全頁照合分との重複を避けた。色葉字類抄は分類標3件・小字注1件を別記し、8件を保留した。 [辞林21項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-jirin-geometry-1414/published-direct.json) [色葉字類抄12項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-iroha-wide-1414/published-direct.json)

下學集は朱点の前後を広めに照合し、OCR見出し枠が近くにない未確認朱点を156から141箇所に減らした。杙と杭はそれぞれの朱点と出典枠で区別し、佗界の語釈「死去」を次の「臨終」から分離した。 [下學集13項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-wide-priority-1414/published-direct.json) [杭と佗界](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-hang-takai-1424/published-direct.json) [下學集の残件](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-residual-v37-1425/summary.json)

節用集の懺法・打をv204で公開し、見出しは7,123、一次校訂群の未解決は415件。標準コマンドで匿名詳細11,648件を検証した。隔離登録10,258項と本番の登録状況の差分は、77コマの字形未確定1項。言海ではDotが公開した追加11項の原OCR40箇所・旧ID7件・匿名検索47件を確認し、Dotへ計上。14:31時点で言海は語義付き35,979／39,409項、残り3,430項。 [節用集v204](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-production-v204-1430/published.json) [標準検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-6-10-18-28-78-93-1424/verify.log) [言海11項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-public-closure-1425/verified.json) [公開件数](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/qa-live-inventory-v204-1431/current-sources.csv)

### 14:12 JST 言海の隔離登録から本番への差分を解消

言海の「逆徒」「汐吹貝」の既存索引に原文語義を登録した。「行人偏」は隣項に混入していた原OCRを原画像でつなぎ直し、語義と別表記の計3出典を追補した。旧OCR二項の全文・出典・検索語形を保存し、旧URLの転送と匿名検索12件を確認した。「鹽豚」の公開語義は出典とともに照合し、隣接する未確定の字は原OCRを履歴に残した。 [言海の本登録と旧ID](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-staged-holds-1407/published.json)

隔離DBのv203登録10,256項を本番と再照合し、公開差分は節用集77コマの襖候補1項となった。 [本番との差分](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-staged-holds-1407/remaining-after.jsonl)

### 14:07 JST 言海v203の本番差分を確認中

14:06の照合で隔離登録10,256項のうち本番で確認を要する3項を特定した。Codexは言海202コマ「逆徒」と308コマ「汐吹貝」を担当し、隣接する「行人偏」「鹽豚」の公開出典を照合する。節用集77コマの襖候補は朱点判断が未確定のため保留を継続する。 [本番との差分3項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/qa-live-inventory-v203-1406/remaining.jsonl)

### 14:05 JST 4辞書39項の本登録と14時の集計

Codexは大日本国語辞典20項、節用集11項、下學集7項、辞林1項を本登録した。追加の語義は32件。既存3項の出典・境界を修正し、匿名検索103件を確認した。大日本国語辞典では「にもして」を原本の「いかにしても」の二義に修正し、細聲の出典から別段の「細鞦」を分離した。英語Tentの名詞は同じコマの副詞「てんと」と別項として確認した。 [大日本国語辞典の五巻18項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-geometry-1347/published-direct.json) [いかにしても](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dain-boundary-1358/published-114.json) [細聲・細鞦](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dain-boundary-1358/published-123.json) [名詞てんと](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-tent-1400/published-direct.json)

節用集v203は既存10,245項を保持し、追加11項と匿名詳細11,646件の標準検証を通過した。公開見出しは7,121、一次校訂群の未解決は417件。下學集は初回照合が残っていた朱点38箇所から7項を本登録し、小字注28箇所を確認、3箇所を保留した。近くにOCR見出し枠がない朱点の残りは191から156箇所に減った。 [節用集の本登録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-production-v203-1356/published.json) [標準検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-11-12-13-86-94-98-1347/verify.log) [下學集7項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-first-pass-1346/published-direct.json) [下學集156箇所](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-residual-v36-1356/summary.json)

14時集計で見つかった辞林666コマの反對を本登録した。番太の旧IDと検索語形を保持し、誤って付いた第三の原OCR引用を反對の第二義の番号へ戻した。言海の追加35項は原OCR引用100箇所、旧25 ID、匿名検索141件を照合し、Dotへ計上した。14:00時点の言海は35,958／39,409項に語義があり、残り3,451項。 [辞林の登録漏れ対応](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/jirin-hantai-production-1402/published.json) [言海19項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-public-closure-1353/verified.json) [言海16項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-public-closure-1404/verified.json) [7辞書の14時集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261228-1400.md)

### 14:02 JST 辞林666コマの登録漏れを確認中

14時の集計で、辞林666コマの反對が隔離DBの確認済み一覧にあり、公開DBには未登録であることを確認した。Codexは反對と隣接する番太の2項を担当し、旧IDと検索語形を保持する手順で本番照合を行う。 [14時の集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261228-1400.md)

### 13:44 JST 原画像の選別で39項を本登録

Codexは下學集23項・3語釈、色葉字類抄16項・4語釈を本登録し、既存2項の出典を修正した。匿名検索76件を確認。色葉字類抄の上22・中37・下100コマでは分類標2件を別記し、字形6件を保留した。 [下學集5項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-43-48-62-64-66-67-1322/published-direct.json) [色葉字類抄16項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-iroha-22-37-100-1322/published-direct.json)

下學集では小字注24箇所を確認し、墨字の幅・密度で優先した20箇所から18項を公開した。楾・盥の分割では旧IDを楾に引き継ぎ、先達は語義「引導ノ人也」に修正して羈旅を独立させた。朱点の照合待ちは238から191箇所。 [優先照合16項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-ink-priority-1334/published-direct.json) [楾・盥](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-handwash-split-1337/published-correction.json) [先達・羈旅](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-journey-boundary-1338/published-correction.json) [残件と優先順位](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-rank-command-v35-1342/summary.json)

Dotの追加の言海145項について原OCR引用323箇所、旧91 ID、匿名検索587件を検証した。公開145項はDotへ計上する。 [言海66項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-public-closure-1322/verified.json) [言海33項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-public-closure-1332/verified.json) [言海46項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-public-closure-1343/verified.json)

### 13:17 JST 3辞書26項の本登録と差分作成の高速化

下學集12項・4語釈、色葉字類抄11項・3語釈、節用集3項を本登録し、匿名検索52件を確認した。下學集は「孔子」「楹」「山梁」「珠」などを登録し、未確認朱点を256から238箇所に減らした。色葉字類抄は「鵼」「人民」「延嘉房」などを登録し、分類標5箇所を別記、字形または境界7件を保留した。 [下學集の本登録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-25-28-29-32-44-52-1303/published-direct.json) [色葉字類抄の本登録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-iroha-68-67-14-1303/published-direct.json)

節用集v202の榼・分別・座禪を公開。既存10,242項を保持し、公開見出しは7,110、一次校訂群の未解決は428件。差分の準備では前版の二重読込みを廃止し、画像確認と受領記録のハッシュ計算を必要な範囲にまとめた。変更前後各5回の中央値は844ミリ秒から638ミリ秒。差分を含めた16,764行の出力は同一。 [節用集の本登録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-production-v202-1316/published.json) [標準の差分検査](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-40-44-45-69-80-82-1303/verify.log) [高速化の計測](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/performance-1313/verified.json)

Dotが本登録した言海61項は原OCR引用140箇所、旧30 IDと匿名検索244件を確認済み。61項はDotへ計上する。 [言海61項の本番確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-public-closure-1304/verified.json)

### 13:04 JST 下學集・色葉字類抄・節用集の原画像照合

Codexは下學集25・28・29・32・44・52コマの朱点18箇所、色葉字類抄の上68・中67・下14コマの候補、節用集40・44・45・69・80・82コマの保留36箇所を確認中。出典と前後の見出し境界を確認したものから登録する。 [下學集の対象](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-25-28-29-32-44-52-1303/packet.json) [色葉字類抄の対象](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-iroha-68-67-14-1303/packet.json) [節用集の対象](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-40-44-45-69-80-82-1303/packet.json)

### 13:01 JST 7辞書の集計と下學集17項の追加公開

13:00時点で言海は39,409索引中35,774項が語義付き、残り3,635項。大日本国語辞典110,834、辞林34,720、類聚名義抄32,607、節用集7,107、色葉字類抄858、下學集1,623。全巻の確定総数がない辞書は現時点の公開実数を記録した。 [13時の7辞書進捗](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261228-1300.md)

集計後に下學集36・49・58・80コマの行幸、木蘭地、舶、寵辱、朦朧など17項を本登録。朦朧の「日月不明皃也」は小字二列の語釈として採録した。匿名検索32件を確認し、未確認朱点を273から256箇所に減らした。 [17項の本登録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-36-49-58-80-1257/final/published-direct.json) [次の残件一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-residual-v32-1301/summary.json)

### 12:55 JST 4辞書50項の本番確認と残件更新

今回の本登録は下學集19項、大日本国語辞典16項、色葉字類抄13項。言海では既存索引2項に語義を登録した。4辞書の匿名検索121件を確認。色葉字類抄の中23・下41コマは「釣臺」「束柱」「雀鷂」「草座」などを登録し、小字注1箇所を別記。酒に続く字と渠の旁の2件は保留した。 [色葉字類抄の本登録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-iroha-47-23-41-1250/final/published-direct.json) [残件一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1253/summary.json)

言海629コマの「をしむ」の3語義と「をしむらくは」の1語義を別々の既存索引IDに登録した。旧OCR項の全11引用を10箇所と1箇所に割り当て、旧詳細・旧見出しの検索語形・旧URLの転送を本番で再確認した。 [言海の分割と旧履歴の確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-osimu-boundary-1244/verified.json)

下學集の未確認朱点273箇所を66コマ分の原画像へ再結合し、全候補の座標と画像・OCRのハッシュを固定した。125箇所は初回照合、148箇所は過去の切り抜きで保留したため広い範囲を用意した。 [273箇所の原画像一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-residual-v31-1254/packet.jsonl) [一覧の集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-residual-v31-1254/summary.json)

Dotの別68項は、原OCR引用150箇所、旧34 ID、匿名検索277件をCodexが照合した。68項はDotの登録数に計上する。 [言海20項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-public-closure-1244/verified.json) [言海48項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-public-closure-1254/verified.json)

### 12:48 JST 本登録35項と言海629コマの出典分割

大日本国語辞典16項・18語義と下學集19項・2語釈を本登録し、匿名検索84件を確認。下學集は小字注14箇所を分類し、字形・裏写りの疑い3箇所を保留。近くにOCR見出し枠がない未確認朱点は306から273箇所。 [大日本国語辞典の公開確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-i106-i193-ii99-ii268-iii283-1238/published-direct.json) [下學集の公開確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-13-22-38-46-63-74-1238/published-direct.json) [下學集の朱点集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-layout/whole-volume-triage-summary-v31.json)

Codexは言海629コマの「をしむ」「をしむらくは」にのみ範囲を追加し、両方の索引IDを使って3語義と1語義を分離する。旧OCRの11引用を10箇所と1箇所へ割り当て、旧版の詳細・検索語形と旧URLの転送を同一トランザクションで確認した。 [分割の本番試験](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-osimu-boundary-1244/preview.json) [原画像の範囲](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-osimu-boundary-1244/bounds.jpg)

### 12:40 JST 下學集と大日本国語辞典の担当範囲

Codexは下學集13・22・38・46・63・74コマの未確認朱点36箇所と、大日本国語辞典第1巻106・193コマ、第2巻99・268コマ、第3巻283コマの16候補を照合中。既存の候補IDと出典座標を使い、見出し・語義・注記を原本で分ける。 [下學集の対象](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-13-22-38-46-63-74-1238/packet.json) [大日本国語辞典の対象](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-i106-i193-ii99-ii268-iii283-1238/packet.json)

### 12:37 JST 校訂一覧と差分検査の高速化

同一の節用集v201で変更前後を各5回比較した。コマ別の原OCR行・IIIFメタデータを使い回し、原画像付き一覧は3.77秒から3.28秒、生成済み画像確認は81.1ミリ秒から64.7ミリ秒になった。照合済みの公開詳細を再解析する処理を省いた差分検査は5.19秒から4.50秒に短縮。原画像774コマ・一覧9,302件と公開詳細11,632件、匿名検索9件の結果は一致した。 [校訂一覧の比較](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/performance-1230/warm-verified.json) [標準の差分検査](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/performance-1230/standard-command.log)

Dotが本登録した言海45項は、原OCR引用102箇所、旧20 ID、匿名検索182件をCodexが照合した。45項はDotの登録数に計上する。 [言海45項の本番確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-public-closure-1236/verified.json)

### 12:28 JST 節用集v201の本登録と差分検証

原画像で確認した土器・羅刹・波太板・忘憂草・輾然・座・隔・左右袖を本登録。節用集の公開見出しは7,099から7,107。既存10,234項を保持し、差分検査と匿名検索9件を確認した。細字注3箇所は別記し、字形と境界の保留38箇所を記録した。一次校訂コホート全体では未解決が444から433件に減った。77コマの既往校訂は引き続き公開保留。 [節用集v201の公開確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-production-v201-1226/published.json) [差分検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-6-8-9-11-14-18-21-1221/verify.log) [次の原画像照合一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/v201.html)

Dotが公開した言海の別20項は原OCR引用44箇所、旧15 ID、匿名検索83件を確認した。 [言海の公開確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-public-closure-1223/verified.json)

### 12:22 JST 3辞書59項の本番確認

下學集33項と色葉字類抄20項を新規登録し、言海の索引6項に原画像から語義を追加した。匿名検索は合計118件。下學集では「藪」「贄」「宇賀神」「著到」の語釈も登録し、近くにOCR見出し枠がない未確認朱点を358から306箇所に減らした。77コマの朱点を再集計する際のOCR出典照合を、結果を変えずに中央値0.170秒から0.091秒に短縮した。 [下學集の本登録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-12-17-42-61-72-75-77-1204/published-direct.json) [朱点集計の計測](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-layout/benchmark-v29-scan-digest-index.json)

色葉字類抄は上39・中44・下16コマの20項・10語釈を本登録。暴雨の傍訓と白雨の見出しは、登録前検査で枠の重なりを見つけ、原本で別々の座標に確定した。分類標5箇所を記録し、字形5件を保留。 [色葉字類抄の本登録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-iroha-39-44-16-1204/published-direct.json) [分類標の出典](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/section-review-20261228-1208.json)

言海では本文候補が割り当てられていなかった「手裏劍」「野生（代）」「緒止」「をばむこ」など6項に語義を追加。原OCR引用10箇所と旧3 IDの履歴・転送を確認した。「をしむらくは」の語義は原本で確認できたが、直前の「をしむ」に同じ出典が混在し、旧3語義を保った分割が必要なため公開を保留した。Dotが本登録した別の34項は、原OCR引用87箇所と匿名検索139件を確認した。 [言海6項の公開確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-uncovered-1211/verified.json) [保留13項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-uncovered-1211/holds.json) [Dotの34項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-public-closure-1213/verified.json)

Codexは節用集6・8・9・11・14・18・21コマの未解決49箇所を原画像照合中。 [担当範囲](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-6-8-9-11-14-18-21-1221/packet.json)

### 12:14 JST 言海の本文割当がない19項

Codexは言海の公開語義がなく、同一索引への暫定本文候補もない19項を原画像で確認する。Dotの候補範囲からは抽出条件で分かれている。下學集の52朱点は33項を本登録、小字注19箇所を分類。未確認朱点を358から306箇所に減らし、匿名検索56件を確認した。 [言海の対象19項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-uncovered-1211/rows.jsonl) [下學集の本登録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-12-17-42-61-72-75-77-1204/published-direct.json) [全巻朱点の集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-layout/whole-volume-triage-summary-v30.json)

### 12:06 JST 下學集と色葉字類抄の担当範囲

Codexは下學集12・17・42・61・72・75・77コマの未確認朱点52箇所と、色葉字類抄の上39・中44・下16コマの候補30件を原画像照合中。Dotが本登録した言海36項は、原OCR引用108箇所、旧13 ID、匿名検索150件をCodexが確認した。言海36項はDotの登録に計上する。 [下學集の対象](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-12-17-42-61-72-75-77-1204/packet.json) [色葉字類抄の対象](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-iroha-39-44-16-1204/packet.json) [言海の本番確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-public-closure-1204/verified.json)

### 12:00 JST 7辞書の公開集計と登録の差分確認

今の照合では4辞書に76項を本登録し、下學集の既存1項を旧IDで訂正した。匿名検索142件を確認。大日本国語辞典は京中・鄕談・鄕地・兼程・喧闐・兼吞・締結・低減・定見の9項・11語義を本登録した。「締結」「低減」は原本の一・二の語義を分け、9候補を公開IDに結び付けた。 [大日本国語辞典9項の本登録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-ii67-ii283-iv62-1151/published-direct.json)

節用集の登録差2件を照合。76コマの「梓（アヅサ）」を本登録し、63コマの「梓（マユミ）」と出典を分けた。77コマの1件は旧校訂「襖」と原画像の偏が一致するか再確認が必要なため公開保留とした。12時の節用集は公開7,099見出し。言海は39,409索引中35,532項が語義付きで、残り3,877項。Dotが公開した直近の言海31項は、原OCR引用96箇所・匿名検索133件をCodexが確認した。 [12時の7辞書集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261228-1200.md) [節用集「梓」の本登録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-public-missing-1157/published.json) [77コマの公開保留](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-public-missing-1157/publication-hold.json)

### 11:52 JST 3辞書66項の本登録と既存1項の訂正

下學集20・34・40・57・59・78コマで32項・3語義を本登録。40コマの「先達」には「引導人義也」を出典位置付きで採録した。77コマの旧OCR「先達」は「先途（センド）」と確認し、旧IDを維持して訂正した。本番の匿名検索で「先達」と「先途」が別IDに返り、旧表記の検索から誤ったIDが外れた。朱点48箇所のうち小字注7箇所と同じ朱点の広がり1箇所を分類し、8箇所を保留。全巻の近傍にOCR見出し枠がない未確認朱点は398から358箇所。 [下學集の公開登録と訂正](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-20-34-40-57-59-78-1135/published-correction.json) [全巻朱点の集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-layout/whole-volume-triage-summary-v29.json)

節用集v200は飯籮・一塔度僧・妨嫌・圍遶など11項を本登録し、既存10,223項を保持。細字注7箇所を分類して全体の未解決を462件から444件に減らした。色葉字類抄の上103・中90・下35コマは、嗟呼・哀慕・山科・勇敢など23項を本登録。「嗟呼」は小字の「歎也」を別枠で語釈として採録。諸寺付・國郡付・諸社付・疊字付は分類標として別記した。3辞書の匿名検索111件を確認した。 [節用集v200の公開登録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-production-v200-1147/published.json) [色葉字類抄23項の公開登録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-iroha-103-90-35-1145/published-direct.json)

言海はDotの公開26項の原OCR引用76箇所、旧8 ID、匿名検索108件をCodexが確認した。大日本国語辞典の第2巻67・283コマと第4巻62コマの9候補はCodexが校訂中。 [言海の公開確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-public-closure-1147/verified.json) [大日本国語辞典の担当範囲](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-ii67-ii283-iv62-1151/packet.json)

### 11:38 JST 下學集・節用集の担当範囲

Codexが下學集20・34・40・57・59・78コマの48朱点と、節用集5・7・10・78・93コマの保留46箇所を原画像照合中。Dotの言海の公開分59項は、原OCR引用153箇所、匿名検索246件、旧32 IDをCodexが照合した。同じ59項はDotの登録数に計上する。 [下學集の候補位置](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-20-34-40-57-59-78-1135/packet.json) [節用集の候補位置](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-5-7-10-78-93-1135/packet.json) [言海59項の公開確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-public-closure-1135/verified.json)

### 11:34 JST 確認7工程の計測と辞林・下學集の本登録

各工程を旧版と新版で交互に5回ずつ測定し、原OCR5,532コマから作る4,479コマの校訂一覧と再撮影参照、公開語義参照の出力が一致した。色葉字類抄3巻の切り替えを伴う原OCR読み込みは112ミリ秒から23ミリ秒。公開338項・匿名1,155検索は5.51秒から3.81秒で、公開詳細・結果・到達ページが一致した。 [7工程の実測と比較](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/seven-check-bottlenecks-1119/verified.json)

辞林は769・809・821・822・823・827・833・834コマの無品・亂世・輦臺・遺稿・威勢など8項・9語義を本登録し、匿名25検索と候補8件の公開IDへのリンクを確認した。言海の公開語義は読解に使い、辞林固有の本文と区別した。辞林の全頁照合の分担には加えない。 [辞林8項の本登録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-jirin-published-comparisons-1113/published-direct.json)

下學集は30・33・52・56・60・67コマの朱点36箇所から、金絲香合・篲・椰子盃・竹篦など28項・1語義を本登録し、匿名42検索を確認。小字注4箇所・欄外朱色1箇所を分類し、3箇所を保留した。全巻で近傍にOCR見出し枠がない未確認朱点は431から398箇所。30コマと64コマの「零」はそれぞれの出典を持つ別IDで、いずれも匿名検索で確認した。 [下學集28項の本登録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-30-33-52-56-60-67-1126/published-direct.json) [下學集全巻の朱点集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-layout/whole-volume-triage-summary-v28.json)

### 11:13 JST 節用集・色葉字類抄の44項を本登録

節用集v199は12項を公開し、既存10,211項を保持した。鏟・饍・屬纊・淺小井・寂寥などを出典と結び付け、48箇所のうち小字注3箇所を分類、33箇所を保留した。全体の未解決は477件から462件。色葉字類抄は上35・中74・下83コマの趨走・商賈・隼司・庖屋など32項を公開し、地儀付・植物付を分類標、8箇所を保留とした。商賈と宿債の小字「同」の出典を別に確認し、宿債の公開IDと詳細を保持した。2辞書の匿名検索58件を照合し、色葉字類抄32候補は未登録の公開一覧から外れた。 [節用集v199](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-production-v199-1108/published.json) [色葉字類抄32項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-iroha-35-74-83-1101/published-direct.json) [候補一覧の集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1112/summary.json)

言海はDotの公開分63項の原OCR引用125箇所、旧45 ID、匿名検索254件をCodexが照合した。Codexは辞林769・809・821・822・823・827・833・834コマの公開語義と一致する候補8項を照合中。 [言海の公開確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-public-closure-1112/verified.json)

### 11:04 JST 原画像照合中の範囲

Codexが節用集40・47・76・96・98・103コマの保留48箇所と、色葉字類抄の上35・中74・下83コマのOCR候補42箇所を照合中。両範囲の候補IDと原画像の位置を固定した。 [節用集の照合範囲](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-40-47-76-96-98-103-1101/packet.json) [色葉字類抄の照合範囲](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-iroha-35-74-83-1101/packet.json)

### 11:00 JST 7辞書の公開状況

公開DBの11時集計を記録した。下學集1,511、色葉字類抄770、大日本国語辞典110,809、節用集7,075、辞林34,712、類聚名義抄32,607。言海は39,409索引中35,335項に公開語義がある。今回の言海はDotの追加65項も別途、原OCR引用121箇所と匿名検索259件をCodexが確認した。各辞書の総数が未確定の欄は、原画像の残件と公開済みの実数を分けて記録した。 [7辞書の毎時集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261228-1100.md) [言海65項の匿名確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-public-closure-1058/verified.json)

### 10:58 JST 原画像から37項を本登録、既存1項を校訂

下學集は11・19・27・47・50・65コマの未確認朱点42箇所から、「繩手」「書院」「段子」「簸屑」など31項を本登録。「繩手」の「直路也」と「簸屑」の「惡茶也」は本文の座標を分けて採録した。小字注6箇所を分け、淡い点の帰属や異体字5箇所を保留。全巻で近傍にOCR見出し枠がない未確認朱点は468から431箇所になった。 [下學集31項の公開確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-11-19-27-47-50-65-1047/published-direct.json) [全巻の朱点集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-layout/whole-volume-triage-summary-v27.json)

大日本国語辞典は言海の公開語義を手掛かりに、原画像で「聊」「いざ」「くらくら」「鱮」「しの」「四海」の6項・10語義を確認して本登録。「いざ」は同コマ右隣の既存名詞を保ち、左の感動詞を別のIDにした。「鱮」の第二表記は字形確認を保留した。「いみじ」は既存IDに語義・補説・用例3例を追記し、旧出典と現代語訳案を保持。新規と訂正を合わせて匿名検索73件を確認した。 [大日本国語辞典6項の公開確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-public-comparisons-1048/published-direct.json) [いみじの本登録結果](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/imiji-production-1057/published.json)

新規6件と既存訂正1件が公開IDに結び付き、未登録候補の出力から外れた。公開語義の出典範囲11,221を照合し、元OCRと同じ範囲3箇所と、別辞書を比較する535候補に公開出典を付けた。 [次回の照合結果](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1057/summary.json)

### 10:48 JST 原画像照合の担当と、言海の公開確認

Codexは下學集11・19・27・47・50・65コマの未確認朱点42箇所と、大日本国語辞典の公開語義比較から選んだ6コマの原画像を確認中。言海はDotの公開分127項について、203箇所の原OCR引用、旧82 IDの履歴と転送、匿名509検索をCodexが確認した。127項はDotの登録数にのみ計上する。 [言海の匿名検索・出典の確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-public-closure-1045/verified.json)

### 10:43 JST 原画像からの本登録と公開語義の再利用

公開辞書DBで試験後に、大日本国語辞典6項・6語義と、下學集32項・1語義を本登録した。大日本国語辞典は既刊の言海の語義を手掛かりに、原画像で「いかいかし」「いなのめの」「曲水豐明」「をち」などの本文を確認した。6項を公開IDと結び付け、最新の未登録候補から外れたことを検証した。下學集73コマの「鎰」は本文の「二十四兩也」を左右の出典座標付きで登録した。OCR見出し枠が近くにない未確認朱点は514箇所から468箇所に減った。 [大日本国語辞典の本登録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-public-comparisons-1034/published-direct.json) [下學集の本登録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-16-28-44-53-69-73-1033/published-direct.json) [下學集全巻の集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-layout/whole-volume-triage-summary-v26.json)

節用集v198、粒捩・粒納豆、鮓を含めて今回の本登録は50項。既存2項は旧IDと旧語義を履歴に残して訂正した。匿名検索103件を確認した。最新の公開語義を使い、元OCRと同じ出典範囲の3領域を再確認から除き、別辞書の530候補に比較用の語義・出典を付けた。 [最新版の照合結果](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1043/summary.json) [比較資料](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1043/published-sense-references.jsonl)

### 10:34 JST 公開語義の再利用と本登録の確認

節用集v198の9項に続き、大日本国語辞典40コマの「粒捩」「粒納豆」と、下學集32コマの「鮓」を本登録した。大日本国語辞典の既存「つぶねぐさ」「踝」は旧IDを保持し、誤って付いていた語義を分けて過去の詳細・検索語形を履歴に残した。下學集51コマの「鮓」は既存IDと出典を保持した。 [節用集の本登録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-production-v198-1023/published.json) [大日本国語辞典の公開検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/grain-production-1032/public-verified.json) [鮓の本登録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/sushi-production-1032/published.json)

本番から出典が原OCRと一致する語義範囲10,889件を抽出した。同じ出典で一意に語義が確定する3領域を再確認の対象から外し、見出し・読みが一致する別辞書の527候補に本番語義を参照として添えた。 [再利用した語義と候補](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-sense-reuse-1027/published-sense-references.jsonl)

### 10:29 JST 本登録と旧項目の訂正

節用集v198の9項をCodexが公開DBに本登録し、7,066から7,075見出しになった。詳細・出典・検索語形が一致し、公開検索16件を確認した。色葉字類抄の先行34項は公開担当の本登録後に匿名検索44件を確認した。以前から出典が確定していた大日本国語辞典40コマの「粒捩」「粒納豆」の分割と、下學集32コマの「鮓」の公開追加をCodexが担当する。 [節用集の本登録記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-production-v198-1023/published.json) [色葉字類抄の公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-1020/iroha34-1023.json)

### 10:24 JST 本登録の担当

節用集v198の検証済み9項はCodexが本登録を担当する。色葉字類抄の先行34項は公開担当の1015バッチとして照合する。次の校訂一覧から、公開側で出典と語義を照合できた項目を振り分けに使う。

### 10:20 JST 色葉字類抄34見出しを公開担当へ引き継ぎ

上49・中43・下79コマの42箇所を照合し、「邊土」「辨濟」「平明」「洛叉」「邪氣」「生靈」「臈次」など34見出しを隔離登録した。「邊土」は同じOCR枠の「邊圡」「シント」を、原画像で「邊土」「ヘント」と確認し、大字と傍訓の文字範囲・座標を分けた。「疊字」「重點」は下79コマの分類見出し、「鳥鳴聲」は小字注。字形・境界5箇所と「邪氣」の傍訓の矩形を保留した。 [原画像入稿](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-iroha-1015.json) [隔離側の匿名確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-iroha-49-43-79-1015/anonymous-http.json) [邊土の原画像](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-iroha-49-43-79-1015/hendo-contained-ocr.png) [分類見出しの原画像](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-iroha-49-43-79-1015/shou-juuten-sections.jpg)

下學集37項・辞林18項は全公開詳細と匿名検索117件が一致した。最新の公開候補82,637行をv198と照合し、原OCR5,532コマと再撮影参照778件を保持した。 [55項の公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-1018/kagaku37-jirin18.json) [全巻の校訂一覧の集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-1015/summary.json)

### 10:14 JST 下學集・辞林・節用集64項の公開入稿

下學集22・32・39・41・62・68コマの48朱点から、「采女正」「鰹」「蹴鞠」「拈香」「桔梗」「仙翁花」「黛」など37見出しを隔離登録。小字注5箇所は見出し対象から除き、6箇所の字形・境界を保留した。OCR見出し枠が近くにない未確認朱点は556箇所から514箇所に減った。 [原画像入稿](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-kagaku-1006.json) [匿名確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-22-32-39-41-62-68-1006/anonymous-http.json) [全巻の朱点集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-layout/whole-volume-triage-summary-v25.json)

辞林387・448・452・730・741・836コマで「助教」「總苞」「昧爽」「埋葬」「遺風」「闈門」など18項目・20語義を隔離登録。「助教」「遺風」は原本の番号に従って二義ずつ分けた。原画像の前後の欄を広げてOCRの「關門」を「闈門」に訂正し、次項「慰問」と分けた。Dotの全頁照合分とは別集計。 [原画像入稿](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-jirin-387-448-452-730-741-836-1006/approved.json) [匿名確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-jirin-387-448-452-730-741-836-1006/anonymous-http.json)

節用集35・50・57・73コマの保留から「搔餅」「餉」「不斜悦」「嗟」「庫司」「九世戸」「朳」「鍵」「畫賛物」を隔離登録した。「九世戸」は傍訓クセノトを残し、下の「丹後」「天橋」を分けた。既存10,202件を保持し、v198で11,601詳細・匿名検索16件を検証した。未解決477件。 [判定記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-35-50-57-73-100-1007/review.json) [公開照合用](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-35-50-57-73-100-1007/public-input.json) [v198の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-35-50-57-73-100-1007/verify.log)

公開担当へ3辞書の入稿を渡す。言海では最新45項の原OCR86範囲、旧33 ID、匿名検索186件を確認した。 [言海の公開照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-public-closure-1013/verified.json)

### 10:04 JST 公開側の確認

下學集の追加30項を公開側で照合し、独立した135項の全詳細と検索229件を確認した。135項の内訳は下學集80、色葉字類抄38、大日本国語辞典17。言海の先行35項と後続27項は、原OCR89範囲と旧40 IDを確認した。 [下學集30項の公開確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-1003/kagaku30.json) [言海62項の公開確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-public-closure-1003/verified.json)

### 10:03 JST 変更のない全巻校訂一覧の再確認を短縮

原OCR5,532コマを根拠にした校訂一覧4,479コマ分を、Macの常駐確認に対応させた。全件再生成と監視開始後の再確認を各7回交互に測り、中央値は1.29秒から0.64ミリ秒。変更時に古い証明を再利用しないことと、出力の一致を確認した。隔離登録後の検索検証は従来の照合範囲で実行している。 [7回の計測値と出力ハッシュ](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/seven-bottlenecks/watched-queue.json)

### 10:00 JST 7辞書の進捗

公開DBの10:00の集計では、言海の語義付きが35,012／39,409項で残り4,397。下學集が公開1,380見出し、色葉字類抄が736、節用集が7,066。辞林が34,694、大日本国語辞典が110,795、類聚名義抄は32,607／32,607。大日本国語辞典の追加17項・18語義は公開詳細と検索50件を照合した。 [7辞書の照合・登録・保留の集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261228-1000.md) [出典の集計記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-source-proof-20261228-1000.json) [大日本国語辞典17項の公開確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-0930/dain17-1000.json)

### 09:58 JST 下學集30見出しを公開担当へ引き継ぎ

下學集19・50・64・74・75・77コマの36朱点を照合し、「繪師」「鰥寡」「干瓢」「山葵」「庶幾」「大槩」「僻事」「褻晴」「辭退」など30見出しを隔離登録した。小字注3箇所と未確定3箇所の画像範囲も記録した。OCR見出し枠が近くにない未確認朱点は556箇所。言海はさらに67項・旧42 IDを公開側で照合した。 [原画像入稿](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-kagaku-0955.json) [隔離側の匿名確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-19-50-64-74-75-77-0955/anonymous-http.json) [全巻の朱点集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-layout/whole-volume-triage-summary-v24.json) [言海の公開確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-public-closure-0953/verified.json)

### 09:54 JST 大日本国語辞典の17項を公開担当へ引き継ぎ

五巻の19候補から17項・18語義を隔離登録した。「あーち」は原本の一・二の番号で二義に分けた。「掛點」は四巻97コマの中段末「評」と下段冒頭「點をつく。」をつなぎ、戴恩記の用例末と次見出し「典」を確認した。「あいきゃう」の魚偏二字と「けんち」の軒に続く字は保留した。全17項で再実行と匿名検索が一致。 [16項の原画像入稿](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-dain-0946.json) [隔離側の匿名確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-19-282-543-97-340-0946/anonymous-http.json) [掛點の段またぎ原画像](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-19-282-543-97-340-0946/kakuten-continuation.jpg) [掛點の原画像入稿](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-dain-kakuten-0953.json) [掛點の匿名確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-19-282-543-97-340-0946/kakuten-anonymous-http.json) [未確定2項](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-19-282-543-97-340-0946/current-holds.json)

### 09:48 JST 7工程の高速化と公開側の確認

校訂一覧、朱点抽出、登録前検査、匿名検索の7工程を計測した。重複検査で既存の抽出ID索引を使い、隔離側の中央値は大日本国語辞典4.12秒から0.65秒、色葉字類抄3.20秒から0.48秒、下學集3.21秒から0.64秒。匿名検証は下學集50項・色葉字類抄38項の3バッチをまとめ、2.40秒から1.87秒に短縮した。

下學集50項、色葉字類抄38項は公開で全詳細と検索135件が一致。下學集でOCR見出し枠が近くにない未確認朱点は655箇所から590箇所に減った。言海の追加94項では、原OCR122範囲、旧56 ID、検索376件を確認した。 [7工程の計測](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/seven-bottlenecks/verified.json) [88項の公開確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-0930/facsimile88.json) [下學集全巻の集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-layout/whole-volume-triage-summary-v23.json) [言海94項の公開確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-public-closure-0947/verified.json)

### 09:39 JST 下學集50項・色葉字類抄38項の公開引き継ぎ

下學集17・32・34・43・46・49・58・61・63コマの72朱点を照合し、50見出しを隔離登録した。本文中の朱書15箇所を確認し、字形・境界が未確定の7箇所は保留した。「神仙解毒圓」は原本を広げて「毒圓」までと傍訓を確認した。「驚蟄」の大字を登録し、小字「二月節」は次項「春分」の既存OCR枠に触れるため出典範囲の調整待ち。 [朱書と小字の判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-17-32-34-43-46-49-58-61-63-0930/non-headwords.json) [未確定7箇所](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-17-32-34-43-46-49-58-61-63-0930/holds.json)

色葉字類抄の上62・中56・下44コマで「運賃」「散聲」「懺慙」「懺愧」「逐電」「重陽」など38見出しを隔離登録した。下44コマの「座席」の傍訓は「操行」の大字と座標を分けた。中56コマの「諸社」は小字「付」と後続の宇佐宮・宇養宮から分類見出しと確認。字形の保留は2件。 [分類見出しの出典](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/section-review-20261228-0938.json) [字形の保留](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-iroha-62-56-44-0931/holds.json)

以下の3バッチは隔離側の匿名検索と再実行を確認済み。公開担当へ引き継ぐ。

- 下學集49項。 [原画像入稿](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-kagaku-0930.json) [隔離側の匿名確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-17-32-34-43-46-49-58-61-63-0930/anonymous-http.json) [再実行記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-17-32-34-43-46-49-58-61-63-0930/replayed.json)
- 下學集「驚蟄」。 [原画像入稿](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-kagaku-keichitsu-0937.json) [隔離側の匿名確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-17-32-34-43-46-49-58-61-63-0930/keichitsu-anonymous-http.json) [再実行記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-17-32-34-43-46-49-58-61-63-0930/keichitsu-replayed.json)
- 色葉字類抄38項。 [原画像入稿](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-iroha-0931.json) [隔離側の匿名確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-iroha-62-56-44-0931/anonymous-http.json) [再実行記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-iroha-62-56-44-0931/replayed.json)

節用集v197の7項は公開詳細と検索10件がすべて一致。言海の追加66項は原OCR82範囲と旧44 ID、匿名検索251件を確認した。大日本国語辞典の先行分割5組では公開10詳細と履歴が隔離側と一致した。下學集32コマ「鮓」と大日本国語辞典「粒捩」「粒納豆」の分割は公開反映待ち。 [節用集7項の公開確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-0930/setsuyo-v197.json) [言海66項の公開確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-public-closure-0930/verified.json) [分割履歴と公開反映の確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-0930/reconciliations.json)

### 09:27 JST 全辞書の校訂一覧と下學集の残箇所

公開候補82,942行から、隔離DBのv197と既に原画像を照合した項目を反映した4,480コマ分の校訂一覧を作り直した。原OCR5,532コマとの照合は1.35秒。再撮影778範囲は正本コマに結び付けた。下學集の未確認朱点で近傍にOCR見出し枠がないものは698箇所から655箇所に減った。 [校訂一覧の照合記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0926/summary.json) [下學集全巻の集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-layout/whole-volume-triage-summary-v22.json)

### 09:26 JST 節用集v197と公開側の一括照合

節用集の保留40箇所から「糸惜」「届」「驟」「賂」「健兒所」「郷」「泗濱石」の7見出しを隔離登録した。「健兒所」と後の小字を分け、「泗濱石」の石と傍訓「セキ」を前後の原画像で確かめた。既存10,195項目を保持し、匿名検索10件を確認した。未解決は486件。公開担当へ渡す。 [原画像判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-6-21-64-69-boundaries-0916/review.json) [隔離側の確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-http-delta-v197.json) [公開照合入力](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-6-21-64-69-boundaries-0916/public-input.json)

下學集の旧OCR「地震」は11コマの二つの朱点を一項に結合していた。上の「塊（ツチクレ）」に旧IDを引き継ぎ、下の「壤」に新IDを付けた。公開側で両見出しの出典と旧記録の保存を確認した。「地震」の検索は訂正したIDを返さない。先行バッチの同形「鮓」は32・51コマの別出典を再確認し、32コマ分が公開待ち。 [分割と旧記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/classical-reconciliations-ready-0920/clod-soil.json) [塊と壤の公開確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-clod-soil-0912/public-bulk.json) [鮓の出典付き入稿](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/classical-reconciliations-ready-0920/homographs.json)

大日本国語辞典・色葉字類抄・下學集の先行90項目は公開詳細と検索170件が一致。辞林17・下學集42と、大日本国語辞典・色葉字類抄の新旧項目の合計71件は公開詳細と検索159件が一致した。長い原文5語義はAPI上限内の原文で同じ語義IDを検索し、表示は全文・出典まで照合した。別に言海122項目の原OCR153範囲、旧95 IDと検索465件をすべて確認した。 [90項目の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-multi91-0915/public-bulk-90.json) [71項目の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-additions-0922/public-bulk.json) [言海の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-public-closure-0919/verified.json)

### 09:14 JST 辞林17項目と下學集42見出しの隔離登録

辞林446・462・464・469・544・784コマの20候補をCodexが照合。「戰戰」「蟬脫」「尊名」「退行」「擡頭」「台鼎」「洋銀」など17項目・21語義を隔離登録した。「戰戰」第一義の番号はOCRにないため原画像の矩形を保存。「台鼎」の次項「退廷」は同じコマの次段にあることを確認した。3候補は保留。Dotの全頁照合とは別に集計する。 [原画像入稿](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-jirin-446-462-464-469-544-784/approved.json) [隔離側の匿名確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-jirin-446-462-464-469-544-784/anonymous-http.json)

下學集11・12・27・42・56・59コマの48朱点から「河」「溝」「高辻」「押小路」「塔頭」「經營」「油單」「草履」など42見出しを隔離登録した。「草履」の傍訓と隣の「油單」の大字は矩形を分離した。原画像出典、匿名検索、再実行を確認した。未確定5件と11コマの旧OCR「地震」に含まれる「壤」は再照合中。 [原画像入稿](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-kagaku-11-12-27-42-56-59.json) [隔離側の匿名確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-11-12-27-42-56-59/anonymous-http.json)

両バッチを公開担当へ引き継ぐ。先行の色葉字類抄30・下學集37・大日本国語辞典24は09:04の匿名取得で公開反映待ちを確認した。 [先行分の公開有無](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-release-presence-0904/presence.json)

### 09:01 JST 色葉字類抄30見出しの隔離登録と9時の集計

色葉字類抄上19・中12・下80コマで「守護」「上奏」「石清水」「端午」「大漸」「討論」など30見出しと傍訓10件を隔離登録した。「端午」の小字「五月五日」を確認した。「多見」「達者」の傍訓と「討論」の大字の位置を別に測り、誤った重なりを解消した。5箇所は保留。黒点二つの「諸社」は上巻の分類見出しとして記録した。 [原画像入稿](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-iroha-19-12-80.json) [隔離側の匿名確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-iroha-19-12-80/anonymous-http.json) [分類見出しの出典](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/section-review-20261228-0900.json)

言海v196の8語義・旧4 IDと、節用集v195の6見出しを公開側で独立照合した。9時の公開DBでは言海の語義付きが34,636／39,409、節用集が7,059見出し。 [言海の公開検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-624-625-626-peer-0834/public-bulk.json) [節用集の公開検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-5-7-12-78-99-0824/public-bulk.json) [7辞書の9時報告](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261228-0900.md)

### 08:56 JST 色葉字類抄の公開入稿と作業範囲

色葉字類抄中40コマの既存「諸社」と中72コマの隔離登録「諸社」の見出し・出典座標を照合し、異なる原本箇所であることを入稿データに固定した。公開後は両IDの取得と「諸社」の検索を確認する。次はCodexが上19・中12・下80コマを校訂する。 [両見出しの入稿](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/iroha-shosha-ready-0856/payload.json)

### 08:54 JST 大日本国語辞典の24項目を隔離登録

五巻の387・289・532・199・293コマで「鏡入」「見聞覺知」「千重一重」「岐神」「中重」「蛻殼」など24項目・28語義を原画像と照合した。「岐神」と「中重」の二義、「蛻殼」の三義を原本の番号に従って分けた。再実行と匿名の詳細・語義検索が全件一致。次コマに続く例や一部の小字引用は確認待ち。公開担当へ渡す。 [全24項目の原画像入稿](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-dain-387-289-532-199-293.json) [隔離側の匿名確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-387-289-532-199-293/anonymous-http.json)

最新の候補83,193行から、原OCR5,532コマと照合した4,480コマ分の校訂一覧を作り直した。照合は1.25秒。Macの同じ校訂票の再確認は72回ずつ測り、中央値6.28ミリ秒から0.091ミリ秒に短縮した。PNG14枚と候補53件の記録が一致した。 [校訂一覧の集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0848/summary.json) [再確認の計測](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/review-queue-reuse-0845/warm-jsonl.json)

### 08:44 JST 大日本国語辞典の公開入稿、言海の未校訂本文の全件照合

大日本国語辞典「噓話」「左右」「ぺんち」「變調」「邊土」の新ID5件に競合がないことと、旧5件の詳細・検索語形が隔離DBの保存記録と一致することを確認した。出典12箇所の移動記録を含む10項目分を公開担当へ渡す。 [公開入稿](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dain-split-ready-0843/payload.json) [照合証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dain-split-ready-0843/ready.json)

言海の未校訂本文候補1,233件の保存内容と、原OCRの2,040引用を一括照合した。現行の候補1,232件が匿名取得・検索に一致し、1件はすでに語義付きの公開へ移行した。実測0.44秒。 [検証記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-partial-bulk-0842/verified.json)

### 08:41 JST 言海v196の旧OCRを8項目に整理

625〜626コマの「繪・畫」「垣下」「回向」「醉覺」「醉痴」「醉泣」「圓座柿」「遠山」の8語義を隔離登録した。旧OCRの結合3件を、それぞれ原本の2項、3項、2項に分割した。旧4 IDの引用・検索語形を履歴に保持し、既存10,187項目と匿名検索10件を確認した。4候補と、確定しない一部の傍訓・別表記を保留。公開担当へ渡す。 [原画校訂](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-624-625-626-peer-0834/review.json) [旧出典の割り当て](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-624-625-626-peer-0834/old-accounting.json) [隔離差分確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-http-delta-v196.json) [公開照合入力](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-624-625-626-peer-0834/public-input.json)

### 08:39 JST 下學集の重複・出典競合を解消

32コマの「鮓（スシ）」と51コマの同表記・同読をそれぞれの原画像で確認した。57コマの「鐔」と「鍔」は別々の大字・朱点で、どちらも「ツバ」と付訓される。「鮓」「鍔」を隔離DBへ追加し、原画像の引用・検索・再実行を確認した。08:32の35見出しと合わせ37見出しを公開担当に渡す。元の48朱点のうち残る11箇所を保留。全巻の近傍にOCR枠がない未確認分は735箇所から698箇所へ減った。 [入稿](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-kagaku-sushi-tsuba-0833.json) [隔離側の匿名確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-sushi-tsuba-0833/anonymous-http.json) [朱点の集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-layout/whole-volume-triage-summary-v21.json)

### 08:32 JST 節用集v195と下學集の隔離登録、言海v194の公開確認

節用集5・7・12・78・99コマの56候補から「鰯」「棘」「忝辱」「周章」「觱篥」「飯屑」の6見出しと傍訓5件を隔離登録した。「布」は「一端」の小字の用例。ほかの割注と合わせ9箇所を見出し候補から除いた。41箇所は保留。全計画の未解決は493候補。既存10,181項目の保持と匿名検索11件を確認した。公開担当へ渡す。 [原画像の判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-5-7-12-78-99-0824/review.json) [隔離確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-http-delta-v195.json) [公開照合入力](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-5-7-12-78-99-0824/public-input.json)

下學集20・32・34・57・68・73コマの朱点48箇所から「兄妐」「娠」「海鼠」「鞘」「釿」「樺」「牛粉」「一升」など35見出しを隔離登録した。出典付き匿名詳細と検索を全件確認した。13箇所は保留。公開担当へ渡す。 [原画像の入稿](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-kagaku-20-32-34-57-68-73.json) [隔離側の匿名確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-20-32-34-57-68-73/anonymous-http.json) [保留箇所](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-20-32-34-57-68-73/holds.json)

言海v194の12語義が公開され、匿名検索19件、旧8 IDの詳細・出典・検索語形を確認した。公開の語義付き項目は34,553／39,409。 [公開検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-624-625-626-literal-0813/public-bulk.json) [旧IDと出典](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-624-625-626-literal-0813/public-archives.json)

### 08:25 JST 原画像をまとめて校訂中

Codexは節用集5・7・12・78・99コマの残候補56件と、下學集20・32・34・57・68・73コマの朱点48箇所を担当する。原画像の切り出しと元座標を固定した。辞林のコマ順照合はDotの担当。

### 08:22 JST 言海の未校訂データを一括検証

言海の索引とOCRを突き合わせた4,865件を出典付きで照合した。本文候補167件は418原OCR範囲を含めて匿名取得・検索に一致。照合は実測0.48秒。見出しの機械照合と未校訂本文の件数は、語義付き公開の集計から分けた。 [全件の照合結果](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-alignment-0821/verified.json)

### 08:21 JST 言海v194の隔離登録、辞林と大日本国語辞典の公開確認

言海624〜626コマの20候補を照合し、「井戸堀」「院御所」「居村」「敬」「禮」「餌取」「烏帽子」「援兵」など12項目・12語義を隔離登録した。旧OCRの「恭敬」は副詞「禮」の欄に属することを確認し、「敬」と分けた。旧8 IDの引用・検索語形を保ち、既存10,169項目の保持と匿名検索19件を確認した。8候補は保留。公開担当へ渡す。 [原画校訂](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-624-625-626-literal-0813/review.json) [旧IDの出典](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-624-625-626-literal-0813/old-accounting.json) [隔離差分確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-http-delta-v194.json) [公開照合入力](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-624-625-626-literal-0813/public-input.json)

辞林15項目・17語義と大日本国語辞典17項目・17語義を公開済み。匿名検索は辞林47件、大日本国語辞典51件が全件一致した。第四巻40コマの「粒捩」「粒納豆」は新ID2件の空きと既存「つぶねぐさ」「踝」の詳細・検索語形を再確認した。4項目をまとめて照合できる履歴付き入稿を公開担当に共有する。 [辞林の公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-jirin-359-414-438-443-727/public-bulk.json) [大日本国語辞典の公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-389-80-248-344-286/public-bulk.json) [第四巻40コマの照合と入稿データ](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dain-grain-ready-0819/payload.json)

言海の未校訂索引に出典が一致する840範囲を公開候補一覧の再掲から除いた。匿名DBの同一スナップショットで、対応索引・原OCR引用を全件確認し、残る83,264行の内容が一致した。 [出力の差分検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-anchor-export-0812/verified.json)

### 08:11 JST 辞林と大日本国語辞典の隔離登録、色葉字類抄の公開確認

辞林359・414・438・443・727コマの19候補から「城下」「上皇」「邃宇」「切切」「薦擧」「編纂」など15項目・17語義を隔離登録した。「城下」「切切」は原本の番号に従い二義を分けた。「邊處」ではOCRから漏れた折り返し「かたゐなか。」を原画像の座標で保持した。4箇所は保留。コマ順の照合とは別の範囲で、公開担当に引き継ぐ。 [原画判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-jirin-359-414-438-443-727/approved.json) [隔離側の匿名確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-jirin-359-414-438-443-727/anonymous-http.json)

大日本国語辞典1巻389・2巻80・3巻248・4巻344・5巻286コマでは「篝屋武士」「佳期」「玉消」「衰亡」「廢娼」「若事」「藻鹽衣」など17項目・17語義を隔離登録した。同じ「若事」の「もしのこと」と「もしものこと」は別の出典範囲で登録した。3箇所は保留。 [原画判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-dain-389-80-248-344-286.json) [隔離側の匿名確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-389-80-248-344-286/anonymous-http.json)

色葉字類抄の上89・中81・下107コマの33見出しは公開済み。傍訓と出典付き詳細、匿名検索45件がすべて一致した。 [公開照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-iroha-89-81-107/public-bulk.json)

### 08:00 JST 7辞書の進捗

公開DBの08:00 JST集計を保存した。言海は語義付き34,541／39,409項目、節用集は公開7,053見出しで未解決508候補。下學集は43見出しの追加公開を確認し、累計1,251見出し。色葉字類抄の新33見出しは隔離検証済み、08:00時点で公開待ち。 [7辞書の集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261228-0800.md) [集計の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-source-proof-20261228-0800.json)

辞林でコマのみ判明していた997範囲を原OCRの位置1,226箇所と照合した。一意の候補に388範囲を結び、609範囲は原画確認に残した。コマ順の照合済み数や公開見出し数には加えていない。 [原OCR位置の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/jirin-geometry-0800/verified.json)

### 07:59 JST 大日本国語辞典の出典位置を一括確認

大日本国語辞典5巻でコマのみ判明していた旧3,870範囲を、原OCRの位置7,746箇所と照合した。2,078範囲は一意の未校訂見出し候補と対応し、1,792範囲は候補位置付きで原画確認に残した。公開DBから読み取り全件一致。 [位置・出典の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dainihon-geometry-0759/verified.json)

### 07:58 JST 色葉字類抄の隔離登録と節用集v193の公開

色葉字類抄の上89・中81・下107コマで「歲暮」「宣命」「阡陌」「清廉」「華嚴」「惠澤」「紙錢」「蚊遣火」など33見出し・傍訓12件・割注2件を隔離登録した。下107コマの「清廉」の傍訓と「精誠」の見出しは座標で分け、匿名の出典付き詳細を全件確認した。未確定の3項目を保留。公開担当へ引き継ぐ。 [原画校訂](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-iroha-89-81-107.json) [隔離側の匿名確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-iroha-89-81-107/anonymous-http.json) [保留](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-iroha-89-81-107/holds.json)

節用集v193の10見出しは全件公開済み。出典・傍訓と匿名検索13件が一致し、公開見出しは7,053件。取得済み5,532コマの作業一覧を古典籍の重複解消とv193を反映して更新した。 [公開照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-35-42-45-47-93-0744/public-bulk.json) [最新の作業一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0753/summary.json)

### 07:53 JST 節用集v193の隔離登録と公開検証

節用集35・42・45・47・93コマの45箇所から「鏃」「畋」「慥」「遜職」「薏苡」「邊」「助老」など10見出し・傍訓3件を隔離登録した。原画で確認した小字注2箇所は対象外。33箇所を保留し、全7,752候補の未解決は508件。既存10,159項目を保持し匿名検索13件を確認した。公開担当へ引き継ぐ。 [原画校訂](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-35-42-45-47-93-0744/review.json) [隔離確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-http-delta-v193.json) [公開照合入力](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-35-42-45-47-93-0744/public-input.json)

言海v192の17項目と下學集43見出しは公開済み。言海の匿名検索67件と旧16 IDの履歴・転送、下學集の傍訓を含む匿名検索66件を確認した。語義付き言海34,541／39,409項目。 [言海の公開照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-605-612-614-literal-0737/public-bulk.json) [下學集の公開照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-40-46-49-64-74-75/public-bulk.json)

古典籍の未校訂候補に結び直した6,679範囲は、旧範囲・原OCRと対応見出しが全件一致した。候補一覧の出力を修正し、同じ公開DBの匿名スナップショットの93,277行から再掲6,679行だけを除き、残る86,598行の内容が一致した。リンク追加前のDB構成でも出力できる。 [匿名で検証した行数と出典](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/classical-region-export-0747/verified.json)

### 07:46 JST 言海v192の隔離登録と節用集の作業範囲

言海605・612・614コマの24候補をMacとCloudで照合。「夜深」「讀切」「讀人」「兩面」「利益」「靈驗」「玲瓏」など17項目・17語義を隔離登録した。「累累」と「類例」の旧OCRを分け、旧16 IDの引用・全文・検索語形を維持した。隔離で既存10,142項目の保持と匿名検索27件を確認し、7候補を保留。公開担当へ引き継ぐ。 [原画判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-605-612-614-literal-0737/review.json) [出典と旧ID](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-605-612-614-literal-0737/old-accounting.json) [差分検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-http-delta-v192.json) [公開照合入力](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-605-612-614-literal-0737/public-input.json)

節用集35・42・45・47・93コマの未確定朱点45箇所をMacとCloudで原画照合中。 [対象の朱点](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-35-42-45-47-93-0744/source-targets.json)

### 07:43 JST 下學集の隔離登録と言海v191の公開確認

下學集40・46・49・64・74・75コマの朱点48箇所をMacとCloudで照合。「諺」「療養」「水引」「木耳」「草創」「不覺」など43見出し・傍訓23件を隔離登録した。全詳細と匿名検索を確認し、4箇所を保留、裏写り1箇所を対象外とした。77コマの一括分類に反映し、付近にOCR見出し枠がない朱点は735箇所。公開担当へ引き継ぐ。 [43見出しの原画校訂](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-kagaku-40-46-49-64-74-75.json) [隔離側の匿名検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-40-46-49-64-74-75/anonymous-http.json) [朱点の分類](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-layout/whole-volume-triage-summary-v20.json)

言海v191の12項目は公開済み。全詳細と匿名検索52件が一致し、旧6 IDの転送・全文・出典・検索語形を確認した。語義付き公開は34,524／39,409項目。 [公開照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-615-616-623-peer-0728/public-bulk.json) [旧6 IDの履歴確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-615-616-623-peer-0728/public-legacy-redirects.json)

### 07:36 JST 公開候補の作業一覧を更新

最新の匿名公開候補と取得済み5,532コマから4,482コマ分の作業一覧を生成し、言海v191と色葉字類抄の隔離校訂を反映した。再撮影の既出範囲61件は新候補IDと照合し、辞林159コマの1件は160コマにまたがる出典があるため作業一覧に残した。言海の優先一覧から照合・登録済み29候補を除き、出典付き359候補のうち605・612・614コマの24候補を次の原画照合に選んだ。 [最新作業一覧の集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0734/summary.json) [辞林の再撮影と改ページ](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0734/rescan159-live.jsonl) [言海の次の照合範囲](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-verified-draft-priority-0734/next-cohort.json)

### 07:34 JST 言海v191の分割登録とv190の公開確認

原画像で隣接項目を切り分け、言海615・616・623コマの旧OCR6件を「聊爾・料峭」「料理茶屋・料理屋」「連木・聯句」「樓閣・籠居」「堰・藺」「居職・居竦」の12項目・12語義として隔離登録した。旧6 IDの引用と検索語形を維持し、追加12項目の詳細と匿名検索19件を確認。本文や引用の文字を確定しきれない5項目を保留した。 [出典付き校訂](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-615-616-623-peer-0728/review.json) [旧6件との対応](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-615-616-623-peer-0728/old-accounting.json) [差分検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-http-delta-v191.json) [公開照合入力](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-615-616-623-peer-0728/public-input.json) [保留](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-615-616-623-peer-0728/hold.json)

言海v190の23項目は公開済み。出典付き詳細、匿名検索93件、旧20 IDの転送・全文・出典・検索語形が全件一致。語義付き公開は34,512／39,409項目。 [公開照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-615-616-623-literal-0719/public-bulk.json) [旧20 IDの履歴確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-615-616-623-literal-0719/public-legacy-redirects.json)

大日本国語辞典の追加359本文候補を前回分と合わせ、未校訂本文4,789件と出典23,574範囲を匿名公開応答で照合。実測0.26秒、全件一致。 [重複のない4,789件の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dainihon-residual3-body-public-0733/verified.json)

### 07:28 JST 言海v190を隔離登録し、v189の公開を確認

言海615・616・623コマの23項目・23語義を隔離登録した。「烈火」「連體言」「連用言」「樓門」「威權」「遺族」などの原文と境界を確認。「緯線」と「遺族」を旧OCRの1項目から分け、旧20 IDの全文・出典・検索語形を履歴に保持した。再実行で既存10,107項目と差分23項目の詳細、匿名検索38件を確認した。公開担当へ引き継ぐ。 [原画校訂](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-615-616-623-literal-0719/review.json) [旧IDと出典の対応](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-615-616-623-literal-0719/old-accounting.json) [隔離差分検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-http-delta-v190.json) [公開照合入力](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-615-616-623-literal-0719/public-input.json)

旧OCRに隣の見出しが混在した8件と、和名抄の引用に未確定文字がある1件を保留した。相手の「聊爾」「料理屋」「連木」「籠居」「弄」「陸」「藺」「居竦」と引用の原画を切り出し、再照合中。 [保留と旧・相手ID](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-615-616-623-literal-0719/hold.json) [続きの原画票](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-615-616-623-peer-0728/packet.json)

言海v189は30項目・30語義の公開を確認した。詳細・匿名検索110件が全件一致し、旧27 IDの転送、全文・出典・検索語形も確認した。言海の語義付き公開は34,489／39,409項目。 [公開照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-72-95-referrals-0703/public-bulk.json) [旧IDの履歴確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-72-95-referrals-0703/public-legacy-redirects.json)

### 07:22 JST 色葉字類抄の公開と大日本国語辞典の未校訂本文を検証

色葉字類抄は上64・中72・下81コマの31見出しについて、出典付き詳細と匿名検索45件が一致した。中72コマ「諸社」は公開時の同字チェックで保留。既存の中40コマの詳細SHAと公開IDを照合し、中72コマの別ID・別キャンバス・別原OCR範囲を確定した。公開担当は中40コマの固定詳細を検証し、確認済みの1組だけを同字判定の例外として扱える。 [31件の公開照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-iroha-64-72-81/public-bulk.json) [諸社の公開側の比較](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-iroha-64-72-81/shosha-public-proof.json)

大日本国語辞典5巻の新しい未校訂本文4,430件は、出典21,809範囲を含め匿名公開応答と0.25秒で全件一致した。うち4,385件は原文の部分抜粋、45件は境界推定。残り63候補は本文を保留。 [全件の公開照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dainihon-residual2-body-public-0718/verified.json)

言海615・616・623コマの32候補をMacとCloudで一括照合し、隔離登録に向けて出典と重複を検証中。 [対象と原画の固定記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-615-616-623-literal-0719/source-proof.json)

### 07:14 JST 節用集v188の公開確認

節用集25見出しは公開済み。全詳細と出典が隔離DBに一致し、傍訓を含む匿名検索33件を確認した。公開見出しは7,043件。 [公開照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-188/public-bulk.json)

### 07:13 JST 高速化された本文候補の照合

言海の未校訂校訂案4,922件とOCR本文候補1,712件は、索引IDの重なり1,710件を除くと4,924件。本文が一致し、出典のSHAと索引情報で結び付く388候補を0.23秒で抽出した。句点まである352候補を先に原画像の境界と照合する。 [優先候補集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-verified-draft-priority-0712/summary.json)

辞林では新しい一括分割で得た未校訂本文2,244件を、出典8,913範囲付きで公開DBの匿名応答と取り直した。全件一致、実測0.13秒。 [辞林の公開照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/jirin-residual2-body-public-0711/verified.json)

### 07:11 JST 言海の参照項30件を一括で隔離登録

既存の原画像台帳を再利用し、言海72・78・80〜84・92・93・95コマの参照項32件を絞り込んだ。MacとCloudで見出しと原文を照合し、「あかまる」「あはおこし」「あをあかざ」「あをあづき」「いがむ」など30項目・30語義をv189へ一括登録した。旧OCR27件の全文・出典・検索語形は履歴に保存し、混在していた2組を分けた。既存10,077項目を保持し、匿名検索33件を差分検証した。索引の読みと原画像の対応が残る2候補を保留。 [原画像判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-72-95-referrals-0703/review.json) [差分検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-http-delta-v189.json) [旧27IDの出典対応](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-72-95-referrals-0703/old-accounting.json)

言海の未校訂校訂案・参照記録は4,922件の全詳細とID検索を一括照合した。実測0.92秒、出典付きデータは全件一致。 [公開照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-draft-public-0655/verified-phase2.json)

### 07:02 JST 節用集・色葉字類抄の隔離登録と07時の公開集計

節用集10・11・17・82コマの旧保留53箇所を原画像で再照合した。「齶」「拔齒」「屏重門」「香折敷」「粧粉」など25見出しと傍訓8件を隔離登録し、原本の説明中の朱点1箇所を対象外とした。字形や境界が未確定の27箇所を保留。既存10,052項目の保持と匿名検索33件を確認し、未解決は520／7,752候補。 [原画像と判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-188/review.json) [隔離検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-http-delta-v188.json)

色葉字類抄の上64・中72・下81コマで「順孫」「衆望」「鐘愛」「沈詳」「恬憘」「誓事」など32見出しと傍訓14件を隔離登録した。「諸社」は中40コマの既存項目と中72コマの判読を別々の原画座標で登録した。未確定の4箇所は保留。 [原画判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-iroha-64-72-81.json) [隔離検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-iroha-64-72-81/anonymous-http.json)

辞林47項目・51語義の公開先で、出典付き詳細と匿名検索145件が全件一致した。公開登録SQLは実測1.16秒、独立の公開照合は0.81秒。 [公開照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-jirin-428-452-564-631-716-799/public-bulk.json) [本番登録の計測](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/dot-jirin-428-452-564-631-716-799-promotion-20261228.json)

07:00 JSTの公開DB集計は、言海の語義付き34,459／39,409項目、辞林34,662見出し、節用集7,018見出し。言海の未校訂の校訂案・参照記録は4,922件。先行公開4,920件の出典付き詳細とID検索を匿名権限で独立に照合し、実測0.50秒で全件一致した。 [07時の7辞書進捗](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261228-0700.md) [未校訂データの公開照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-draft-public-0655/verified.json)

### 06:49 JST 言海v187の公開確認

言海v187の5項目・6語義はすべて公開された。匿名検索25件、旧3IDの転送、旧全文・出典・検索語形の履歴保存を公開DBで確認した。語義付きの公開項目は34,459／39,409で、残り4,950項目。 [公開照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-original-holds-0634/public-all.json) [旧IDの公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-original-holds-0634/public-legacy-redirects.json)

取得済み5,532コマから、言海v187、辞林47候補、大日本国語辞典の最新照合を反映した作業一覧を1.50秒で生成した。再撮影参照783件を保持している。 [作業一覧の集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0650/summary.json)

### 06:48 JST 辞林47項目の隔離登録

辞林428・452・564・631・716・799コマの選定47候補を原画像で照合し、「聲門」「正理」「宗族」「騰貴」「洞窟」「豫期」「沃野」など47項目・51語義を隔離登録した。「藪澤」「肺腑」「背面」「文勳」は活字の番号で二義ずつに分けた。見出し、本文と次の大字の境界、出典、匿名検索を確認した。担当はCodexの個別照合で、全頁照合の集計は別の記録で管理する。 [原画像判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-jirin-428-452-564-631-716-799/approved.json) [隔離検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-jirin-428-452-564-631-716-799/anonymous-http.json)

### 06:42 JST 言海v187の校訂と追加55項目の公開確認

言海の原画で「黑鳥」「凝海藻」「自然粒」「長間笋」「ズウフル」を照合し、5項目・6語義を隔離登録した。「黑鳥」は二義、「凝海藻」は二欄に分かれた「こころぶと」を確認。「自然粒」「長間笋」は原本表記を検索語形に加えた。旧OCR3 IDの全文・出典・検索語形を履歴に保持し、5件の匿名詳細と10件の検索を確認した。旧校訂保留33件のうち28件が残る。 [原画像と校訂](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-original-holds-0634/review.json) [匿名検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-http-delta-v187.json) [旧項目の保存証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-original-holds-0634/old-accounting.json)

大日本国語辞典33項目・34語義と節用集v186の22見出しは公開済み。全55項目の詳細と出典は隔離DBと一致し、匿名検索126件を確認した。節用集の公開見出しは7,018件。 [大日本国語辞典の公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-151-256-228-276-74/public-bulk.json) [節用集の公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-186/public-bulk.json)

Dotは公開登録時の重複検査を全表走査から索引検索に変更した。未登録7キーの実測は36.165秒から0.211ミリ秒になり、前後の判定は一致した。キャッシュ条件が異なるため、比較には全表走査の解消と読取ブロック数も記録した。この変更を使った大日本国語辞典33件の本番登録SQLは実測3.871秒。 [重複検査の実測](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/dot-batch-duplicate-guard-profile-20261228.json)

### 06:34 JST 大日本国語辞典33項目・節用集v186の隔離登録

大日本国語辞典の1巻151、2巻256、3巻228、4巻276、5巻74コマで「血清」「潔清」「闕所物奉行」「二十五條袈裟」「二十四輩詣」「一等運轉士」など33項目・34語義を隔離登録した。「潔清」は右隣の既存「結制」と読みが同じなので原画座標で分けた。「すっぺり」の二義は原本の番号で分けた。全件の照合と匿名検索を確認し、公開担当に共有する。 [原画判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-dain-151-256-228-276-74.json) [匿名検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-151-256-228-276-74/anonymous-http.json)

節用集19・26・38・39・48・54・65・68・70・75・79・87コマの朱点42箇所を照合し、「小忌浦」「靠」「菟絲子」「堯舜」「橛」「不法懈怠」「徹所」など22見出し、傍訓10件を隔離登録した。注記の朱点3箇所を対象外とし、字形や境界が未確定の17箇所を保留。既存10,025項目の保持と匿名検索32件を確認し、未解決は546／7,752候補。 [原画判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-186/review.json) [匿名検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-http-delta-v186.json) [保留](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-186/holds.json)

大日本国語辞典164・195コマの分離7項目・7語義は公開済み。全詳細と21件の匿名検索に加え、移動元5項目の詳細・検索文書・検索語形を隔離DBの変更後と照合した。 [新7項目の公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-164-174-181-195-241-470/inyo-combined-public.json) [旧5項目の公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-164-174-181-195-241-470/inyo-combined-public-old.json)

次の言海作業はCodexが214・220・258・294・303・304・308・314・326・333コマの旧校訂保留を原画像で追照合する。索引位置の近い別項と曖昧な字形を分けて記録する。

### 06:23 JST 大日本国語辞典195コマの誤配分離と三辞書の公開確認

大日本国語辞典195コマの中段で「飮用」「引用書」「飮用水」「引用法」を原画像で確認し、4項目・4語義を隔離登録した。「陰陽師」「いんやうだう」「引喩」に誤配された原OCR出典23箇所を、新しい項目への帰属を確認して移した。旧3IDと検索語形を保持し、変更前後を履歴に保存した。先の「射遺射手」「伊一番」「陰陽石」の分離と合わせると、新7項目・旧5IDの二段階処理になる。旧5IDは公開DBの変更前、隔離DBの変更後と全件一致する。公開反映用に両トランザクションの順序と証跡を共有した。 [4項目の原画判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/review-dain-195-lower.json) [隔離検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-164-174-181-195-241-470/inyo-anonymous-http.json) [2回の分離をつなぐ検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-164-174-181-195-241-470/inyo-combined-readiness.json)

節用集v185の26件、色葉字類抄の32件、下學集の42件は公開済み。全100項目の詳細と出典は隔離DBと一致し、匿名検索162件を確認した。節用集の公開見出しは6,996件。 [節用集の公開照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-185/public-bulk.json) [色葉字類抄の公開照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-iroha-82-82-108/public-bulk.json) [下學集の公開照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-32-34-53-57-58-63/public-bulk.json)

言海の未校訂OCR本文は第5回の公開分まで含め、匿名検索と出典付き詳細1,712件を確認した。出典3,957範囲を含む照合は0.28秒。語義付き公開項目は34,454件。 [第5回までの公開照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-excerpts-public-0612/verified-phase5.json)

### 06:15 JST 下學集42項目の隔離登録と言海の未校訂本文の公開照合

下學集32・34・53・57・58・63コマの朱点48箇所を原画像で照合。「鮲」「烏賊」「王餘魚」「寸白」「胸板」「鞦」「菖蒲」など42見出しを隔離登録した。「痔」の本文「尻之病」は二つの原画座標付きで登録し、語義検索も確認した。語形と帰属が未確定の6箇所は保留。隔離登録済みの見出しを反映し、77コマの朱点集計でOCR見出し枠に結び付かない箇所は779。 [原画像と判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-kagaku-32-34-53-57-58-63.json) [隔離検索の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-32-34-53-57-58-63/anonymous-http.json) [最新の朱点集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-layout/whole-volume-triage-summary-v19.json)

Dotが言海の未校訂OCR本文候補を二度に分けて公開した。匿名権限で1,175件の詳細と本文・出典2,504範囲の一致、ID検索をまとめて確認した。検証は実測0.35秒。語義付き公開項目は34,454／39,409で、校訂済み語義の残りは4,955項目。 [公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-excerpts-public-0612/verified-phase2.json) [追加公開の記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/dot-genkai-machine-body-excerpts-phase2-20261228.json)

作業一覧は取得済み5,532コマから1.22秒で再生成した。節用集v185と色葉字類抄32件、大日本国語辞典37件の照合済み判定を反映し、再撮影の出典参照783件を維持した。 [作業一覧の集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0615/summary.json)

### 06:11 JST 節用集v185・色葉字類抄の隔離登録

節用集3・4・41・50・52・53・56・59・60・62・67コマの朱点70箇所を照合。「蔑如」「葎」「裡」「鎖」「養育」「役夫工米」など26見出しと傍訓14件を隔離登録した。説明中の朱点3箇所を対象外とし、41箇所は保留。既存9,999項目の保持と匿名検索40件を確認した。未解決は571／7,752候補。 [原画判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-185/review.json) [隔離検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-http-delta-v185.json) [保留の一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-185/holds.json)

色葉字類抄の上82・中82・下108コマで「恐惶」「官途」「聟公」「蟬冕」「防己」など32見出しと傍訓18件、割注2件を隔離登録し、匿名検索と出典を確認した。隣り合う「專一・淸潔」「防己・辛菜」の座標は原画像で切り分けた。未確定の大字4箇所は保留。両辞書の公開反映を担当に共有する。 [原画像と判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-iroha-82-82-108.json) [匿名検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-iroha-82-82-108/anonymous-http.json) [保留の一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-iroha-82-82-108/holds.json)

06:00 JSTに公開DBから7辞書を集計した。言海は語義付き34,454／39,409項目、節用集は公開6,970見出しで未解決600候補。辞林は全頁照合8,080〜8,209／31,934候補。別に原画像を個別照合した49項目は、今回の公開49件として記録した。 [06:00の7辞書進捗](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261228-0600.md) [集計の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-source-proof-20261228-0600.json)

### 05:58 JST 大日本国語辞典32項目の公開確認

公開された32項目の詳細と出典は隔離DBと全件一致し、見出し・読み・語義の匿名検索89件も確認した。一括照合は実測0.66秒。「噓話」は公開反映待ち。 [公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-104-212-268-105-501-103/public-bulk.json)

### 05:55 JST 節用集v184公開確認と大日本国語辞典の隔離登録

節用集v184の27見出しは公開済み。傍訓16件を含む全詳細・出典と匿名検索43件を確認した。公開見出しは6,970件。 [節用集の公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-184/public-bulk.json)

大日本国語辞典1巻104・212・268コマ、2巻105コマ、4巻501コマ、5巻103コマの37候補を照合した。「支鄕」「肱板」「X輻射線」「緊束」「薄寒」など32項目・33語義を隔離登録し、再実行と匿名検索を確認。続いて「噓話」は、右列の品詞「名」と左列「鷽姫」の品詞を座標で分け、既存項目を保持して隔離登録した。「左右」「ぺんち」「變調」「邊土」は、旧5IDの詳細と検索語形を履歴に保存し、誤配された出典12箇所を新4項目へ移して隔離検証した。この6コマの37候補は37項目・42語義を隔離登録済みで、公開確認は32項目。 [四項目と旧IDの検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-104-212-268-105-501-103/split-replayed.json) [匿名検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-104-212-268-105-501-103/split-anonymous-http.json) [噓話の登録検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-104-212-268-105-501-103/usobanashi-anonymous-http.json) [既存引用の範囲](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-104-212-268-105-501-103/overlap-0556.json) [原画の判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-dain-104-212-268-105-501-103.json) [隔離検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-104-212-268-105-501-103/anonymous-http.json) [重複する引用](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-104-212-268-105-501-103/held-existing.json)

### 05:48 JST 辞林・色葉字類抄の公開確認と節用集v184

辞林49項目・52語義は公開済みで、匿名権限の検索150件と全詳細の一致を確認した。色葉字類抄34見出し、傍訓17件、割注4件も公開され、詳細・出典と51件の検索を再照合した。 [辞林の公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-jirin-444-641-718-771-772-807/public-bulk.json) [色葉字類抄の公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-iroha-45-109-11/public-bulk.json)

節用集36・37・49・55・57・63・66コマの62箇所を照合し、「打給」「鞍馬」「楩楠」「蛣蜣」「澆季」など27見出しと傍訓16件を隔離登録した。小字や仮名列など8箇所を除外し、27箇所を保留した。既存9,972項目の保持と匿名検索43件を確認。節用集の未解決は600／7,752候補。 [原画照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-184/review.json) [検証結果](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-http-delta-v184.json)

### 05:42 JST 作業一覧の更新と既存引用の確認

固定した全5,532コマから作業一覧を再生成した。前回の一覧と比べ、大日本国語辞典45件、色葉字類抄70件、辞林49件を照合待ちから除いた。辞林の再撮影751件と言海の32件は原本参照として保持した。 [作業一覧の再生成結果](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0541/summary.json)

大日本国語辞典「射遺射手」「伊一番」「陰陽石」の分割は、公開側の旧3IDの詳細・引用・検索語形が隔離履歴の変更前と完全に一致することを確認した。新3項目は隔離DBで確認済み。 [旧IDの公開側照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-164-174-181-195-241-470/split-public-readiness-0540.json)

節用集36・37・49・55・57・63・66コマの朱点62箇所の原画を照合した。 [原画像の切り出しと座標](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-184/packet.json)

### 05:39 JST 辞林49項目の隔離登録

辞林444・641・718・771・772・807コマで「前言」「先刻」「幕府」「白燐」「明鑑」「落第」など49項目・52語義を隔離登録した。「白粉」「奮發」「命數」は、活字の番号と座標を添えて二義ずつに分けた。対象は印刷欄を個別に確認した49件で、辞林の全頁照合の件数には加えない。既存項目との競合は0件。見出し・読み・全語義の匿名検索と再実行の一致を確認し、公開担当へ共有した。 [原画像と判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-jirin-444-641-718-771-772-807/approved.json) [隔離検索の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-jirin-444-641-718-771-772-807/anonymous-http.json)

色葉字類抄の上45・中109・下11コマの36候補を照合し、「分配」「鋪設」「本懷」「扈從」など34見出し、傍訓17件、割注4件を隔離登録した。大字の未確定2件は保留。全見出しと確認できた傍訓を匿名検索で検証し、公開担当に共有した。 [原画像の判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-iroha-45-109-11.json) [匿名検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-iroha-45-109-11/anonymous-http.json) [2件の保留](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-iroha-45-109-11/holds.json) [候補と出典座標](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-iroha-45-109-11/packet.json)

### 05:30 JST 節用集の公開確認と辞林の照合

節用集v183の24見出し・傍訓17件は公開済み。公開DBの詳細と出典は全件一致し、匿名検索41件を確認した。節用集の公開は6,943見出し。色葉字類抄は上・中・下3冊から6項目を抽出し、公開HTTP経由でも詳細・出典と見出し・傍訓の検索を確認した。 [節用集の公開照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-183/public-bulk.json) [色葉字類抄の公開HTTP照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-iroha-63-83-21/public-http-sample.json)

公開DBの一括照合は scripts.verify_published_search で再実行できる。匿名権限の詳細照合と検索ページ送りを含み、既存の隔離検証のJSONを入力に使う。別バッチ65項目・153検索の実測は1.65秒。意図的に原文を変えた期待値は拒否された。 [計測と一致したID](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-bulk-65-tool.json)

辞林444・641・718・771・772・807コマの優先候補49件の原画像をMacとCloudで照合した。 [原画像と候補の座標](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-jirin-444-641-718-771-772-807/targeted-packet.json)

### 05:28 JST 色葉字類抄の公開確認

色葉字類抄の上63・中83・下21コマの36見出し、傍訓18件、割注6件を公開した。詳細と出典は全36項目で隔離DBと一致し、匿名権限で54の検索語形を確認した。 [公開照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-iroha-63-83-21/public-bulk.json)

### 05:26 JST 色葉字類抄の隔離登録と石薄荷の公開確認

色葉字類抄の上63・中83・下21コマから「懷中」「轉蓬」「貞絜」「柱石」「中垸」など36見出しを隔離登録した。傍訓18件と「布名」「螢名」「父母ト」など割注6件は、それぞれ原画像の位置を添えた。全見出しと登録した読みの匿名検索を確認した。 [校訂結果と原画像座標](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-iroha-63-83-21.json) [隔離DBの匿名検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-iroha-63-83-21/anonymous-http.json)

大日本国語辞典「石薄荷」を公開し、174・175コマの原典、語義本文、「淡紅紫色」と別称「こはくか」の匿名検索を独立に確認した。既存引用を整理した残り3項目は公開反映待ち。 [公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-164-174-181-195-241-470/ishihakke-public.json)

節用集18・27・40・58・69・74コマの朱点59箇所を照合した。「小野道風」「隱岐院」「擔桶」「鵰」「鐵枴仙人」など24見出しと傍訓17件をv183に隔離登録し、既存9,948項目の保持と41件の匿名検索を確認。未解決は635／7,752候補。 [判定記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-183/review.json) [隔離検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-http-delta-v183.json) [原画像と候補の座標](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-183/packet.json)

### 05:16 JST 公開検索の独立確認

同じ70項目の詳細と173件の検索を公開DBの匿名権限で一括照合した。逐次HTTP63.28秒、一括SQLは3回の中央値1.26秒。100件目より後ろに出る語義もページを進めて確認した。 [照合の計測](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-bulk-verification-0516/summary.json)

大日本国語辞典41項目・43語義と節用集v182の29見出しは公開済み。公開先の詳細と原典は隔離DBと70／70項目で一致し、見出し・読み・語義の検索を計173件確認した。節用集の公開は6,919見出し。大日本国語辞典の追加4項目は隔離検証済み。 [大日本国語辞典の公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-dain41-164-174-181-195-241-470.json) [節用集の公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-setsuyo182.json)

色葉字類抄の上63・中83・下21コマの36候補をMacとCloudで照合した。 [原画像の切り出しと座標](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-iroha-63-83-21/packet.json)

### 05:11 JST 大日本国語辞典・節用集の隔離登録

大日本国語辞典の「敎書」「矯奪」「命綱」「妹脊盃」など41項目・43語義を隔離登録し、詳細・出典・匿名検索の一致を確認した。「敎書」と「いはれぬ」は、原本の番号に従って二義を登録した。既存引用と重なった「射遺射手」「伊一番」「陰陽石」の3項目・3語義も、旧3IDの全文・引用・検索語形を履歴に保存してから隔離登録した。原画で帰属を確かめた6箇所を新項目へ移し、旧IDと新IDの匿名検索を確認した。「石薄荷」は174コマの「淡」と175コマの「紅紫色」をつなぎ、別称「こはくか」「じやかうさう」「ひやくりかう」までを両コマの座標付きで隔離登録した。6コマの当初45候補は45項目・47語義の隔離登録を完了。 [石薄荷の原文と検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-164-174-181-195-241-470/ishihakke-anonymous-http.json) [旧項目の追跡と再検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-164-174-181-195-241-470/split-replayed.json) [新3項目の匿名検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-164-174-181-195-241-470/split-anonymous-http.json) [匿名検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-164-174-181-195-241-470/anonymous-http.json) [既存引用と重なる3項目](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-164-174-181-195-241-470/held-existing.json)

節用集46・47・61・71・72・73コマで未照合の朱点68箇所を確認。「弦鍋」「山迹」「羊蹄膏」「衣裓」など29見出し・傍訓19件を隔離登録した。小字など8箇所を除外し、31箇所は保留。既存9,919項目を保持し、匿名検索49件を確認した。未解決は659／7,752候補。 [原画像判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-182/review.json) [登録後の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-http-delta-v182.json)

05:00 JSTに公開DBの7辞書を読み取り集計した。言海は語義付き34,391／39,409項目、節用集の公開は6,866見出し。辞林は再撮影を除く全頁照合8,080〜8,209／31,934候補。今回の節用集と下學集の隔離登録は公開件数から区別した。 [05:00の7辞書進捗](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261228-0500.md) [集計の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-source-proof-20261228-0500.json)

### 05:03 JST 節用集・下學集の公開確認

節用集24見出し・傍訓10件、下學集23見出し・傍訓12件と「揚」の語義1件を公開DBで確認した。隔離DBとの詳細・出典の一致は47／47項目。見出し・傍訓と語義の匿名検索は70件すべて通った。節用集の公開は6,890見出し。下學集の朱点一覧を更新し、付近にOCR見出し枠がない箇所は821、小字注と確認した箇所は29。 [節用集の公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-setsuyo181.json) [下學集の公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-kagaku23-14-18-26-51-70-79.json) [下學集の朱点一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-layout/whole-volume-triage-summary-v18.json)

大日本国語辞典1巻164・174・181・195コマ、2巻241コマ、5巻470コマの45候補の原画像を照合した。 [原画像の切り出しと座標](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-164-174-181-195-241-470/packet.json)

### 04:57 JST 節用集v181の隔離登録

節用集17・64・77・78コマの朱点60箇所をMacとCodex Cloudで照合した。「屏」「竈」「兼日」「京鴉」「寔」「鈿螺」「天增」「禦侮」など24見出しと傍訓10件を原画像の座標付きで登録。細字など2箇所を見出しから除き、34箇所を保留した。隔離DBの既存9,895項目は保持され、見出し・傍訓の匿名検索34件が通った。節用集の隔離登録は6,131／7,752候補、未解決696件。今回分は公開反映の対象。 [原画像判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-181/review.json) [登録後の匿名検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-http-delta-v181.json) [保留箇所](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-181/holds.json)

言海「鹽豚」の別表記2字は308コマの座標と旧OCRを履歴に保存した。MacとCloudで字形を確認し、翻刻は未確定のまま。既存語義「豚ノ肉ヲ鹽漬ニシタルモノ。」と別表記の位置は原画像で確認済み。 [別表記の保留記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-genkai-0400-tails/shiobuta-unresolved-variant.json)

下學集14・18・26・51・70・79コマの朱点33箇所を照合し、「蹈歌」「競馬」「毛嬙」「揚」「筋斗」など23見出しと「揚」の原文「眉上廣也」を隔離登録した。4箇所は小字本文、6箇所は保留。再登録時の一致と見出し・語義の匿名検索を確認し、公開引き継ぎに追加した。 [原画像・座標](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-kagaku-14-18-26-51-70-79.json) [匿名検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-14-18-26-51-70-79/anonymous-http.json)

04:00 JSTに公開DBを読み取り専用で集計した。言海は語義付き34,334／39,409項目、節用集は公開6,836見出し、7,752候補の未解決756件。辞林の全頁照合は8,080〜8,209／31,934候補。既知の再撮影と個別照合は全頁照合の件数から区別して集計した。 [7辞書の進捗表](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261228-0400.md) [集計の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-source-proof-20261228-0400.json)

### 04:49 JSTの辞林公開確認

辞林442・448・697・812コマの34項目・35語義は、公開後に全件の詳細、見出し検索と語義検索を匿名APIで再照合した。旧OCR候補との全引用が一致した32件のみ候補層を同期したとの公開記録を確認した。二件は候補側の引用範囲の確認を続ける。 [独立した公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-jirin34-442-448-697-812.json) [更新後の作業一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0449/summary.json)

### 04:46 JSTの公開確認と原本追補

言海v180のうち公開された7項目・8語義と旧6IDの転送を匿名APIで再照合した。「逆徒」と「汐吹貝」は隣項の引用確認を経て公開する。202コマの既存「行人偏」には「漢字ノ偏ニアル彳（小步也）ノ字ノ稱」から段をまたぐ本文を追補し、旧IDのまま原典3範囲と匿名検索を隔離確認した。 [言海の公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-genkai180-joint7.json) [行人偏の隔離検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-genkai-0400-tails/gyoninben-replayed.json) [旧ID保持と追補前後の公開用記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-genkai-0400-tails/gyoninben-publish-proof.json) [隣項の原画像の証拠](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-genkai-0400-tails/held-peer-witnesses-v180.json)

全5,532コマを同一資料内の距離で絞らず、1,401,526組の六文字片の一致を4.82秒で計算した。閾値以上だった22組はすべて、原画像で確認済みの再撮影だった。 [全コマの比較記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/repeated-scans-global-0442/global-exact-all.json)

### 04:40 JSTの辞林登録

Codexは辞林442・448・697・812コマの35候補から34項目・35語義を隔離登録した。「戰機」は原本の二つの番号を分け、「船旗」は「疝氣」の続きが混じった旧OCRから独立させた。「遷移」は用例の終端を保留。登録後の匿名詳細・見出し・語義検索を確認した。全頁順の照合済み数には加えない。 [登録入力](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-jirin-442-448-697-812/approved.json) [匿名検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-jirin-442-448-697-812/anonymous-http.json) [保留記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-jirin-442-448-697-812/holds.json)

### 04:38 JSTの言海登録と節用集の公開確認

言海202・308・420・421・538コマの「逆徒」「鹽沫」「鳥目」「條目」「㸅」など9項目・10語義を隔離v180に登録した。「逆徒」「鹽沫」「朝鮮鼈甲」は段をまたぐ本文をつなぎ、421コマの「スヂスヂ」は「條目」の傍訓として元の原画像に結び直した。旧8IDを転送し、旧全文・出典・検索語形を保存。既存9,886項目の保持と匿名検索を確認した。 [原画像校訂](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-genkai-0400-tails/review.json) [登録後の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-genkai-0400-tails/v180-verify.log)

節用集v179の30件は、公開時の全件の詳細と匿名検索を再照合した。公開は6,866見出し。 [公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-setsuyo179.json)

### 04:30 JSTの節用集登録

節用集5〜7コマの64箇所から「稻」「位牌」「一銖」「一落索」「犬追者」など30見出しと傍訓17件を隔離v179に登録。小字注4箇所を対象外とし、字形・境界の残る30箇所を保留した。従来の9,856項目を保持し、匿名検索を全30見出しで確認。節用集7,752候補の未解決は722件。 [原画像判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-179/review.json) [登録後検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-179/verify.log)

大日本国語辞典「打殿」「見守」と下學集「明法博士」「返開」「移徒」は、公開後に全5件の詳細・匿名検索を再確認した。分割した旧「內舍人」「見漏」「身元保證」の3IDも隔離登録結果と一致。 [公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-reconciliation-and-kagaku5-0429.json)

### 04:24 JSTの公開確認と隔離登録

言海v178は04:22 JSTの公開後、8項目・9語義・旧4IDの転送を匿名APIで再照合した。言海の公開語義は34,358／39,409項目。 [言海の公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-genkai178.json)

大日本国語辞典229コマの「見守」を隔離登録した。「見漏」の末尾10箇所と「身元保證」に混入した見出しの読み1箇所を原画像に基づいて移した。二つの旧ID、旧全文、検索語形を履歴に保持した。「打殿」と併せて公開反映待ち。 [見守の登録入力](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/review-dain-mimori-229.json) [再実行の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-1-5-219-240-100-281-229/mimori-replayed.json) [匿名の語義検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-1-5-219-240-100-281-229/mimori-anonymous-http.json)

下學集は原寸を拡大して21・37コマの「明法博士」「返開」「移徒」を追加した。朱点から拾った42見出しを隔離検証し、小字注5箇所を対象外に整理した。近傍にOCR見出し枠がない朱点は848箇所。追加の3見出しは公開反映待ち。 [原画像の登録入力](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-kagaku-enlargements-0423.json) [全巻の朱点集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-layout/whole-volume-triage-summary-v17.json)

### 04:18 JSTの隔離登録と公開確認

言海202コマで旧OCR4件を「強弱」「ぎやうじやにんにく」「客」「脚」「黄蜻蜓」「伽羅」「伽羅蕗」「伽羅木」の8項目・9語義に切り分け、隔離v178に登録した。「脚」の用例と「伽羅」の本文は反対頁に続く欄をつないだ。旧4IDの全文・検索語形・引用を保存し、旧IDからの転送と既存9,848項目の保持を確認済み。 [言海の判定記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-genkai-202-308-420/v178-review.json) [登録後検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-genkai-202-308-420/v178-verify.log)

大日本国語辞典219コマの「打殿」を隔離登録した。原画像で混入を確認した「古へ裝束など」の一行を「內舍人」から移し、旧ID・残る引用・検索語形と登録前の全文を保持した。 [原画像判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/review-dain-uchidono-219.json) [匿名検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-1-5-219-240-100-281-229/uchidono-anonymous-http.json)

大日本国語辞典31項目・32語義、色葉字類抄25見出し、下學集39見出しは、公開後に全95件の詳細・検索を匿名APIで再照合した。 [大日本国語辞典](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-dain31-219-240-100-281-229.json) [色葉字類抄](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-iroha25-84-106-115.json) [下學集](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-kagaku39-15-21-35-37-45-55.json)

### 04:13 JSTの隔離登録

大日本国語辞典の一219・二240・三100・四281・五229コマから「內掃部司」「敎權」「淸淨光佛」「擔旋毛」「身元保證金」など31項目・32語義を隔離登録した。「內掃部司」は二つの読みを別項とし、「敎權」は原本の番号に従って二語義を収録した。「打殿」と「見漏」は既存OCRの隣項混入を確認したため別途切り分けを進める。 [登録入力](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-dain-219-240-100-281-229.json) [匿名検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-1-5-219-240-100-281-229/anonymous-http.json) [旧OCR競合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-1-5-219-240-100-281-229/existing-conflicts.jsonl)

### 04:11 JSTの隔離登録

色葉字類抄の上84・中106・下115コマで「蟙蟔」「驟雨」「水面」「縗衣」など25見出しと傍訓9件を登録。下學集15・21・35・37・45・55コマで「暢月」「明經博士」「齆鼻」「觱篥」など39見出しと傍訓22件を登録。両辞書の原典・重複検査、再実行、匿名検索を全64件で確認した。 [色葉字類抄の登録入力](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-iroha-84-106-115.json) [色葉字類抄の匿名検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-iroha-84-106-115/anonymous-http.json) [下學集の登録入力](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-kagaku-15-21-35-37-45-55.json) [下學集の匿名検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-15-21-35-37-45-55/anonymous-http.json)

### 04:04 JSTの作業範囲

Codexが下學集15・21・35・37・45・55コマの48朱点、色葉字類抄の上84・中106・下115コマの36箇所、大日本国語辞典の一219・二240・三100・四281・五229コマの36箇所を照合中。 [下學集の作業票](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-15-21-35-37-45-55/packet.json) [色葉字類抄の作業票](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-iroha-84-106-115/packet.json) [大日本国語辞典の作業票](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-1-5-219-240-100-281-229/packet.json)

### 03:59 JSTの登録と再撮影確認

言海420コマの「朝鮮蛤」は原本上の見出し・読み・本文と別名を照合して隔離v177に登録した。旧IDの全文・引用・検索語形の保存、転送、匿名語義検索を確認済み。 04:01 JSTの公開後に、詳細・語義検索・旧IDの転送を匿名APIで再照合した。 [公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-genkai177.json)残る20項は本文の続きまたは旧OCR引用の切り分けを保留した。 [校訂済み本文の根拠](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-genkai-202-308-420/v177-review.json) [登録後検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-genkai-202-308-420/v177-verify.log)

節用集v176の22件は公開後に全件の詳細と匿名見出し検索を再照合した。公開は6,836見出し。 [公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-setsuyo176.json)

辞林362・420・421コマを363・418・419コマの再撮影と確認した。全5,532コマで16コマ以内の81,826組を4.83秒でOCR比較し、この3組を左右各三段の原画像で再照合した。旧候補53件を参照として保存した。全辞書の作業一覧から今回追加で182件を再撮影参照へ移した。別コマにも出典を持つ候補は照合対象に残した。 [画像の比較証拠](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/repeated-scans-0352/verified-summary.json) [更新後の作業一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0401/summary.json)

### 03:55 JSTの登録

節用集35・82・83・86コマの65箇所から「枳殻」「貴布禰」「鬼神大夫」「油炭」など22見出しと傍訓10件を隔離v176に登録した。「夢」の異体表記3箇所は原本の「四字同」に従い、独立見出しの対象から外した。注記などを含め14箇所を対象外、29箇所を保留。従来の9,825項目の保持と匿名検索32件を確認した。節用集7,752候補のうち隔離収録6,077件、対象外919件、未解決756件。 [原画像判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-176/review.json) [登録後検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-176/verify.log)

### 03:46 JSTの切り出し範囲

Codexは節用集35・82・83・86コマの65朱点と言海202・308・420コマの21項目を作業対象にした。原画像の切り出しは候補ID・出典・位置を固定した。 [節用集の作業票](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-176/packet.json) [言海の作業票](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-genkai-202-308-420/expanded-packet.json)

### 03:44 JSTの公開反映確認

言海436・538コマの「斗帳」「嫁」「火串」は次の段や反対頁に続く本文を結び、3項目・5語義を隔離v175に登録した。「斗帳」「嫁」の旧OCR2IDは全文・出典・検索語形を保存し、対応する項目への転送を確認した。既存9,822項目の保持と匿名の詳細・検索を照合した。 03:44 JSTの公開後、3項目・5語義と旧2IDの転送を匿名APIで再照合した。 [公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-genkai175.json) [原画像照合記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-genkai-422-436-538/v175-review.json) [登録後検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-genkai-422-436-538/verify-v175.log)

03:38 JSTの節用集v174の33見出し、03:33 JSTの辞林19項目・20語義、03:29 JSTの下學集25見出し、03:22 JSTの大日本国語辞典36項目・39語義は、公開反映後に匿名APIで再照合した。 [節用集](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-setsuyo174.json) [辞林](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-jirin19-668-819.json) [下學集](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-kagaku25-10-31-48-56-69-77.json) [大日本国語辞典](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-dain36-210-167-276-158-526.json)

### 03:35 JSTの登録・再撮影確認

- 節用集12・43・76・80・81・85コマの64朱点から、33見出しと傍訓13件を隔離v174に登録した。既存9,789件を保持し、匿名検索33件を確認した。未解決は792件。 [原画像判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-174/review.json) [登録後検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-174/verify.log)
- 辞林668・819コマの19項目・20語義を登録した。694コマは公開済みの出典を持つ695コマの再撮影と確認したため、9候補を参照に回した。 [登録入力](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-jirin-668-694-819/approved.json) [隔離の匿名検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-jirin-668-694-819/anonymous-http.json)
- 下學集の10・31・48・56・69・77コマは36朱点から25見出しを登録した。69コマの8箇所は日付や説明の小字として記録し、字形・境界が未確定の3箇所を保留した。 [隔離の匿名検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-10-31-48-56-69-77/anonymous-http.json) [69コマの小字注](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-10-31-48-56-69-77/p69-non-headword.json)
- 5,532コマの隣接OCRを2.13秒で比較し、候補19組の両頁・各段を原画像で照合した。新たに確認した再撮影は辞林14組と言海1組。辞林の旧候補594件を再撮影参照として記録した。作業一覧から601件を参照一覧に移し、両方のコマと元OCRを保持した。言海353コマは、既存索引92項目が対応する354コマの再撮影。 [判定記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/repeated-scans-0326/verified-summary.json) [再撮影の参照一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0334/rescan-references.jsonl)
- 言海v173の10項目・11語義と旧7IDは、03:24 JSTの公開反映後に匿名APIで再照合した。 [公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-genkai173.json)

### 03:22 JSTの公開反映待ち

大日本国語辞典五巻の37見出し・40原語義を隔離登録し、匿名の詳細と検索を検証した。「薄紅」「敎」「敎草」の語義をそれぞれ分け、「敎草」は右頁末から左頁中段に続く用例を同じコマでつないだ。「取附環」は「取附」の末尾に混入していた品詞表示を移し、旧「取附」のIDとその他の語義・出典を保持した。 [36見出しの登録入力](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-dain-210-167-276-158-526.json) [隔離の詳細・語義検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-1-5-210-167-276-158-526/anonymous-http.json) [取附環の入稿](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/review-dain-toritsuke-158.json) [分離後の隔離再実行](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-1-5-210-167-276-158-526/toritsuke-replayed.json)

言海v172の5項目・6語義は03:18 JSTに公開された。匿名APIの見出しと原語義検索を再確認した。 [公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-genkai172.json)

次の原画像照合は、Codex Cloud・Codexが辞林668・694・819コマの28枠、下學集10・31・48・56・69・77コマの36朱点、節用集12・43・76・80・81・85コマの64朱点を担当する。 [辞林の座標](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-jirin-668-694-819/targeted-packet.json) [下學集の座標](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-10-31-48-56-69-77/packet.json) [節用集の座標](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-174/packet.json)

### 03:19 JSTの公開反映待ち

言海422・436・538コマで、旧OCR7件を原画像に基づく10項目・11語義に整理して隔離v173に登録した。「てぐすねひく／天蠶」「手下／手品」「屠蘇／抖擻」は隣り合う別項として登録し、「跡絕」「貂皮」「火口」「矛木」は旧OCRの読み・範囲を訂正した。旧7IDの全文と出典を履歴に残し、旧IDからも匿名で対応項目を取得できる。v172から既存9,779項目を保持し、新規10項目の検索を確認した。 [原画像の判定と座標](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-genkai-422-436-538/v173-review.json) [旧IDの保全](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-genkai-422-436-538/conflicting-existing.jsonl) [登録後検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-genkai-422-436-538/verify-v173.log)

色葉字類抄の上46・中101・下96コマの32見出しは03:14 JSTに公開反映された。匿名の詳細・見出し検索を全32件とも独立して照合した。 [公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-iroha32-46-101-96.json)

### 03:12 JSTの登録確認

- 言海538コマの「木刀」「穗組」「ほこ」「鋒先」「弄槍」5項目・6原語義を隔離v172に登録した。「鋒先」の一・二は原本の別語義として記録した。既存9,774件の保持と匿名詳細・検索を確認した。 [原画像判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-genkai-422-436-538/approved.json) [登録後検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-genkai-422-436-538/verify-v172.log)
- 色葉字類抄の上46・中101・下96コマの32見出しを隔離登録した。「謀略」と「乏少」、「本樣」と「品態」は大字と傍訓の位置を分けた。原字や境界の不確かな4箇所は保留した。 [登録入力](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-iroha-46-101-96.json) [隔離の匿名検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-iroha-46-101-96/anonymous-http.json)
- 節用集v171の26見出しは03:07 JSTに公開され、匿名の詳細と見出し検索を26件とも確認した。 [公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-setsuyo171.json)

### 03:07 JSTの公開確認

育徳財団本節用集10・11・45コマの朱点67箇所を原画像で照合し、26見出しと傍訓8件を隔離v171に登録した。「箒」「筯」「鴈羽」「沛艾」「天花菜」などを、朱点と別の欄の注記から区分した。既存9,748件の保持と匿名検索26件を確認した。未解決は残り825件。 [原画像照合記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-171/review.json) [登録後検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-171/verify.log)

### 02:59 JSTの担当範囲

- Codex Cloud・Codexが言海422・436・538コマの20枠を原画像照合中。 [対象と出典座標](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-genkai-422-436-538/packet.json)
- Codex Cloud・Codexが育徳財団本節用集10・11・45コマの未解決朱点67箇所を原画像照合中。 [対象と出典座標](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-171/packet.json)

### 02:59 JSTの公開確認

下學集38・54・66・72・78・80コマの朱点48箇所を原画像で照合し、36見出しを隔離登録した。「折檻」「賄賂」「釣瓶」「蜜柑」「不遑」「窮屈」を含む。残る12箇所は字形や細字との境界を保留。02:58 JSTの公開反映後、36項目の詳細と見出し検索を独立照合した。 [登録入力](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-kagaku-38-54-66-72-78-80.json) [隔離の匿名検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-38-54-66-72-78-80/anonymous-http.json) [公開の詳細・検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-kagaku36-38-54-66-72-78-80.json)

### 02:54 JSTの公開反映待ち

大日本国語辞典第二巻86コマの「禦侮」を隔離登録した。旧「御批」の末尾に混入した「禦侮」「敵國などのあなどり」の引用2箇所を分離し、「をふせぐこと。」まで原画像で結合した。「御批」は旧ID・語義ID・検索語形と、それ以外の出典を保持し、以前の全文と検索索引を履歴に保存した。旧「御批」に残る他項目の混入は保留。 [登録入力](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/review-dain-gobu-86.json) [隔離再実行](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-1-5-183-86-464-106-505/gobu-replayed.json) [匿名の詳細・語義検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-1-5-183-86-464-106-505/gobu-anonymous-http.json) [公開前の旧ID照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-1-5-183-86-464-106-505/gobu-public-before-0252.json)

### 02:53 JSTの公開確認

辞林447・695・740コマの30項目・30語義を隔離登録した。見出し・品詞・語義・次の見出しを原画像で確認し、匿名の見出し・語義検索を検証した。30項目の同条件の試験では、個別登録は中央値5.36秒、一括登録は2.08秒。Cloudの判読は見出し列を指したシートで30枠中29枠が原画像の対象見出しと一致し、残る「淺智」はMacで字形を確認した。 02:53 JSTに公開反映され、匿名APIの詳細30件と語義検索30件を独立照合した。 [公開の詳細・検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-jirin30-447-695-740.json) [登録入力](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-jirin-447-695-740/approved.json) [匿名の詳細・語義検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-jirin-447-695-740/anonymous-http.json) [登録時間の比較](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-jirin-447-695-740/registration-benchmark.json)

### 02:48 JSTの公開確認

- **大日本国語辞典 第一183・第二86・第三464・第四106・第五505コマの35見出し・37原語義**。隔離DBで登録、再実行、匿名検索を確認した。「いやらし」「脫衣（だつえ）」は二義ずつ記録した。「禦侮」は既存「御批」のOCR引用と重なるため保留。「淸御酒」は本文を86・87コマでつなぎ、両コマの出典付きで公開済み。 [登録入力](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-dain-183-86-464-106-505.json) [淸御酒の両コマ出典](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-dain-kiyomiki-86-87.json) [公開の詳細36件・語義38件](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-dain36-183-86-464-106-505.json) [匿名の詳細・語義検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-1-5-183-86-464-106-505/anonymous-http.json)
- **育徳財団本節用集 8・9・42・44コマの22見出し、傍訓14件**。隔離v170で登録し、v169から既存9,726件の保持、匿名検索22件・36クエリを確認した。朱点52箇所を見直し、未解決は全7,752候補中851件。 [公開の詳細・検索22件](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-setsuyo170.json) [画像照合の入力](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-170/review.json) [登録後検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-170/verify.log)

### 02:41 JSTの公開確認

- **色葉字類抄 上58・中40・下82コマの32見出し**。原画像・出典を照合し、隔離で試験・登録・再実行と匿名検索を確認した。 [登録入力](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-iroha-58-40-82.json) [隔離再実行](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-iroha-58-40-82/replayed.json) [匿名の詳細・検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-iroha-58-40-82/anonymous-http.json)
- **下學集 28・29・30・33・47・52コマの36見出し**。原画像・出典を照合し、隔離で試験・登録・再実行と匿名検索を確認した。 [登録入力](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-kagaku-28-29-30-33-47-52.json) [隔離再実行](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-28-29-30-33-47-52/replayed.json) [匿名の詳細・検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-28-29-30-33-47-52/anonymous-http.json)

02:39 JSTの公開反映後、匿名APIで下學集36件と色葉字類抄32件の詳細が隔離DBの結果と同一で、見出しから検索できることを再確認した。 [下學集の公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-kagaku36-28-29-30-33-47-52.json) [色葉字類抄の公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-iroha32-58-40-82.json)

色葉字類抄下82コマの「書跡」「書寫」は大字二箇所を別IDにし、間の小字は原画像に沿って分離した。下學集の「關板」は既存見出しと一致したため同一項の照合を保留し、この登録数から外した。

2026年12月26日 JST。OCR取得は7辞書・5,532コマで完了。

| 担当 | 対象 | コマ範囲・母数 | 状態 |
|---|---|---|---|
| Dot | 辞林の原画像校訂と見出しの拾い直し | 863016・274〜300コマの優先候補。下のCodex担当3 IDを除く | 歴史系UniDicとMetalで分類し、候補の原画像を照合中 |
| Codex | 辞林の一括照合とコマ順の比較 | 863016・「權化」`863016_286_1253_1216`、「顧慮」`863016_284_2108_456`、「瑚璉」`863016_284_1049_496` | 3項目を隔離登録し、匿名の見出し・語義検索と辞書画面を確認済み |
| Codex | 辞林の原画像照合と語義一括登録 | 863016・301〜320コマの優先候補28件 | 25項目28語義の隔離登録・検索を確認。3候補は本文境界・参照先を保留 |
| Codex・Dot | 言海の既存校訂記録の検証と登録 | 992954・70〜632コマのうち語義を照合した索引候補9,012件 | Codexはv156までに3,752項目を隔離登録。1時の公開は34,234／39,409項目。校訂残5,175件 |
| Codex・Dot | 言海の全巻一括構造化 | 992954・既存索引39,409件 | 公開語義付き34,054件、未校訂の出典付き候補5,355件。匿名照合39,409/39,409件 |
| Codex | 育徳財団本節用集の既存校訂記録の検証と隔離DB登録 | 3439535・3〜106コマの保留朱点7,752件。別途登録済みの101コマは別集計 | v174までに隔離登録6,055見出し、未解決792件 |
| Codex Cloud・Codex・Dot | 大日本国語辞典の第三〜五巻の校訂 | 1870670の261・429コマ、1870700の347・491コマ、1870727の470コマ | 20候補照合、17項目・19語義の公開検索を確認。3候補保留 |
| Codex | 大日本国語辞典・色葉字類抄・下學集の原画像校訂 | 1870620の19コマ、3438233の100コマ、3438234の4コマ、3438235の5コマ、2538644の9コマ | 17項目の公開を確認。大日本6、色葉9、下學2。色葉の分類見出し2箇所を確認 |
| Codex・Dot | 大日本国語辞典・色葉字類抄・下學集の次の一括校訂 | 1870620の189コマ、1870644の240コマ、3438233の63・100コマ、3438234の83コマ、3438235の80コマ、2538644の28コマ | 63項目・21原語義を隔離登録してDotが公開反映。公開の全詳細と見出し検索を再照合 |
| Codex Cloud・Codex・Dot | 辞林の原画像校訂 | 863016の454・462コマの24候補 | Cloud判定をMacで照合し20項目・20語義を公開登録。匿名詳細と見出し・語義検索を確認。4候補保留 |
| Codex Cloud・Codex・Dot | 育徳財団本節用集の保留朱点の再校訂 | 3439535の74・76・77・78コマの24箇所 | v157の13見出しを公開し、匿名詳細・検索を確認。11箇所は原字・帰属を保留 |
| Codex Cloud・Codex・Dot | 色葉字類抄の原画像校訂 | 3438233の45コマ、3438234の82コマ、3438235の83コマの36候補 | 31見出しの公開検索を確認。うち2見出しは連結したOCR枠から分離。7候補を保留 |
| Codex・Dot | 下學集の見出し・章標の原画像校訂 | 2538644の28・79コマの24候補 | 22見出しの公開検索を確認。うち1見出しは連結したOCR枠から分離。2候補保留、章番号1箇所除外 |
| Codex Cloud・Codex・Dot | 下學集のOCR未対応の朱点再照合 | 2538644の53・60コマの20箇所 | 原画像を出典として18見出しを公開し、検索を確認。2箇所保留 |
| Codex Cloud・Codex・Dot | 下學集のOCR未対応の朱点再照合 | 2538644の27・32コマの20箇所 | 14見出しの公開検索を確認。字形未確定5件。「鮎」の既存競合は同コマ別語の誤読と確認して下の訂正工程へ |
| Codex Cloud・Codex・Dot | 下學集のOCR未対応の朱点再照合 | 2538644の34・56・57コマの30箇所 | 21見出しの公開検索を確認。8件は字形・範囲を保留。鐘樓の別コマ出典は下の訂正工程へ |
| Codex | 下學集の既存見出し訂正と同語の異なる出典の追補 | 2538644の28・32・56コマ | 「鯖」に旧IDを保持して別位置の「鮎」を新規登録。「鐘樓」に28・56コマ両方の出典を保存。隔離検索確認済み |
| Codex Cloud・Codex・Dot | 育徳財団本節用集の保留朱点の再校訂 | 3439535の82・83コマの24箇所 | 7見出しの公開検索を確認。17箇所は字形・境界を保留 |
| Codex・Dot | 育徳財団本節用集の保留朱点の再校訂 | 3439535の84〜86コマの24箇所 | v159の7見出しの公開検索を確認。17箇所は字形・境界を保留 |
| Codex Cloud・Codex・Dot | 下學集のOCR未対応の朱点再照合 | 2538644の46・49・58コマの30箇所 | 21見出しの公開詳細と検索を確認。9箇所保留 |
| Codex Cloud・Codex・Dot | 育徳財団本節用集の保留朱点の再校訂 | 3439535の88〜90コマの33箇所 | v160の21見出しの公開詳細と検索を確認。12箇所保留 |
| Codex Cloud・Codex・Dot | 大日本国語辞典の第一・二巻の本文照合 | 1870620の190・504コマ、1870644の241・245コマの28候補 | 25項目・30原語義の公開詳細と検索を確認。競合した3候補も隔離側で解消し、新規2見出しと旧ID3件の訂正を検証 |
| Codex Cloud・Codex・Dot | 色葉字類抄の大字・傍訓の照合 | 3438233の95コマ、3438234の108コマ、3438235の116コマの36候補 | 28見出しの公開詳細と検索を確認。分類標2、保留6 |
| Codex Cloud・Codex・Dot | 辞林の原画像校訂 | 863016の465・497コマの優先候補23項目 | 23項目・26語義の公開詳細と検索を確認 |
| Codex Cloud・Codex・Dot | 下學集のOCR未対応の朱点再照合 | 2538644の63・64・74コマの30箇所 | 25見出しの公開詳細と検索を確認。原字5件と「蔑如」の傍訓を保留 |
| Codex Cloud・Codex・Dot | 育徳財団本節用集の保留朱点の再校訂 | 3439535の91〜93コマの25箇所 | v161の6見出しを公開。19箇所保留 |
| Codex Cloud・Codex・Dot | 下學集のOCR未対応の朱点再照合 | 2538644の40・68・77コマの30箇所 | 23見出しの公開詳細と検索を確認。7箇所保留 |
| Codex Cloud・Codex・Dot | 育徳財団本節用集の保留朱点の再校訂 | 3439535の94・96・98コマの35箇所 | v162の10見出しの公開詳細・検索を確認。区分標1箇所、24箇所保留 |
| Codex Cloud・Codex・Dot | 大日本国語辞典の第三〜五巻の本文照合 | 1870670の235コマ、1870700の469コマ、1870727の29・70コマの24候補 | 23新規項目・24語義の公開検索を確認。「濟口證文」の新規登録と旧「濟口」の訂正も隔離で検証 |
| Codex Cloud・Codex・Dot | 色葉字類抄の大字・傍訓の照合 | 3438233の98コマ、3438234の103コマ、3438235の109コマの36候補 | 25見出しの公開詳細と検索を確認。分類標5箇所、保留7候補 |
| Codex Cloud・Codex・Dot | 下學集のOCR未対応の朱点再照合 | 2538644の11・12・20コマの30箇所 | 26見出しの公開検索を確認。4箇所保留 |
| Codex Cloud・Codex・Dot | 育徳財団本節用集の保留朱点の再校訂 | 3439535の99・100・102コマの33箇所 | v163の9見出しの公開検索、注記の朱点1箇所の除外を確認。23箇所保留 |
| Codex Cloud・Codex・Dot | 辞林の原画像校訂 | 863016の500・726コマの優先候補24項目 | 24項目・24語義の公開詳細と検索を確認 |
| Codex Cloud・Codex・Dot | 下學集のOCR未対応の朱点再照合 | 2538644の42・59・61・69・73・76コマの48箇所 | 34見出しの公開詳細・検索を確認。小字注8箇所、6箇所保留 |
| Codex Cloud・Codex・Dot | 育徳財団本節用集の保留朱点の再校訂 | 3439535の103・104・105コマの31箇所 | v164の11見出しの公開詳細・検索を確認。注記の朱点2箇所、18箇所保留 |
| Codex Cloud・Codex・Dot | 辞林の原画像校訂 | 863016の423・427コマの優先候補27項目 | 27項目・29語義の公開詳細と検索を確認 |
| Codex Cloud・Codex・Dot | 育徳財団本節用集の保留朱点の再校訂 | 3439535の95・97・106コマの16箇所 | v165で7見出しの公開詳細・検索を確認。9箇所保留 |
| Codex Cloud・Codex・Dot | 育徳財団本節用集の保留朱点の再校訂 | 3439535の13〜16コマの34箇所 | v166で10見出し・2傍訓の公開詳細・検索を確認。注記3箇所、21箇所保留 |
| Codex Cloud・Codex・Dot | 下學集のOCR未対応の朱点再照合 | 2538644の24・31・41・62・65・71コマの44箇所 | 34見出しの公開詳細・検索を確認。小字注4箇所、6箇所保留 |
| Codex Cloud・Codex・Dot | 辞林の原画像校訂 | 863016の724・798・826コマの優先候補34項目 | 34見出し・34語義の公開詳細・検索を確認 |
| Codex Cloud・Codex・Dot | 色葉字類抄の大字・傍訓の照合 | 3438233の96コマ、3438234の102コマ、3438235の54コマの36候補 | 32見出し・19傍訓の公開詳細・検索を確認。4候補保留 |
| Codex Cloud・Codex・Dot | 大日本国語辞典の五巻の本文照合 | 第一194、第二242、第三259、第四237、第五455コマの28候補 | 26項目・29語義の公開詳細・検索を確認。1候補保留。化學の「なふとーる」は隔離検証を完了 |
| Codex Cloud・Codex・Dot | 育徳財団本節用集の保留朱点の再校訂 | 3439535の31〜34コマの46箇所 | v167で21見出しを公開。21箇所保留、小字注4箇所 |
| Codex Cloud・Codex・Dot | 下學集のOCR未対応の朱点再照合 | 2538644の17・22・39・43・48・75コマの48箇所 | 44見出しを公開登録。4箇所保留 |
| Codex Cloud・Codex・Dot | 辞林の原画像校訂 | 863016の567・666コマの優先候補22項目 | 20項目・20語義を公開登録。反對の二義と番太の訂正を隔離検証。統督の本文1字保留 |
| Codex Cloud・Codex・Dot | 育徳財団本節用集の保留朱点の再校訂 | 3439535の20〜25コマの35箇所 | v168の11見出し・6傍訓の公開詳細と検索を確認。24箇所保留 |
| Codex Cloud・Codex・Dot | 色葉字類抄の大字・傍訓の照合 | 3438233の34コマ、3438234の21コマ、3438235の84コマの36候補枠 | 30見出しの公開詳細と検索を確認。半月と白麻を一枠から分離、7枠保留 |
| Codex Cloud・Codex・Dot | 大日本国語辞典の五巻の本文照合 | 第一211、第二239、第三12、第四40、第五27コマの39候補 | 37見出し・38語義を公開。「粒捩」「粒納豆」の追加と、旧「つぶねぐさ」「踝」の引用訂正を隔離検証 |
| Codex Cloud・Codex・Dot | 色葉字類抄の大字・傍訓の照合 | 上57・中13・下53コマの36枠 | 32見出しを公開。「風流」の傍訓「タハル」と13コマの出典を確認。難読5枠 |
| Codex Cloud・Codex・Dot | 育徳財団本節用集の保留朱点の再校訂 | 3439535の28〜30・35コマの47箇所 | v169の19見出しと傍訓7件の公開詳細・検索を確認。28箇所保留 |
| Codex Cloud・Codex・Dot | 下學集のOCR未対応の朱点再照合 | 2538644の13・16・19・44・50・67コマの48箇所 | 47見出しの公開詳細と検索を確認。1箇所保留 |

辞林の原画像校訂はDotの記録を集計元とする。担当と範囲を移すときはこの表を更新する。言海は索引ID、節用集はコマと朱点の座標、辞林は候補IDと原画像上の位置で同じ候補を照合する。改訂した記録は元の候補と同じ一件として集計する。

毎時の共有では、7辞書ごとに原画像照合・検索登録・保留・残件を示す。確定できる候補総数を分母とし、指定版の見出し総数が不明な辞書はその旨を記載する。検索登録の件数は公開DBと隔離DBを明示する。[資料別の公開登録状況](dictionary-status.md)

## 2026年12月28日 2:27 JST

下學集の追加3見出しと色葉13コマの「風流」が公開され、4詳細と見出し検索を再照合した。2時以降の公開再照合は4辞書135項目、38原語義。言海は語義付き34,272／39,409項目。全77コマの朱点一覧を再生成した結果、近傍にOCR見出し枠が見つからない朱点は1,000箇所になった。 [下學集の追加3見出し](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-kagaku3-0219.json) [色葉の風流](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-iroha-furyu-13.json) [下學集の朱点再集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-layout/whole-volume-triage-summary-v12.json)

## 2026年12月28日 2:24 JST

下學集44見出しの公開詳細と匿名検索を隔離DBと照合した。第13・50・67コマの広い原画像では「万里小路」「鷺腸羹」「木槵子」の末字まで確認し、3見出しを追加で隔離登録した。色葉字類抄は中巻13コマの「風流」に傍訓「タハル」があることを確認し、同巻108コマの既存「風流」と別の出典で隔離登録した。 [下學集44件の公開再照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-kagaku44-13-16-19-44-50-67.json) [下學集の追加3件](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-expanded-0219/anonymous-http.json) [色葉字類抄13コマの風流](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-iroha-57-13-53/wind-anonymous-http.json)

## 2026年12月28日 2:21 JST

大日本の37見出し・38語義、色葉の31見出し、節用集v169の19見出しが公開された。87項目の詳細と見出し検索を隔離側と照合し、38原語義を語義IDで確認した。節用集の未解決は873件。 [大日本の公開再照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-dain37-211-239-12-40-27.json) [色葉の公開再照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-iroha31-57-13-53.json) [節用集v169の公開再照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-setsuyo169.json)

大日本第四巻40コマで「粒捩」と「粒納豆」をそれぞれ独立登録した。旧「つぶねぐさ」から鼻緒の語義を外し、旧「踝」から納豆の語義冒頭を外した。既存2項目のID、訂正前の全文・引用・検索語形を保持したうえで、4詳細・4語義の隔離検索を確認した。公開側の旧2項目は退避元と一致し、新規2IDは空いている。 [四項目の原稿](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/review-dain-grain-40.json) [4項目と4語義の匿名検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-1-5-211-239-12-40-27/grain-anonymous-http.json) [公開前の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-1-5-211-239-12-40-27/grain-public-readiness.json)

下學集は「冨小路」「西洞院」「弓張月」「壁塗」「濁醪」「檳榔子」など44見出しを隔離登録した。「冨」の冠と「万」の原字を画像で確認し、傍訓が一部しか読めない項目は見出しだけを採った。 [下學集の確定原稿](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-kagaku-unlinked-13-16-19-44-50-67.json) [44詳細と匿名検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-13-16-19-44-50-67/anonymous-http.json)

## 2026年12月28日 2:11 JST

大日本国語辞典の五巻で「敎育」「敎育事務」「潰島田」「不繼續地役權」「蚊蜻蛉」など37見出し、38原語義を隔離登録した。「敎育」の二義は原本の語義番号と孟子の用例を別に保存した。「つぶらりあ」は大字の仮名見出しと原綴「Tubularia」を区別した。色葉字類抄は「吉祥」「舊意」「盤桓」「同氣」「讀經」など31見出しを隔離登録し、同じOCR枠の「頓死」と「同穴」を原本の別の位置に結び直した。 [大日本の確定原稿](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-dain-211-239-12-40-27.json) [大日本37件と38語義の匿名検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-1-5-211-239-12-40-27/anonymous-http.json) [色葉の確定原稿](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-iroha-57-13-53.json) [色葉31件の匿名検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-iroha-57-13-53/anonymous-http.json)

## 2026年12月28日 2:00 JST

公開DBから7辞書の進捗を集計した。1時以降、公開の5辞書269項目の詳細と見出し検索、原語義83件を再照合した。言海の公開語義は34,256／39,409項目。節用集は未解決892件。色葉字類抄の30見出しと節用集v168の11見出しも公開側の全詳細・見出し検索が一致した。 [2時の7辞書進捗](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261228-0200.md) [集計の照合証拠](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-source-proof-20261228-0200.json) [色葉字類抄30見出し](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-iroha30-34-21-84.json) [節用集v168の11見出し](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-setsuyo168.json)

## 2026年12月28日 1:58 JST

節用集v167の21、辞林20、下學集44の計85項目を公開側で取り直した。全詳細と見出し検索が隔離版と一致し、辞林の20原語義も検索できた。下學集は広い原画像で「伊弉冊尊」「修理大夫」「清書」の末字と小字を判別した。 [節用集21件](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-setsuyo167.json) [辞林20件](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-jirin20.json) [下學集41件](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-kagaku41.json) [下學集の追加3件](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-kagaku3-0148.json)

辞林666コマの「番太」から誤って付いた語義番号のOCR引用だけを外し、「反對」の第二義に戻した。「番太」の旧ID・検索語形を保持し、「反對」の原本二義を隔離DBに登録した。従来の「番太」は公開DBの詳細・検索語形が退避元と一致している。 [番太と反對の一括訂正](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-jirin-567-666/hantai-applied.json) [反對の原本二義検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-jirin-567-666/hantai-anonymous-http.json)

節用集v168は20〜25コマの「土拍子」「途轍」「留目螫」「楪子」など11見出し・6傍訓を隔離登録した。前版9,696件を保持し、変更11項目の17検索と10,991詳細を照合した。色葉字類抄では「脣吻」「房室過度」「茅山」「半月」「白麻」「即位」など30見出しを隔離登録し、傍訓が隣の大字と重なる箇所は原寸で範囲を測り直した。 [v168の原画像判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-168/review.json) [v168の差分検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-http-delta-v168.json) [色葉字類抄の確定原稿](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-iroha-34-21-84.json) [色葉字類抄30件の匿名検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-iroha-34-21-84/anonymous-http.json)

## 2026年12月28日 1:46 JST

節用集31〜34コマの「邯鄲」「薤葱」「輕大臣」「檝」「簡板」など21見出しと傍訓2件をv167で登録した。小字注の朱点4箇所を除外した。 `scripts/verify-editorial 167 --since 166` で前版9,675件を保持し、変更21項目の23検索と10,980詳細を照合した。 [v167の原画判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-167/review.json) [v167の差分検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-http-delta-v167.json)

辞林567・666コマの「同値」「動地」「同地」「同筆」「反噬」「萬態」など20項目と20語義を隔離登録した。「萬態」の語義は、縦の繰返し符号を残した「いろ〱の狀態。」を採った。旧OCRが「番太」の語義に取り込んだ記号は、原本の「反對」第二義の番号と分かった。 [辞林の確定原稿](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-jirin-567-666/approved.json) [20項目の匿名検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-jirin-567-666/anonymous-http.json)

下學集は「小滿」「知死期」「松拍子」「久世舞」「跼蹐」「直裰」「袙」など41見出しを隔離登録した。33項目は原本の傍訓も保存した。 [下學集の確定原稿](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-kagaku-unlinked-17-22-39-43-48-75.json) [41件の匿名検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-17-22-39-43-48-75/anonymous-http.json)

## 2026年12月28日 1:31 JST

公開に反映された大日本国語辞典26項目、色葉字類抄32見出し、下學集5見出しを匿名検索で再照合した。1時以降の再照合は5辞書143項目、63原語義。化學の「なふとーる」は隔離側で植物の旧詳細とともに別々の語義から検索でき、公開反映を待つ。 [大日本国語辞典の公開確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-dain26.json) [色葉字類抄の公開確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-iroha32.json) [下學集の公開確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-kagaku5.json) [同形見出し2件の隔離確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-1-5-194-242-259-237-455/naphthol-pair-http.json)

## 2026年12月28日 1:26 JST

下學集29、辞林34、節用集v166の10項目が公開された。全73詳細の一致と見出し検索、辞林34原語義を確認した。言海は1時以降に6項目が反映され、34,240／39,409項目、残5,169。 [下學集の公開確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-kagaku29.json) [辞林の公開確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-jirin34.json) [節用集の公開確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-setsuyo166.json)

色葉字類抄は「計數」「岐嶷」「禁遏」「伎樂」「衡門」など32見出しと19傍訓を隔離登録した。「下午」「學堂」は連結したOCR枠から原本の見出しを取り出した。下學集は広い原画像から「安部晴明」「駑駘」「朝饗」「遮羅婆羅草」「鶯宿梅」の5見出しを追加し、「七星」の列挙などに属する小字注4箇所を確定した。 [色葉字類抄の確定原稿](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-iroha-96-102-54.json) [色葉字類抄32件の匿名検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-iroha-96-102-54/anonymous-http.json) [下學集5件の確定原稿](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-kagaku-expanded-0116.json) [下學集5件の匿名検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-expanded-0116/anonymous-http.json) [下學集77コマの再集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-layout/whole-volume-triage-summary-v10.json)

大日本国語辞典の五巻から26項目・29語義を隔離登録した。「淸潔」「るび」「敎諭」は原本の二義と語義番号を分けた。第四巻237コマの化學項目「なふとーる（Naphthol）」も独立登録した。同じコマの植物の「なふとーる」は既存IDと見出し・本文の出典を保持した。 [五巻の確定原稿](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-dain-1-5-194-242-259-237-455.json) [26項目・29語義の匿名検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-1-5-194-242-259-237-455/anonymous-http.json) [二つの見出しの位置](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-1-5-194-242-259-237-455/naphthol-distinct-headwords.json) [化學項目の入稿判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-dain-naphthol-237.json) [化學項目の匿名検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-1-5-194-242-259-237-455/naphthol-anonymous-http.json)

## 2026年12月28日 1:13 JST

節用集v165の7見出しを公開側で再取得し、隔離版と同じ詳細・匿名検索結果を確認した。v166は13〜16コマの「蒜」「少見」「解」「殆」など10見出しと傍訓2件を登録。「未知本記」「在胎内時頭ニ」などの小字に属する朱点3箇所を除外した。 `scripts/verify-editorial 166 --since 165` で前版9,665件を保持し、変更10項目の12検索と10,959詳細を照合した。 [v165の公開照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-setsuyo165.json) [v166原画像判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-166/review.json) [v166差分検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-http-delta-v166.json)

辞林724・798・826コマから34項目・34原語義を隔離登録した。「用間」は段内の二列をつなぎ、「鎔冶」の「鑄（イ）る」と「別記」の「志るす」を原本で確認した。「櫓聲」の語義は「ろをおすこゑ。」の位置まで記録した。 [辞林の確定原稿](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-jirin-724-798-826/approved.json) [辞林34件の匿名検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-jirin-724-798-826/anonymous-http.json)

下學集のOCR見出し枠と対応しない朱点44箇所を照合し、「鱸」「一炊夢」「茖葱」「檉」「八埏」など29見出しと17傍訓を隔離登録した。各見出しの原画像引用・匿名詳細・検索を再確認した。 [下學集の確定原稿](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-kagaku-unlinked-24-31-41-62-65-71.json) [下學集29件の匿名検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-24-31-41-62-65-71/anonymous-http.json)

## 2026年12月28日 1:00 JST

1時の公開DBから7辞書を集計した。0時以降に公開された下學集・節用集・大日本国語辞典・色葉字類抄・辞林の212項目について公開詳細と見出し検索を全件照合し、この中の77原語義もそれぞれの語義IDで引けることを確認した。言海は語義付き34,234／39,409項目、節用集は隔離側で未解決941件。 [1時の7辞書進捗](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261228-0100.md) [公開集計の照合証拠](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-source-proof-20261228-0100.json)

## 2026年12月28日 0:57 JST

辞林423・427コマの27項目が公開された。隔離側と公開側の全詳細が一致し、原語義29件を各語義IDで検索できた。隔離で確定済みの出典と分類標を反映し、5,532コマの既存OCRから次の確認一覧を1.37秒で作り直した。 [公開辞林27項目の照合結果](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-jirin27.json) [更新した確認一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-0057/summary.json)

節用集95・97・106コマの「嚫金」「比叡辻」「晷」「吹挙」「耕」「席」「賺」を隔離登録した。 `scripts/verify-editorial 165 --since 164` で7見出しの匿名検索と10,949詳細を照合し、前版の9,658件を保持した。 [原画判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-165/review.json) [差分検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-http-delta-v165.json)

## 2026年12月28日 0:52 JST

下學集34見出しと節用集v164の11見出しを公開し、隔離版と公開側の匿名詳細・検索を45件すべて照合した。 [公開45項目の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-kagaku-setsuyo45.json)

辞林423・427コマから27項目・29語義を隔離登録した。「政權」と「正鵠」は原画像の語義番号を保持。「正文」は「講義」、「精米」は「しらげたるこめ」と確認した。「正副」と「生命」は連結OCR枠の本文と用例の座標を分けて保存した。登録後は `scripts/verify-original-review` 一つで、辞林・下學集・大日本国語辞典の隔離側の実詳細と検索を検証できる。 [入稿判定と試験・画面の記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-jirin-423-427) [27項目・29語義の匿名API検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-jirin-423-427/original-review-http.json)

## 2026年12月28日 0:47 JST

下學集26見出し、節用集v163の9見出し、辞林24項目・24語義が公開され、59項目の匿名詳細と検索を再照合した。 [下學集・節用集35項目の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-kagaku-setsuyo35.json) [辞林24項目・24語義の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-jirin24.json)

下學集の次の48箇所では「贈官」「看經」「麝煤」「一振」「一腰」「一疋」など34見出しを隔離登録し、匿名検索と画面を確認した。69コマは全体図で、小字注8箇所を大字見出しから区別した。77コマで対応する見出し枠も確認済み出典もない朱点は1,129箇所。 [34見出しの入稿判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-kagaku-unlinked-42-59-61-69-73-76.json) [小字注の判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-42-59-61-69-73-76/p69-non-headword.json) [77コマの再集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-layout/whole-volume-triage-summary-v8.json)

節用集103〜105コマでは「禪月大師」「鍾馗大臣」「青州從事」「須磨」など11見出しと注記の朱点2箇所を確定した。 `scripts/verify-editorial 164 --since 163` で11見出しと10,942詳細を照合した。 [原画判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-164/review.json) [差分検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-http-delta-v164.json)

大日本国語辞典と下學集の保留中の公開反映10詳細を、本番から読み取って照合した。訂正対象の旧6件は詳細・検索文書・検索語形が退避元と一致し、新規4件のIDは空いている。 [公開反映前の照合結果](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/reconciliation-promotion-20261228/status-0045.json)

## 2026年12月28日 0:35 JST

辞林500・726コマで24項目・24語義を隔離登録し、匿名検索と画面を全件確認した。「端面」の原語義は拡大画像で「角壔」を確認し、「變幻」は右列の末尾まで範囲を延ばして左列に続く文を照合した。 [試験・隔離登録・匿名検索・画面](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-jirin-500-726)

大日本国語辞典23項目・24語義と色葉字類抄25見出しが公開された。48項目の匿名詳細と見出し検索を確認し、大日本の24原語義は語義IDまで一致した。 [公開48項目と24語義の検索結果](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-dain-iroha48.json)

下學集11・12・20コマで26見出しを隔離登録した。「四条坊門」「六条坊門」「五条坊門」は切り出しを延ばして末字まで確認し、原字の「条」を保持した。原字が不確かな異体字や注記の朱点4箇所は保留。 [入稿判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-kagaku-unlinked-11-12-20.json) [隔離検索・画面](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-11-12-20)

節用集99・100・102コマで「火威鎧」「一度」「引繕」「彎」など9見出しを隔離登録した。火威鎧の右傍の細字に付く朱点を1箇所除外。 `scripts/verify-editorial 163 --since 162` で9見出し、除外1件、10,931詳細を確認した。 [原画判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-163/review.json) [差分検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-http-delta-v163.json)

## 2026年12月28日 0:24 JST

色葉字類抄の上98・中103・下109コマで25見出しを隔離登録した。同じOCR枠の「脚」と「足」は、それぞれに「同」が付くのを原画で確認し、別の出典範囲を割り当てた。「賀茂別雷」の傍訓は「カモワケイカツチ」の末字まで保存した。「官職付」「天象付」「國郡付」など5箇所は分類標、文字・境界が確定しない7候補は保留にした。 [入稿判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-cloud-iroha-98-103-109.json) [隔離検索と画面](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-iroha-98-103-109) [分類標の原画証拠](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-iroha-98-103-109/sections.json)

節用集v162の10見出しを匿名の公開APIで確認した。公開詳細はすべて隔離版と一致し、通常検索で全件取得できた。公開した育徳財団本は6,645見出し。 [公開10見出しの検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-setsuyo162.json)

大日本国語辞典第三〜五巻で、新規23項目・24語義の隔離検索と画面を確認した。「濟口證文」は既存の「濟口」に混入していた品詞枠の帰属を原画で確認して独立登録した。「濟口」は旧IDと「若風俗」の用例を保持し、訂正前の全文・出典・語形を退避した。新規「濟口證文」を含めて24項目・25語義。 [23項目の入稿判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-cloud-dain-3-5-235-469-29-70.json) [隔離検索・画面](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-3-5-235-469-29-70) [濟口・濟口證文の訂正判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/review-dain-sumikuchi.json) [訂正後の2詳細・文書・語形](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-3-5-235-469-29-70/sumikuchi-fresh.jsonl)

## 2026年12月28日 0:15 JST

下學集40・68・77コマから「誕生」「欺」「蒔畫」「䞓粉」「運賃」など23見出しを公開した。公開詳細は隔離DBと全件一致し、通常検索で全件取得を確認した。 [入稿判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-kagaku-unlinked-40-68-77.json) [23見出しの公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-kagaku23.json)

節用集94・96・98コマの「鞦」「靺」「潤體圓」「闍維」「無四度計」など10見出しを隔離登録した。大・小を並べた区分標の「小」は、引線と次の朱点を確認して見出し候補から除いた。 `scripts/verify-editorial 162 --since 161` で10見出し・10,922詳細と除外を検証した。 [原画判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-162/review.json) [差分検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-http-delta-v162.json)

下學集・色葉字類抄の出典重複検査を、版ごとに既登録出典をまとめて取得する方式にした。下學集72コマの実データと試験用座標を合わせた291引用では、旧方式と同じ54件の競合を検出し、中央値が3.20秒から0.70秒になった。資料混在86コマと既存ID訂正の試験でも競合結果は一致した。 [出典重複の比較結果](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/duplicate-check-20261228/implemented-result.json)

## 2026年12月28日 0:00 JST

公開DBの7辞書を0時に集計した。言海は語義付き34,217／39,409項目で、残り5,192。節用集v161の6見出しを23:59に公開し、育徳財団本の公開総数は6,635。原画校訂の対象7,752朱点のうち、隔離で5,876見出しを登録し982件を保留した。 [0時の7辞書進捗](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261228-0000.md) [公開DBの計数証拠](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-source-proof-20261228-0000.json)

## 2026年12月27日 23:58 JST

辞林23項目・26語義と下學集25見出しの公開を確認した。48項目の匿名詳細を隔離側と照合し、通常検索で全件取得した。新たに照合した出典・登録済みID・分類標を反映し、5,532コマの既存OCRから次の確認一覧を1.49秒で更新した。 [公開48項目の照合結果](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-jirin-kagaku48.json) [未処理の確認一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-2355/summary.json)

## 2026年12月27日 23:53 JST

育徳財団本節用集91〜93コマの「樒」「荵」「篠」「尸位」「子教」「鵐」を隔離登録した。前版の9,622件を保持し、`scripts/verify-editorial 161 --since 160` で6見出しと10,912詳細を確認した。 [v161の判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-161/review.json) [登録と差分検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-http-delta-v161.json)

辞林465・497コマの23項目・26語義を隔離登録した。「大工」「單騎」「單元」は二つの語義と原本の語義番号を別々に保持し、26語義すべてを匿名で検索した。「大君」は拡大画像で「借用」の借を確認した。 [試験・登録・匿名検索・画面](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-jirin-465-497)

下學集63・64・74コマでは「通草」「熟艾」「當歸」「青海苔」など24見出しを隔離登録した。「蔑如」は傍訓の画像矩形が隣の既存出典に掛かるため、大字の範囲を確認して見出しを別に登録した。25見出しの匿名検索と画面を確認した。77コマで、近くにOCR見出し枠も照合済み出典も見つからない朱点は1,220箇所。 [24見出しの入稿判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-kagaku-unlinked-63-64-74.json) [蔑如の入稿判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-kagaku-betsujo.json) [既存出典との比較](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-63-64-74/betsujo-coordinates.png) [77コマの再集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-layout/whole-volume-triage-summary-v5.json)

色葉字類抄の28見出しは公開済み。匿名で全詳細を取り直し、隔離側と一致し、通常検索で引けることを確認した。 [公開28見出しの検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-iroha28.json)

## 2026年12月27日 23:42 JST

大日本国語辞典第一・二巻の25項目・30原語義は、公開詳細と通常検索が隔離側と一致した。競合箇所では「皎然」に誤って付いた「宗派の元祖。」を「敎祖」へ戻した。「以呂波譬」は段をまたぐ「次條に同じ。」を復元し、別位置の「以呂波假名」を登録した。「下官」は旧IDと代名詞の語義番号を維持し、原本の別位置にある名詞の語義を追加した。旧3項目の全文・出典・語形は退避し、隔離DBで5詳細・6語義の検索を確認した。 [25項目の公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-dain25.json) [訂正と追加の原画像判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/review-dain-reconciliation.json) [旧3項目の退避元](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-1-2/old-snapshots.jsonl) [隔離側の5詳細・文書・語形](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-1-2/reconcile-fresh.jsonl)

色葉字類抄の上95・中108・下116コマから28見出しを隔離登録し、匿名検索と画面を確認した。「瑞祥」の傍訓と隣の「水濕」は、原画像の字形と座標を見直して出典範囲を分けた。「重點付」「諸社付」は分類標として記録し、原字・境界が不確かな6候補を保留した。 [入稿判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-cloud-iroha-95-108-116.json) [試験・隔離検索・画面表示](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-iroha-95-108-116) [分類標の判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-iroha-95-108-116/sections.json)

## 2026年12月27日 23:32 JST

下學集21見出しと節用集v160の21見出しは23:29に公開された。匿名の公開詳細が隔離DBと一致し、42件すべてを通常検索で取得できた。 [公開42項目の照合結果](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-kagaku-setsuyo42.json)

大日本国語辞典第一・二巻の25項目・30原語義を隔離登録し、匿名の詳細と見出し・読み・原語義検索、画面表示を確認した。3候補のうち「下官」は同じ表記・読みの別の原文項目と競合。「敎祖」「以呂波假名」は別の見出しに誤って付いたOCR範囲と重なる。3箇所の既存IDと出典を記録した。 [入稿判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-cloud-dain-1-2.json) [試験・隔離検索・画面表示](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-1-2) [既存項目との競合記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain-1-2/overlap-proof.json)

## 2026年12月27日 23:27 JST

下學集の46・49・58コマで「屬纊」「飢饉」「造作」など21見出しを確定し、元画像・朱点・座標を添えて隔離登録した。14見出しは原画像で確かめた傍訓でも引ける。試験・適用・再実行の21 IDと匿名API・画面表示をすべて照合した。77コマの朱色成分を記録済み出典と再照合し、近くにOCR見出し枠も確認済み出典もない箇所は1,245になった。 [入稿判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-kagaku-unlinked-46-49-58.json) [隔離登録と検索・画面](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-46-49-58) [77コマの再集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-layout/whole-volume-triage-summary-v4.json)

節用集の88〜90コマで「明惠上人」「新羅國」「東勝身洲」など21見出しを隔離登録した。切り出しを延ばし、朱線が及ぶ末字まで確認できた10見出しを含む。「鵃」は原画像の傍訓「ミサゴ」でも検索できる。`scripts/verify-editorial 160 --since 159` で21見出し・22検索・10,906詳細を照合した。 [確定判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/setsuyo-160/review.json) [v160の適用記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-applied-v160.json) [差分検索の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-http-delta-v160.json)

## 2026年12月27日 23:15 JST

下學集27・32・34・56・57コマの35見出しと、節用集v158・v159の14見出しが公開された。49件すべての匿名詳細が隔離側と一致し、通常検索でも確認した。節用集v159は差分検証で7見出し・9検索と10,885詳細を照合した。 [49項目の公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-kagaku-setsuyo49.json) [下學集34・56・57コマの判定表](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-kagaku-unlinked-34-56-57.json) [節用集v159の匿名検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-http-delta-v159.json)

下學集32コマの旧OCR「鮎」は原画像で「鯖」と判明した。旧IDのまま鯖・サバに訂正し、別位置の鮎を新しいIDに登録した。鐘樓は28・56コマの両方で原字と「シユロウ」を確認し、既存IDに二つの出典を保持した。計3詳細の隔離検索を確認。旧詳細・文書・語形は訂正記録に保持し、本番で照合するため確定側の3詳細も書き出した。 [魚名2項の原画像](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-27-32/ayu-conflict.jpg) [鯖・鮎の訂正記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-fish-correction/replayed.json) [鐘樓の照合記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-shorou/replayed.json) [隔離側の3詳細・文書・語形](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-corrections-fresh-20261227-2314.jsonl)

## 2026年12月27日 23:02 JST

23時の公開DBから7辞書の公開数、校訂・保留、残件を集計した。隔離側の定時集計はv157。集計後に節用集82・83コマの7見出しをv158で登録し、指定の差分検証で7見出し・9検索と10,878詳細を確認した。 [23時の7辞書進捗](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261227-2300.md) [公開DBの計数証拠](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-source-proof-20261227-2300.json) [v158の登録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-applied-v158.json) [v158の匿名検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-http-delta-v158.json)

色葉字類抄31見出しと下學集53・60コマの18見出しは公開の匿名APIで全詳細と見出し検索を照合した。下學集27・32コマのOCR未対応の朱点では、14見出しを追加で隔離登録した。「鮎」は隔離側に同じ表記・傍訓があったため重ねて登録せず保留した。 [49項目の公開側確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-iroha-kagaku49.json) [27・32コマの入稿判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-kagaku-unlinked-27-32.json) [試験・登録・再実行](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked-27-32)

## 2026年12月27日 22:55 JST

下學集53・60コマで、朱点に対応するOCR見出し枠が見つからなかった20箇所をCloudとMacで再照合した。「鼎」「漿粉」「獨鈷」など原画像で確定した18見出しを隔離登録し、匿名検索・詳細・画面を照合した。OCR引用欄を空にして原画像の座標とハッシュを保持した。既登録の画像範囲や出典コマの不一致を試験登録で拒否できることも確認した。 [原画像判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked/decisions.json) [登録入力](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/proposed-kagaku-unlinked.json) [試験](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked/full-preview.json) [登録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked/applied.json) [再実行](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked/replayed.json) [匿名API](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-kagaku-unlinked/anonymous-http.json)

第三〜五巻の大日本国語辞典17項目と下學集22見出しをDotが公開した。Codexは39詳細を公開側から取り直し、隔離側との完全一致と通常の見出し検索39件を確認した。 [39項目の公開側確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/public-dain-kagaku39.json)

## 2026年12月27日 22:48 JST

色葉字類抄の31見出しと下學集の22見出しを隔離登録し、53件の匿名検索と画面表示を検証した。「上戶」と「巡行」、「資具」と「車賃」、「浴屋」と「休所」はそれぞれ元のOCR枠を分けて出典を保存した。 [色葉字類抄の判定・登録・再実行・匿名API](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-iroha) [色葉字類抄の登録入力](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-cloud-iroha-2.json) [下學集の判定・登録・再実行・匿名API](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-layout) [下學集の登録入力](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-kagaku-layout.json)

下學集の判定対象77コマを原画像から一括検査した。朱色の連結成分3,343箇所のうち1,197箇所は一つのOCR見出し枠に対応し、1,321箇所は周囲に対応するOCR見出し枠が見つからなかった。章標、字形比較、注記を含むため、成分数から語数は推定しない。 [全巻の画像検査](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-layout/red-mark-audit.json) [照合の内訳](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/kagaku-layout/whole-volume-triage-summary.json)

節用集v157の13見出しはDotが公開した。Codexも公開の匿名APIで13件の詳細を取り直し、隔離側との完全一致と見出し検索を確認した。 [節用集の公開側確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-setsuyo/public-http.json)

## 2026年12月27日 22:38 JST

大日本国語辞典第三〜五巻の20候補をCloudから受け取り、Macで本文範囲と次見出しを検証した。17項目・19原語義を隔離登録し、匿名取得・検索・画面表示を確認。3候補は改列先・細字などを保留した。 [Cloud判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain/decisions.json) [判定表](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-cloud-dain.json) [試験](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain/preview.json) [登録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain/applied.json) [再実行](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain/replayed.json) [匿名API](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain/anonymous-http.json) [画面の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-dain/frontend.json)

未登録を想定した同じ63キーのID・抽出キー照合は、旧結合の6秒の打ち切りに対して、索引版は5回の中央値0.51ミリ秒。実際に登録した63件での重複判定と出典重複判定は、索引の追加前後で一致した。 [ID照合の比較](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dense-identity-key-benchmark.json) [実データの判定結果](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dense-dedup-profile-after.json)

## 2026年12月27日 22:31 JST

節用集の朱点24箇所をCloudとMacで照合し、13見出しを隔離登録した。78コマの「安名尊」は画像範囲を広げて末字まで確かめた。未確定の読みは空欄で保持。 `scripts/verify-editorial 157 --since 156` は13見出し・19検索と10,871詳細を照合して成功した。 [Cloud判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-setsuyo/decisions.json) [Macの照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-setsuyo/review.json) [v157の登録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-applied-v157.json) [v157の匿名検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-http-delta-v157.json)

Dotが辞林の20項目を公開し、対応する未校訂候補を昇格済みにした。Codexは20詳細を公開側から取り直し、見出し・語義検索を全件照合した。 [辞林20項目の公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-jirin-registration/public-http.json)

## 2026年12月27日 22:24 JST

辞林454・462コマの24候補を `codex exec --cloud` で校訂した。Macで原寸の画素・元OCR・次見出し・既存項目を再照合し、20項目・20原語義を隔離登録した。「存分」の品詞は原文どおり「名、副」。4候補は見出し・語義の確定に必要な字や境界を保留した。 [Cloud判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-jirin-decisions.json) [判定表](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-jirin-registration/approved.json) [試験](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-jirin-registration/preview.json) [登録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-jirin-registration/applied.json) [再実行](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-jirin-registration/replayed.json) [匿名API](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/cloud-jirin-registration/anonymous-http.json)

## 2026年12月27日 22:16 JST

大日本国語辞典17項目・21語義、色葉字類抄34見出し、下學集12見出しを原画像から隔離登録した。以前に公開を確認した17項目とは別の候補。63項目の実際の匿名詳細・検索と画面表示を確認した。Dotへの公開反映用記録は、判定表と同じSHA-256の試験・登録・再実行を保持する。 [原画像校訂の判定表](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/approved-dense.json) [試験](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dense-final-preview.json) [登録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dense-applied.json) [再実行](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dense-replayed.json) [匿名API](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dense-http.json) [画面の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dense-frontend.json)

22:18にDotが63項目を公開し、同じ出典の未校訂候補を昇格済みにした。Codexは公開の匿名APIから63件の詳細を再取得し、隔離DBとの完全一致と通常の見出し検索63件を確認した。 [公開APIの再照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/dense-public-http.json) [登録後の残件](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/after-dense/summary.json)

節用集52コマの候補 `3439535_52_marker_3660_892_48_28` は原字を再保留し、隔離DBから取り下げた。初回v90の公開反映に含まれた公開ID `1106844260779776126` はDotが取り下げ、匿名APIの検索・詳細応答で反映を確認した。「木槿」直後の「槿」`402934345573832961` は登録を維持する。取り下げ対象の詳細SHA-256は `3563e75dad379aedf373634f2c75dbf4c7689dcef9b27e529b916afe793bd49f`。隔離側は対象の詳細・検索文書・検索語形を保存した。 [再保留の原画像範囲と初回判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-setsuyo-glyph-reopened-v90-fix.json) [公開側の照合記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-setsuyo-52-withdrawal-v91.json) [隔離DBの取り下げ記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-applied-v90-fix.json)

## 2026年12月27日 22:00 JST

7辞書の照合済み・公開登録・保留・残件を集計した。辞林は273コマ左まで8,239／32,581候補を照合済み。言海・節用集の隔離DBはv156までの検証を反映。 [22時の7辞書進捗](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261227-2200.md)

Dotが大日本・色葉・下學の確定17項目を公開DBに反映した。Codexは匿名HTTPで全17詳細と見出し検索を照合し、隔離DBと一致することを確認した。 [公開側の検証記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/facsimile-public-http.json)

## 2026年12月27日 21:57 JST

大日本国語辞典6項目6語義、色葉字類抄9見出し、下學集2見出しを原画像で照合し、隔離DBへ一括登録した。17項目の匿名HTTPで見出し・読み・登録語義を確認した。色葉中巻の「植物付」と下巻の「動物付」は分類見出しとして出典を保存し、独立見出しの校訂対象から除いた。下學集2項目の注文の境界と、色葉の一部の傍訓・参照先を保留した。 [17項目の匿名検索と詳細](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/facsimile-http.json)

公開候補と既存の原OCR5,532コマを照合し、4,495コマの作業一覧を2.38秒で作成した。選んだ5コマの同じ50箇所で画像展開を一度ずつにまとめ、切り出しは中央値3.10秒から0.40秒。画素は50箇所すべて一致した。 [辞書別の校訂対象](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/latest/summary.json) [切り出しの計測](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/sample-cards/proof.json)

言海v155・156と節用集v155は40項目を隔離登録し、言海の旧OCR31 IDについて元の全文、134引用、検索文書と語形を保存した。Dotの現在の言海公開件数は、22時の定時集計で照合する。 [既存項目と旧IDの検証](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-v156-work/archive-proof.json)

## 2026年12月27日 21:16 JST

言海39,409索引を一括で照合し、公開語義がない5,355索引すべてを原OCRの出典に対応付けた。元の保留60件は隔離候補DBにDotが54件、Codexが6件を登録した。範囲に差があった「節」「反故」「含」の3索引は候補を一件ずつ集計し、原OCR範囲の両案を保留記録に保存した。残る校訂5,298項目は、境界に差があるものから確認する。 [全索引・原OCR引用の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-genkai-whole-index-20261227/final/proof.json) [本文範囲の優先照合一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-genkai-whole-index-20261227/final/shared-review-priority.jsonl)

「歩（あるく）」は91コマの本文「あゆむニ同ジ。アリク。」を隔離DBの索引へ追補した。旧OCR「ある」からの転送と旧全文・6引用・語形を保存し、`scripts/verify-editorial 154 --since 153` で匿名検索と10,787詳細を照合した。 [隔離登録後の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-combined-verification-v154.json)

21:18のローカル検索版に6辞書の見出し候補42,586件を収録した。うち35,386件は本文候補付き。未解析の原OCR領域47,742件も検索できる。言海など各辞書で検索と原本リンクをChromeで確認した。 [未校訂OCR検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-whole-candidate-search-20261227/search-2118.html)

## 2026年12月27日 21:00 JST

7辞書の照合済み・公開登録・保留・残件を集計した。辞林は273コマ左まで8,239／32,581候補を照合済み。言海・節用集の隔離DBはv153までの検証を反映。 [21時の7辞書進捗](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261227-2100.md)

## 2026年12月27日 20:53 JST

全巻の機械構造化を先に進める。Codexは言海の索引と本文候補の一括対応を担当する。Dotは辞林・大日本国語辞典と、色葉字類抄・節用集・下學集の版別抽出を継続。言海はDotが作成した1,757索引の近傍OCRを引き継ぎ、出典枠が確かめられる追加候補を同じ索引IDで数える。類聚名義抄は固定版の既存データを使う。

## 2026年12月27日 20:49 JST

辞林301〜320コマの優先候補28件を原画像で照合し、出典が確定した25項目28語義を隔離登録した。公開・隔離DBの既存項目との衝突は0件。原画像の12コマから28箇所を2.03秒で切り出した。登録本体は22項目で5.60秒、二義のある3項目で1.16秒。匿名HTTPで25詳細・25見出し検索・28語義検索を確認し、画面で原文と出典を照合した。「左翼」「三絃」「三台」は語義番号を保存した。「蹉跎」「山氣」「三省」は境界または参照先を保留した。個別照合のため全頁照合済みの数には加えない。 [原画像・登録・検索の検証記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-jirin-bulk-301-320-20261227/proof.json)

## 2026年12月27日 20:35 JST

辞林56,670候補の歴史系UniDic照合を4.39秒で再現し、追加の構造判定を1.76秒で実行した。優先照合2,301件、難読・語彙の再確認16,368件、見出し・語義境界の再確認38,001件。優先照合から公開・隔離DBの既存項目と一致する候補1,047件を除外し、原画像を確認する1,254件の一覧を保存した。

「權化」「顧慮」「瑚璉」の原文語義を隔離DBで登録した。同じ3件のロールバック試験は一括が中央値0.78秒、1件ずつが1.81秒。実登録は0.81秒で、同一バッチを再実行して詳細と検索の一致も確認した。原画像と登録結果の再照合で見つかった誤登録は0／3。各10件の小標本では、画像照合1分あたりの新規登録はUniDic優先順1.33件、コマ順2.45件だった。先に既存照合を行う処理を追加した。 [辞林の計測と検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-jirin-bulk-281-286-20261227/benchmark.md)

## 2026年12月27日 20時台の辞林の分担変更

歴史系UniDicとの一括照合結果から、原本で確認する候補を選ぶ。原画像で見出し、読み、語義末、次項の頭を確認し、確定項目をまとめて登録する。一括照合による個別確認と全頁照合の完了数は別の指標として記録する。Codexは281〜286コマから各10候補を比較し、上記3 IDの隔離登録を担当する。Dotの候補にもあった「御物（ごもつ）」はDotへ引き継ぐ。「蠱惑」は同じ出典の既存ID `58200928229052652` を確認した。

v150〜152で言海62項目62語義と節用集4見出しを隔離登録した。言海「力士」に混入した傍訓「ロクシヤク」は「力者」の「陸尺」に戻した。隔離DBの登録数は言海3,695、節用集5,820。v152の匿名検索6照会と詳細10,767件を確認した。 [登録と検索の検証記録](evidence/editorial-registration-20261226.json)

## 2026年12月27日 20:00 JST

7辞書の照合済み・公開登録・保留・残件を集計した。辞林は273コマ左まで8,239／32,581候補を照合済み。言海・節用集の隔離DBはv152までの検証を反映。 [20時の7辞書進捗](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261227-2000.md)

## 2026年12月27日 19:39 JST

| 対象 | 隔離DBの登録済み／対象 | 公開反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,633／9,012 | 3,580 | 5,379 |
| 育徳財団本節用集 | 5,816／7,752 | 5,816 | 1,042 |

v149で言海608コマの旧OCR4件を8項目8語義に分けた。「落着」に混入した欄外の柱「らくち」は、旧引用37箇所の一つとして履歴に残した。「羅紗」の蘭語注は二つの原本枠の文字列と出典をそれぞれ確認した。匿名検索13照会、詳細10,673件、前版の詳細10,661件の一致を確認。旧4 IDからの転送も照合し、画面表示の失敗は0件だった。 [登録と検索の検証記録](evidence/editorial-registration-20261226.json)

## 2026年12月27日 19:35 JST

| 対象 | 隔離DBの登録済み／対象 | 公開反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,625／9,012 | 3,580 | 5,387 |
| 育徳財団本節用集 | 5,816／7,752 | 5,816 | 1,042 |

v147で同じ見出しと確認した言海の旧OCR21件を索引へ統合し、22語義を登録した。旧IDの全文・引用72箇所・検索文書・語形を保存し、旧IDからの転送も確認した。v148で「來意」の既存索引IDを保ったまま、混入していた「雷雨」の本文を別の索引に戻した。旧引用6箇所を3箇所ずつに分け、双方の語義検索と相互参照を検証した。v148の詳細10,661件を確認し、前版の詳細10,659件はすべて一致した。画面表示の失敗は0件。 [登録と検索の検証記録](evidence/editorial-registration-20261226.json)

Dotが19:28に公開反映した旧IDの転送14件と、19:30に公開反映した言海27項目・節用集6見出しを再照合した。公開DBの匿名権限で47詳細・47検索・14転送を確認した。19:30の一括HTTP検証はレート制限429により未完で、匿名権限の検索・詳細はすべて一致した。 [公開反映の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-dot-v144-v146-verified-20261227-1930.json)

## 2026年12月27日 19:29 JST

| 対象 | 隔離DBの登録済み／対象 | 公開反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,603／9,012 | 3,539 | 5,409 |
| 育徳財団本節用集 | 5,816／7,752 | 5,810 | 1,042 |

v146で言海608〜609コマの27項目30語義と、節用集67〜70コマの「赴」「鰒」「塵」「昏鐘鳴」「尓來」「苺」を隔離登録した。55候補の保留理由を記録し、うち25候補は既存OCRの引用と原画像上で重なった。匿名検索37照会と詳細10,617件を検証し、前版の10,584件はすべて一致した。画面表示の失敗は0件。 [登録と検索の検証記録](evidence/editorial-registration-20261226.json)

Dotが19:20に公開反映した349件の公開詳細は、隔離DBと照合作業の記録にすべて一致した。言海は既存索引261項目に282語義を追補し、節用集は88見出しを追加した。公開DBの件数は624,658から624,746となり、従来公開済みの照合対象9,032件の詳細は一致した。 [公開前後の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-dot-v144-verified-20261227-1920.json)

## 2026年12月27日 19:19 JST

| 対象 | 隔離DBの登録済み／対象 | 公開反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,576／9,012 | 3,278 | 5,436 |
| 育徳財団本節用集 | 5,810／7,752 | 5,722 | 1,048 |

v145で旧OCR3件を「夜」と自動詞「よる」、「來年」と「雷鳥」、「狼煙」と「廊下」の6項目9語義に分けた。旧引用23箇所、全文、検索文書、語形を保存し、旧IDからの転送と各項目の検索を確認した。匿名検索19照会と詳細10,584件を検証。前版の詳細10,575件はすべて一致し、画面表示の失敗は0件。 [登録と検索の検証記録](evidence/editorial-registration-20261226.json)

「老臣」「老人」には別の旧OCRで「浪士」の本文が混入していた。3見出しにわたる引用を再照合する。「來意」「雷雨」は前者が既存索引に紐付いており、専用の手順で出典を分ける。

## 2026年12月27日 19:14 JST

| 対象 | 隔離DBの登録済み／対象 | 公開反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,570／9,012 | 3,278 | 5,442 |
| 育徳財団本節用集 | 5,810／7,752 | 5,722 | 1,048 |

v144で同一見出しと確認した言海の旧OCR14件を索引に統合し、校訂済み15語義を登録した。旧14 IDの全文・引用38箇所・語義15件・検索文書・語形を保存し、各旧IDから索引項目に転送できることを確認した。「老女」は607コマ末の「侍女ノ長タル」と608コマ冒頭の「職。」を両方の出典に結んだ。匿名検索26照会と詳細10,575件を検証し、前版の詳細10,547件はすべて一致した。画面表示の失敗は0件。 [登録と検索の検証記録](evidence/editorial-registration-20261226.json)

既存OCRと重なる残り5件は、見出し間の引用の帰属を再照合中。「夜」と自動詞「よる」、「來年」と「雷鳥」、「狼煙」と「廊下」、「老臣」と「老人」、「來意」と「雷雨」を原本上で区切る。

## 2026年12月27日 19:10 JST

| 対象 | 隔離DBの登録済み／対象 | 公開反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,556／9,012 | 3,278 | 5,456 |
| 育徳財団本節用集 | 5,810／7,752 | 5,722 | 1,048 |

v143で言海23項目25語義と、節用集の「昇」「祭」「設」「劒」を隔離登録した。「與力」は助勢と附屬の兵士の二義を分け、用例「神佛ノ―」を二列の出典に結んだ。札記の原字や既存引用との重なりが残る61候補を保留した。匿名検索32照会、詳細10,547件、前版の詳細10,520件の一致を確認。画面表示の失敗は0件。 [出典と検索の照合](evidence/editorial-registration-20261226.json)

辞林の「國憲」「古金」「哭聲」「獄則」「國定」は、Dotが追補した原文語義5件と、公開DBの元OCR範囲・匿名詳細・語義検索が一致した。見出し数は既存の5件として一度だけ数えた。 [公開語義の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-jirin-5-senses-confirmed-20261227-1900.json)

## 2026年12月27日 19:00 JST

7辞書の照合済み・公開登録・保留・残件を集計した。辞林は267コマ右まで8,011／32,639候補を照合済み。言海・節用集の隔離DBはv142までの検証を反映。 [19時の7辞書進捗](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261227-1900.md)

## 2026年12月27日 18:59 JST

| 対象 | 隔離DBの登録済み／対象 | 公開反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,533／9,012 | 3,278 | 5,479 |
| 育徳財団本節用集 | 5,806／7,752 | 5,722 | 1,052 |

v142で言海603〜605コマの34項目35語義と節用集61コマの「酴醾」「麦門冬」を隔離登録した。言海「世繼」の二義を分け、各語義に続く「繼嗣」「嗣子」の原画像を示した。字形や注記の帰属が未確定の21候補は保留した。匿名検索48照会と詳細10,520件を検証し、前版の10,484件はすべて一致した。辞書画面の表示エラーは0件。 [登録と検索の検証記録](evidence/editorial-registration-20261226.json)

## 2026年12月27日 18:52 JST

| 対象 | 隔離DBの登録済み／対象 | 公開反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,499／9,012 | 3,278 | 5,513 |
| 育徳財団本節用集 | 5,804／7,752 | 5,722 | 1,054 |

v140で言海595〜599コマの33項目36語義と節用集53〜56コマの10見出しを隔離登録し、28候補を保留した。節用集の「右兵衛尉」は、原表記「―尉」と親見出し「右兵衛」の両方を出典に結んだ。匿名検索49照会と詳細10,448件を検証した。[出典と検索の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-reference-search-v140.json)

v141で言海600〜602コマの31項目32語義と節用集57〜60コマの「暖簾」「廻廊」「茱萸」「掛落」「誤」を隔離登録し、37候補を保留した。`scripts/verify-editorial 141 --since 140` で匿名検索47照会と詳細10,484件を確認した。前版の10,448件はすべて一致し、辞書画面の表示エラーは0件だった。[登録と検索の検証記録](evidence/editorial-registration-20261226.json)

## 2026年12月27日 18:33 JST

| 対象 | 隔離DBの登録済み／対象 | 公開反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,435／9,012 | 3,278 | 5,577 |
| 育徳財団本節用集 | 5,789／7,752 | 5,722 | 1,069 |

v138で言海28項目31語義、節用集4見出しを隔離登録した。言海の保留「百」「百箇」「文籍」は、語義番号・用例の終端・本文を拡大原画像で確認した。節用集52コマの「工部」「尚書」の2枠は、既存「木工頭」の注記と一致したため独立見出しの対象から除外した。26候補は字形などの理由で保留した。匿名検索39照会と全10,384件の詳細を検証し、前版10,352件は一致した。 [v138の出典と検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-reference-search-v138.json)

v139で言海591〜595コマの旧OCR7件を14項目18語義に分けた。「休」は自動詞と他動詞を区別し、「彌帆」と「八百」は同音の別項とした。「山瀨」に紛れた「バウフウ」は「山芹」の防風の傍訓として保持した。旧引用42箇所、旧語義8件、検索文書・語形を旧IDとともに保存し、出典と転送先を確認した。匿名検索22照会、詳細10,405件、前版との一致10,384件。画面表示の失敗は0件。 [旧引用と検索の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-reference-search-v139.json) [公開反映用の7組](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-public-partition-queue-v139.json)

## 2026年12月27日 18:16 JST

| 対象 | 隔離DBの登録済み／対象 | 公開反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,393／9,012 | 3,278 | 5,619 |
| 育徳財団本節用集 | 5,785／7,752 | 5,722 | 1,075 |

v137で言海31項目34語義、節用集6見出しを原画像座標付きで追加し、27候補の保留理由を記録した。言海「屋久杉」は590コマ末の「幹、」から591コマ冒頭の「葉、」へ続き、サツマスギを挙げる本文末まで両コマの出典を保存した。節用集は「輔車」「銅」「継」「攫」「鴉」「憫」を確認した。

`scripts/verify-editorial 137 --since 136` で匿名検索48照会と全10,352件の詳細を確認した。前版の10,315件は一致し、辞書画面の表示エラーは0件。 [出典と検索の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-reference-search-v137.json)

辞林は262コマ左頁まで7,788／32,639候補を原画像と照合した。262コマ左頁の訂正6件を元記録と照合し、うち新たに保留になった4件を一回ずつ数えた。Dotが公開した15見出しの出典・匿名検索を確認した。訂正対象6件は今回の公開15見出しに含まれない。 [辞林の公開照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-jirin-15-headings-confirmed-20261227-1810.json) [訂正記録の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-jirin-262-amendments-audit-20261227.json)

## 2026年12月27日 18:09 JST

| 対象 | 隔離DBの登録済み／対象 | 公開反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,362／9,012 | 3,278 | 5,650 |
| 育徳財団本節用集 | 5,779／7,752 | 5,722 | 1,081 |

v136で言海585〜588コマの22項目23語義を隔離登録した。「股」と「百」は同じ読みの別項で、「百」は語義番号と用例の境界を保留した。「物忘」の遺忘・健忘を原画像の各列に結び、「百日」は日数と祝いの二義を分けた。節用集44〜45コマでは「唆」「賊」「蜆」「聳」を原画像座標付きで追加した。言海と節用集の29候補は保留理由を記録した。

`scripts/verify-editorial 136 --since 135` で匿名検索37照会と全10,315件の詳細を9秒で照合した。前版の10,289件は一致し、辞書画面の表示エラーは0件。 [原文・出典・検索の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-reference-search-v136.json) [公開側の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-public-cohort-v136.json)

## 2026年12月27日 18:00 JST

7辞書の照合済み・公開登録・保留・残件を集計した。辞林は261コマ左まで7,778／32,639候補を照合済み。言海・節用集の隔離DBはv135までの検証を反映。 [18時の7辞書進捗](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261227-1800.md)

## 2026年12月27日 17:58 JST

| 対象 | 隔離DBの登録済み／対象 | 公開反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,340／9,012 | 3,278 | 5,672 |
| 育徳財団本節用集 | 5,775／7,752 | 5,722 | 1,085 |

v134で言海582〜584コマの18項目20語義を隔離登録した。「夢想」と「元金」の二義を分け、「望潮」の用例を閉じ括弧まで出典に結んだ。「木犀」「本立」は本文または用例の未確定字を保留。匿名検索22照会と全10,281件の詳細を確認した。 [言海の原文語義・検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-reference-search-v134.json)

v135で節用集40〜43コマの「手繦」「醬」「大槩」「摺」「爛」「碎」「剽」「續隨子」を隔離登録し、残る33候補の保留理由を記録した。 `scripts/verify-editorial 135 --since 134` は匿名検索8照会と全10,289件の詳細を検証し、前版の10,281件は一致した。v134とv135とも画面表示の失敗0件。 [節用集の出典と検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-reference-search-v135.json) [公開側の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-public-cohort-v135.json)

v128以降の累計は言海62項目69語義、節用集43見出し。v127の詳細10,182件はすべてv135と一致した。旧2 IDは匿名APIと辞書画面から確認した。 [v128〜135の照合記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-progress-v128-v135-20261227.json)

## 2026年12月27日 17:50 JST

| 対象 | 隔離DBの登録済み／対象 | 公開反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,322／9,012 | 3,278 | 5,690 |
| 育徳財団本節用集 | 5,767／7,752 | 5,722 | 1,093 |

v132で言海579〜581コマの20項目21語義を隔離登録した。「召物」「食物」の併記を両方の出典で保持し、貴人の飲食衣服と衣服の敬称の二義を分けた。「目安方」は隣列に続く本文末まで出典をつないだ。残る4候補は字形や語源注の範囲を保留した。 `scripts/verify-editorial 132 --since 131` で匿名検索27照会と全10,253件の詳細を検証した。前版の10,233件は一致。 [言海の原文・出典・検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-reference-search-v132.json)

v133で節用集35〜37コマの「紙」「兜」「間絹」「嚼」「嚙」「奸」「旁」「拷」「餝」「葉」を隔離登録した。35〜39コマの残る46候補には保留理由を記録した。 `scripts/verify-editorial 133 --since 132` は匿名検索10照会と全10,263件の詳細を検証し、前版の10,253件は一致。v132とv133は画面表示の失敗0件。 [節用集の出典と検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-reference-search-v133.json) [公開側の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-public-cohort-v133.json)

辞林は260コマ左頁まで7,767／32,639候補を原画像と照合し、照合残は24,872件。公開側で新規25見出しの出典と検索を確認し、その25見出しに含まれる5項目への原文語義追補を照合した。語義追補は見出しの増分に含めていない。 [25見出しの公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-jirin-25-headings-confirmed-20261227-1737.json) [5語義の公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-jirin-5-senses-confirmed-20261227-1746.json)

## 2026年12月27日 17:38 JST

| 対象 | 隔離DBの登録済み／対象 | 公開反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,302／9,012 | 3,278 | 5,710 |
| 育徳財団本節用集 | 5,757／7,752 | 5,722 | 1,103 |

v130で言海577〜578コマの21項目25語義を隔離登録した。器具と判断を表す二つの「めがね」は別IDで収録し、「名匠」「命數」「名簿」「妻子」はそれぞれ二義を分けた。「目方」の別表記は一字を保留。 `scripts/verify-editorial 130 --since 129` は匿名検索28照会と全10,217件の詳細を検証し、前版の10,196件は一致した。 [原文と検索の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-reference-search-v130.json)

v131で節用集30〜34コマの16見出しを隔離登録した。33コマの「―助」「―允」は「掃部助」「掃部允」で引け、原表記・親見出し「掃部」・朱点の座標が残ることを確認した。朱引きの扱いや字形を決められない54候補を保留した。 `scripts/verify-editorial 131 --since 130` で匿名検索16照会と全10,233件の詳細を検証し、前版の10,217件は一致した。v130、v131とも画面表示の失敗は0件。公開反映待ちは言海24項目と節用集35見出し。 [原表記と匿名検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-reference-search-v131.json) [公開側の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-public-cohort-v131.json)

辞林は259コマ左頁まで7,724／32,639候補を原画像と照合した。Dotが追補した「後架」「口氣」「工錢」「公選」「公德」「紅暾」の6語義は、版面の根拠となる原OCRの位置、既存語形、匿名検索を照合した。 [辞林の6語義の公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-jirin-6-senses-confirmed-20261227-1727.json)

## 2026年12月27日 17:26 JST

| 対象 | 隔離DBの登録済み／対象 | 公開反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,281／9,012 | 3,278 | 5,731 |
| 育徳財団本節用集 | 5,741／7,752 | 5,722 | 1,119 |

v129で言海560コマの「御鬮」「御首」「御髮」を隔離登録した。「御鬮」に混入していた「首」「頭」の傍訓を「御首」に戻し、二つの「みぐし」は語義と用例の範囲を分けた。旧2 IDの詳細・検索文書・語形を保存し、旧引用11箇所と旧IDからの検索先を照合した。公開側の旧記録も照合済みで、公開反映の際は傍訓を共有する2組をまとめて扱う。 `scripts/verify-editorial 129 --since 128` で全10,196件の詳細と匿名検索6照会を検証した。前版の10,191件は一致し、画面表示の失敗は0件。 [原画像の判定](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-review-v128-genkai-p560-20261227.json) [旧引用と検索の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-reference-search-v129.json) [公開反映用の引き継ぎ](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-public-partition-queue-v129.json)

辞林は258コマ左頁まで7,694／32,639候補を原画像と照合した。公開34,196見出しに含まれるDotの新規48見出しと、既存項目に追補された短い原文語義44件・語義抜粋33件を、公開側の詳細・原OCRの位置・匿名権限の検索で照合した。図版だけで保留した候補や後続の語義・用例は引き続き校訂する。 [辞林の公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-jirin-125-confirmed-20261227-1717.json)

## 2026年12月27日 17:18 JST

| 対象 | 隔離DBの登録済み／対象 | 公開反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,278／9,012 | 3,278 | 5,734 |
| 育徳財団本節用集 | 5,741／7,752 | 5,722 | 1,119 |

v128で節用集24〜29コマから「輪補繪」「莞」「拔」「墥」「嗚呼物」「杖」「進膳折敷」「頷」「覆」を原画像の朱点と座標付きで隔離登録した。34候補は原字、朱引きの扱い、注記との境界などの理由を記録して保留した。 `scripts/verify-editorial 128 --since 127` で9見出しを匿名検索し、全10,191件の詳細を確認した。前版の10,182件は一致し、画面表示の失敗は0件。公開DBの登録済み9,000項目と前項32件は隔離側と一致し、節用集19見出しが公開反映待ち。 [原画像の判定](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-review-v127-setsuyo-p24-p29-20261227.json) [登録後の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-combined-verification-v128.json) [公開側の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-public-cohort-v128.json)

## 2026年12月27日 17:04 JST

| 対象 | 隔離DBの登録済み／対象 | 公開反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,278／9,012 | 3,278 | 5,734 |
| 育徳財団本節用集 | 5,732／7,752 | 5,722 | 1,128 |

v127で節用集19〜22コマの「問」「螳」「嘉魚」「得替」「獨吟」「共惠行」「轟」「透」「聽叫」「別金」を隔離DBに登録した。19〜23コマの保留9候補は原字や見出し境界を保留した。 `scripts/verify-editorial 127 --since 126` は14秒で匿名検索10照会と詳細10,182件を検証し、前版の詳細10,172件は一致した。画面表示の失敗は0件。公開側ではv126までの9,000項目と前項32件が隔離側の詳細と一致した。 [原画像の判定](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-review-v126-setsuyo-p19-p23-20261227.json) [一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-combined-verification-v127.json) [公開側の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-public-cohort-v127.json)

## 2026年12月27日 17:00 JST

7辞書の照合済み・公開登録・保留・残件を集計した。辞林は255コマ左頁まで7,671／32,639候補を照合し、公開登録は34,148見出し。17時集計は隔離DBでv126まで再照合した時点の数値。[17時の7辞書進捗](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261227-1700.md)

## 2026年12月27日 16:58 JST

v126までの言海3,278項目・原文3,835語義と節用集5,722見出しを公開DBで照合した。隔離DBからの反映待ちは0件。言海は原文・境界5,699件と保留35件が残る。節用集は保留・境界・取り下げ計1,138件が残り、別に892件が見出し対象外。

Codexがv123とv124の追補で旧OCR204件を退避して旧IDから参照できるようにし、言海242項目に289語義を登録した。前項32件の境界と節用集57件の注記・語義も反映した。v125・126で言海28項目と節用集14見出しを追加。v126の15項目は抜粋全文と原画像の読みを照合したAI校訂で、人手未確認。匿名権限で登録9,000件、前項32件、旧ID1,140件を検証し、直近42件は匿名HTTPで見出しと該当する原文語義を検索した。[公開検証の記録](evidence/editorial-public-v126.json)

## 2026年12月27日 16:55 JST

| 対象 | v125の隔離DB登録済み／対象 | 公開反映を確認した内数 | v125の隔離DB登録残 |
|---|---:|---:|---:|
| 言海 | 3,263／9,012 | 3,250 | 5,749 |
| 育徳財団本節用集 | 5,722／7,752 | 5,708 | 1,138 |

v125で言海575〜577コマの13項目13語義と、節用集14〜18コマの14見出しを隔離DBに登録した。節用集は「北倶盧洲」「發露涕泣」「豹尾計都」「睥睨」などの大字と朱点を確認した。保留8候補の理由も記録した。 `scripts/verify-editorial 125 --since 124` は13秒で詳細10,157件と匿名検索30照会を検証し、前版の詳細10,130件は一致した。 [判定記録](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-review-v124-20261227.json) [一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-combined-verification-v125.json)

公開側で言海の200分割組と補正対象を含む旧204 ID、退避した旧246語義を照合した。「見切」の旧IDは公開済みの新IDに解決し、「昔」は570・571コマの出典を持つ名詞として副詞と別に引ける。節用集57件の注記の反映も確認した。辞林の追加205見出しは、出典と匿名検索を照合した。語義は未抽出であり、見出しと読みの公開数に含めた。 [公開側の照合結果](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-reconciled-v125-20261227.json)

## 2026年12月27日 16:41 JST

| 対象 | 隔離DBの登録済み／対象 | 公開DBへの反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,250／9,012 | 3,007 | 5,762 |
| 育徳財団本節用集 | 5,708／7,752 | 5,708 | 1,152 |

v124で言海「昔」の名詞2語義を登録した。570コマ末から571コマ頭に続く第一義と、十年・十二年を指す第二義を別にし、隣の副詞「昔」と別のIDで引けることを確認した。旧校訂に次のコマの引用がなかった場合も、登録前にそのコマの画像ハッシュと座標を照合できるよう修正した。校訂用の回帰テストは20件、登録検証のテストは18件合格。 [原画像の判定](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-review-v123-cross-page-20261227.json) [両コマと別IDの照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-reference-search-v124.json)

`scripts/verify-editorial 124 --since 123` は匿名検索1照会と詳細10,130件を18秒で検証した。前版の詳細10,129件は一致し、画面表示の失敗は0件。公開側ではv122とv123の計26項目の詳細と検索が一致した。辞林は254コマ右頁まで7,667／32,639候補、照合残24,972候補。 [一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-combined-verification-v124.json) [v122公開確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v122-20261227.json) [v123公開確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v123-20261227.json) [目視校訂一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/v124.html)

## 2026年12月27日 16:35 JST

| 対象 | 隔離DBの登録済み／対象 | 公開DBへの反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,249／9,012 | 2,983 | 5,763 |
| 育徳財団本節用集 | 5,708／7,752 | 5,706 | 1,152 |

v123で言海567〜574コマの16項目17語義を隔離DBに登録した。歴史系UniDicとの一致を候補の抽出に使い、原画像で見出し・本文・境界を確認した。「身持」は行跡と妊娠を指す二つの見出しを別々に登録し、「民事」の二義と用例を分けた。 [原画像の判定](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-review-v122-genkai-first-20261227.json) [原文語義検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-reference-search-v123.json)

`scripts/verify-editorial 123 --since 122` は匿名検索20照会と詳細10,129件を12秒で検証した。前版の詳細10,113件は一致し、画面表示の失敗は0件。公開確認済みはv121の18項目まで。辞林は253コマ右頁まで7,634／32,639候補、照合残25,005候補。 [一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-combined-verification-v123.json) [目視校訂一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/v123.html)

## 2026年12月27日 16:29 JST

| 対象 | 隔離DBの登録済み／対象 | 公開DBへの反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,233／9,012 | 2,983 | 5,779 |
| 育徳財団本節用集 | 5,708／7,752 | 5,706 | 1,152 |

v122で言海560〜563コマの8項目9語義と、節用集11〜12コマの「匣」「道人」を隔離DBに登録した。「白魚」は拡大原画像で「蒲鋒」を確認して保留を解消した。「御廚」は二義を分け、場所を指す「砌」の本文と用例も確認した。 [判定記録](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-review-v121-final-20261227.json) [目視校訂一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/v122.html)

`scripts/verify-editorial 122 --since 121` は匿名検索11照会と詳細10,113件を17秒で検証した。前版の詳細10,103件は一致し、画面表示の失敗は0件。公開側はv121の言海18項目20語義と旧1 IDを確認した。「右」は公開済みで、「見切」と旧ID 58902181295202048 は公開反映待ち。 [一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-combined-verification-v122.json) [v121公開側の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v121-20261227.json) [公開待ちの6組](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-partition-handoff-v122.json)

辞林は252コマ左頁までに再撮影分を除いて7,628／32,639候補を照合し、残りは25,011候補。公開済みの646見出しは原文語義が入るまで語義の完成件数に含めない。

## 2026年12月27日 16:22 JST

| 対象 | 隔離DBの登録済み／対象 | 公開DBへの反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,225／9,012 | 2,965 | 5,787 |
| 育徳財団本節用集 | 5,706／7,752 | 5,706 | 1,154 |

v121で言海560〜563コマの19項目21語義を隔離DBに登録した。560コマの旧OCRを「見切」と「右」に分け、時間を表す「砌」の旧項目を訂正した。旧2 IDの詳細・検索文書・語形を保存し、11引用と旧IDからの匿名詳細を照合した。「御首」「御髮」の2候補は隣接する旧引用の確認が必要なため保留した。 [原画像の判定](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-review-v120-ready-20261227.json) [旧IDの照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-genkai-archive-audit-v121.json)

`scripts/verify-editorial 121 --since 120` は匿名検索27照会と詳細10,103件を17秒で検証した。前版の詳細10,082件は一致し、画面表示の失敗は0件。言海の分割200組は旧詳細・検索文書・語形を公開側と照合した。 [一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-combined-verification-v121.json) [公開待ちの6組](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-partition-handoff-v121.json)

公開側でv120の言海15項目と節用集7見出しが隔離DBの詳細・匿名検索と一致した。Dotが公開した辞林646見出しは、全件の詳細・検索・出典が登録記録と一致した。辞林の公開登録は33,943件。この646件は見出しと読みが入り、語義は未登録。辞林の原画像照合は252コマ右頁まで7,617／32,639候補、残25,022候補。 [v120公開側の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v120-20261227.json) [辞林の照合結果](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-public-cohort-v121.json)

## 2026年12月27日 16:12 JST

| 対象 | 隔離DBの登録済み／対象 | 公開DBへの反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,206／9,012 | 2,950 | 5,806 |
| 育徳財団本節用集 | 5,706／7,752 | 5,699 | 1,154 |

v120で言海561〜562コマ、節用集8〜10コマの31候補を判定した。言海は15項目19語義、節用集は7見出しを隔離DBに登録し、9候補を保留した。「御臺」は三つの語義と二つの用例を分け、「見世棚」は語源注・本文・異表記を分けた。節用集は「錄」「民」「法眷」「鴨」「蛔」「馬上盞」「錢」の朱点と原字を確認した。 [判定記録](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-review-v119-20261227.json) [保留の根拠](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-check-v119-20261227/review-notes.json)

`scripts/verify-editorial 120 --since 119` は匿名検索29照会と詳細10,082件を14秒で検証した。前版の詳細10,060件は一致し、画面表示の失敗は0件。公開側はv119までの確認値。辞林は251コマ左頁まで進み、再撮影分を除いて7,614／32,639候補、照合残25,025候補。 [一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-combined-verification-v120.json) [原文語義と出典座標の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-reference-search-v120.json) [目視校訂一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/v120.html)

## 2026年12月27日 16:00 JST

7辞書の照合・公開登録・保留・残件を更新した。辞林は250コマ左頁まで7,603／32,639候補を照合。言海は隔離登録3,191項目、節用集は5,699見出し。 [16時の7辞書進捗](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261227-1600.md)

## 2026年12月27日 15:59 JST

| 対象 | 隔離DBの登録済み／対象 | 公開DBへの反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,191／9,012 | 2,950 | 5,821 |
| 育徳財団本節用集 | 5,699／7,752 | 5,699 | 1,161 |

v119で15候補を原画像と照合し、「迷兒」「御影」「御影堂」「見隱」「御溝水」「御匣殿」「御輿」など13項目14語義を隔離DBに登録した。「御影堂」は建物と扇子の語義を分け、「御輿」は用例と異表記を分けた。「磨砂」「三笠山」の末尾の原字は保留した。 [判定記録](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-review-v118-20261227.json) [保留の根拠](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-check-v118-20261227/review-notes.json)

`scripts/verify-editorial 119 --since 118` は匿名検索14照会と全詳細10,060件を15秒で検証した。前版の詳細10,047件は一致し、画面表示の失敗は0件。16:03 JSTに、公開側で13項目の詳細と原文語義14件の検索が一致し、言海の語義付き索引は33,347件となった。 [一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-combined-verification-v119.json) [公開側の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v119-20261227.json) [目視校訂一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/v119.html)

公開待ちの「爪」「氷柱」「眉」「眉畫」「鞠・毬」は、対応する旧5 IDの詳細・検索文書・語形が隔離DBの退避記録と一致した。「詰」「繭」「魔除」「鋺・椀」は各組の公開済み見出しとして照合した。 [公開待ちの5組](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-partition-handoff-v119.json)

## 2026年12月27日 15:56 JST

| 対象 | 隔離DBの登録済み／対象 | 公開DBへの反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,178／9,012 | 2,937 | 5,834 |
| 育徳財団本節用集 | 5,699／7,752 | 5,699 | 1,161 |

v118で35候補を原画像と照合し、言海10項目10語義と節用集16見出しを隔離DBに登録した。旧OCRがまとめていた「眉畫」「魔除」と、同音の「鞠・毬」「鋺・椀」を別見出しに戻した。分割した2組を含む旧8 IDの詳細・検索文書・語形を保存した。未確定の9件は保留。 [原画像の判定](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-review-v117-20261227.json) [旧IDの照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-genkai-archive-audit-v118.json)

`scripts/verify-editorial 118 --since 117` は匿名検索32照会と詳細10,047件を13秒で検証し、前版の詳細10,013件はすべて一致した。画面表示の失敗は0件。公開側では言海8項目、節用集16見出し、旧6 IDが一致した。「眉畫」と「鞠・毬」、各組の旧IDは公開反映待ち。 [一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-combined-verification-v118.json) [公開側の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v118-20261227.json) [保留の根拠](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-check-v117-20261227/review-notes.json)

辞林は249コマ左頁まで進み、再撮影分を除いて7,596／32,639候補、照合残25,043候補。 [目視校訂一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/v118.html)

## 2026年12月27日 15:43 JST

| 対象 | 隔離DBの登録済み／対象 | 公開DBへの反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,168／9,012 | 2,929 | 5,844 |
| 育徳財団本節用集 | 5,683／7,752 | 5,683 | 1,177 |

v117で節用集3〜5コマを照合し、「硯」「一伇」「鵙」「苧」「鵤」「櫟」「藺」「桴」の8見出しを隔離DBへ登録した。異体字や朱点の帰属が未確定の9件は根拠を記録して保留した。 [判定記録](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-review-v116-setsuyo-first-20261227.json) [保留の根拠](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-check-v116-setsuyo-first-20261227/review-notes.json)

`scripts/verify-editorial 117 --since 116` は匿名検索8照会と詳細10,013件を14秒で検証した。前版の詳細10,005件は一致し、新規8見出しの出典座標と画面表示も確認した。公開反映後に、8見出しすべての匿名検索と詳細が一致した。 [一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-combined-verification-v117.json) [公開側の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v117-20261227.json) [目視校訂一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/v117.html)

公開待ちの「爪」「氷柱」「眉」と対応する旧3 IDを再照合した。旧3件の詳細・検索文書・語形は隔離DBの退避記録と一致し、関連する「詰」「繭」は公開済み。 [公開待ちの3組](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-partition-handoff-v117.json)

## 2026年12月27日 15:37 JST

| 対象 | 隔離DBの登録済み／対象 | 公開DBへの反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,168／9,012 | 2,929 | 5,844 |
| 育徳財団本節用集 | 5,675／7,752 | 5,675 | 1,185 |

v116で「慢氣」「滿願」「滿水」「漫筆」「まんべんなし」「幔幕」「眉」「繭」の8項目9語義を隔離DBに登録した。旧OCRが一件にまとめた「眉」と「繭」は別見出しに戻した。旧7 IDの詳細・検索文書・語形を保存し、うち「眉」「繭」にまたがる旧IDの引用範囲12箇所を照合した。 [原画像に基づく判定](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-review-v115-archives-20261227.json) [旧IDの照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-genkai-archive-audit-v116.json)

`scripts/verify-editorial 116 --since 115` は匿名検索12照会と詳細10,005件を14秒で検証した。前版の詳細9,990件はすべて一致し、同じ「まゆ」の検索から「眉」と「繭」の両方を引けることも確認した。15:43 JST、公開側で「繭」など7項目と旧6 IDの応答を確認した。「眉」と「眉」「繭」にまたがる旧1 IDは公開反映待ち。 [一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-combined-verification-v116.json) [公開側の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v116-20261227.json)

辞林は247コマ左頁まで進み、再撮影分を除いて7,577／32,639候補、照合残25,062候補。 [目視校訂一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/v116.html)

## 2026年12月27日 15:33 JST

| 対象 | 隔離DBの登録済み／対象 | 公開DBへの反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,160／9,012 | 2,922 | 5,852 |
| 育徳財団本節用集 | 5,675／7,752 | 5,675 | 1,185 |

v115で26候補を照合し、「滿月」「滿足」「曼陀羅」「繭玉」「丸木橋」など言海12項目14語義と、節用集6見出しを登録した。「兵部少輔」は原表記「―少輔」と同じコマの親見出し「兵部」を別々の出典枠に保存した。展開形で検索でき、画面では原表記と親見出しの両方を確認できる。未確定の8件は保留した。 [判定記録](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-review-v114-20261227.json) [保留の根拠](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-check-v114-final-20261227/review-notes.json)

`scripts/verify-editorial 115 --since 114` は匿名検索23照会と詳細9,990件を15秒で検証し、前版の詳細9,972件はすべて一致した。公開側では全18項目の詳細と、原文語義14件・節用集6見出しの検索を確認した。 [一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-combined-verification-v115.json) [公開側の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v115-20261227.json)

辞林は247コマ右頁まで進み、再撮影分を除いて7,575／32,639候補、照合残25,064候補。 [目視校訂一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/v115.html)

## 2026年12月27日 15:21 JST

| 対象 | 隔離DBの登録済み／対象 | 公開DBへの反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,148／9,012 | 2,910 | 5,864 |
| 育徳財団本節用集 | 5,669／7,752 | 5,669 | 1,191 |

v114で言海の「つれもなし」「引敷」「樋口」「雹」「風鳥」を隔離DBに登録した。「つれもなし」の二義と改頁を照合し、旧OCRの引用範囲8箇所と検索語形を旧IDの履歴に保存した。「風鳥」は中段末から下段に続く大小の説明と、二つの別表記を確認した。 [原画像に基づく判定](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-review-v113-20261227.json)

`scripts/verify-editorial 114 --since 113` は匿名検索10照会と詳細9,972件を18秒で検証した。前版の詳細9,966件は一致し、原文語義6件、旧IDの応答、画面表示も確認した。Dotの公開反映後、匿名APIで5項目6語義と旧「つれもなし」の詳細が一致した。 [一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-combined-verification-v114.json) [旧IDと検索情報の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-genkai-archive-audit-v114.json) [公開側の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v114-20261227.json)

辞林は245コマ左頁まで進み、再撮影分を除いて7,567／32,639候補、照合残25,072候補。 [目視校訂一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/v114.html)

## 2026年12月27日 15:14 JST

| 対象 | 隔離DBの登録済み／対象 | 公開DBへの反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,143／9,012 | 2,905 | 5,869 |
| 育徳財団本節用集 | 5,669／7,752 | 5,669 | 1,191 |

v113で29候補を原画像と照合した。言海は「口琴」「鵯」「比例」「扶桑」「舞蹈」など9項目12語義、節用集は「卓」「精」「資緣」「白鷺」「邪鬼」「食耻」の6見出しを隔離DBに登録した。四民の列挙に含まれる「士」の小朱点を除外し、字形などが未確定の13件を保留した。 [判定記録](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-review-v112-20261227.json) [保留の根拠](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-check-v112-final-20261227/review-notes.json)

登録試験で匿名SQL検索を確認し、その判定表が全件再生成とバイト単位で一致した。`scripts/verify-editorial 113 --since 112` は匿名検索19照会と詳細9,966件を16秒で検証し、前版の詳細9,951件はすべて一致した。画面表示の失敗は0件。Dotの公開反映後に、匿名APIで全15項目の詳細と原文語義12件、節用集6見出しの検索が一致した。 [登録試験](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-preview-v113.json) [一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-combined-verification-v113.json) [公開側の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v113-20261227.json)

辞林は245コマ右頁まで進み、再撮影分を除いて7,549／32,639候補、照合残25,090候補。 [目視校訂一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/v113.html)

## 2026年12月27日 15:00 JST

7辞書の定時集計を更新した。辞林は243コマ左頁まで7,489／32,639候補を照合。言海は隔離登録3,134項目、節用集は5,663見出し。公開DBの資料別登録数と各辞書の保留・残件は報告に記録した。 [15時の7辞書進捗](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261227-1500.md)

## 2026年12月27日 14:59 JST

| 対象 | 隔離DBの登録済み／対象 | 公開DBへの反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,134／9,012 | 2,896 | 5,878 |
| 育徳財団本節用集 | 5,663／7,752 | 5,663 | 1,198 |

v112で節用集88〜91コマの18候補を原画像と照合した。「深」「徑」「宦」「擾」「滴」「紫竹」「歯朶」の7見出しを隔離DBに登録し、残る11件は判定の根拠を記録して保留した。 [判定記録](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-review-v111-setsuyo-first-20261227.json) [保留の根拠](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-check-v111-setsuyo-first-20261227/review-notes.json)

`scripts/verify-editorial 112 --since 111` は匿名検索7照会と詳細9,951件を17秒で検証した。前版の詳細9,944件はすべて一致し、新規7見出しの出典座標と画面表示を確認した。Dotの公開反映後、15:03 JSTに匿名APIで7見出しすべての検索と詳細が一致した。 [一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-combined-verification-v112.json) [公開側の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v112-20261227.json)

辞林は243コマ左頁まで進み、再撮影分を除いて7,489／32,639候補、照合残25,150候補。 [目視校訂一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/v112.html)

## 2026年12月27日 14:54 JST

| 対象 | 隔離DBの登録済み／対象 | 公開DBへの反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,134／9,012 | 2,896 | 5,878 |
| 育徳財団本節用集 | 5,656／7,752 | 5,656 | 1,205 |

v111で言海6項目10語義を隔離DBに登録した。「爪」と「詰」は416コマの見出しと語義境界で分離し、「氷」と「氷柱」は417コマの別見出しに戻した。「とかげ」は431コマ右頁末の「其條ヲ」を左頁冒頭の「見ヨ。」につないだ。糠星の本文と別表記も確認した。 [原画像に基づく判定](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-review-v110-genkai-expanded-20261227.json)

`scripts/verify-editorial 111 --since 110` は匿名検索12照会と詳細9,944件を29秒で検証した。前版の詳細9,935件はすべて一致した。旧3 IDの詳細・検索文書・語形は退避先で一致し、匿名APIの旧URLと同音見出しも確認した。公開側では「詰」「氷」「とかげ」「糠星」の原文語義6件と、旧1 IDの匿名応答を確認した。「爪」「氷柱」と対応する旧2 IDは公開反映待ち。 [一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-combined-verification-v111.json) [旧IDの照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-genkai-archive-audit-v111.json) [公開側の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v111-20261227.json)

辞林は243コマ右頁まで進み、再撮影分を除いて7,458／32,639候補、照合残25,181候補。 [目視校訂一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/v111.html)

## 2026年12月27日 14:43 JST

| 対象 | 隔離DBの登録済み／対象 | 公開DBへの反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,128／9,012 | 2,892 | 5,884 |
| 育徳財団本節用集 | 5,656／7,752 | 5,656 | 1,205 |

v110で32候補を確認し、言海の「獨繭」「瓶」「備後表」など6項目と、節用集の「蟭螟」「接」「匕」「揔」など8見出しを隔離DBに登録した。言海の「瓶」は原文の二義を分けた。細字「元朝」の朱線上の点は独立見出しから除外し、原字や朱線の扱いが未確定の17件を保留した。 [判定と根拠](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-check-v109-20261227/review-notes.json)

`scripts/verify-editorial 110 --since 109` は差分14項目の匿名検索15照会と全詳細9,935件を15秒で検証した。前版の詳細9,921件は一致し、言海の原文語義7件の検索、節用集の見出し8件の出典座標、画面表示も確認した。Dotの公開反映後に、匿名APIで差分14項目の詳細、言海の原文語義7件、節用集の見出し8件が一致した。 [一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-combined-verification-v110.json) [公開側の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v110-20261227.json)

辞林は241コマ左頁まで進み、再撮影分を除いて7,444／32,639候補、照合残25,195候補。 [目視校訂一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/v110.html)

## 2026年12月27日 14:31 JST

| 対象 | 隔離DBの登録済み／対象 | 公開DBへの反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,122／9,012 | 2,886 | 5,890 |
| 育徳財団本節用集 | 5,648／7,752 | 5,648 | 1,214 |

42候補を目視校訂の一括手順で処理した。言海の「泥」「としみ」「二十四孝」と、節用集の「闡」「昭堂」「石竹」など16見出しを追加した。言海の「泥」は二義を分け、「としみ」は語義と用例を区切った。細字の注記など18件を独立見出しの対象から除いた。「とかげ」の続き、別表記の原字など5件は画像と理由を記録して保留した。 [保留の判定記録](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-check-v108-20261227/review-notes.json)

`scripts/verify-editorial 109 --since 108` は追加19項目の匿名検索19件と詳細9,921件を12秒で照合した。画面検証の失敗は0件。公開側でも語義4件、節用集の見出し16件、匿名詳細19件が一致した。言海の出典枠の前回訂正は公開反映待ち。 [公開側の照合記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v109-20261227.json)

辞林は240コマ左頁まで原画像を照合し、再撮影分を除いて7,428／32,639候補、照合残25,211候補。 [目視校訂一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/v109.html)

## 2026年12月27日 14:18 JST

| 対象 | 隔離DBの登録済み／対象 | 公開DBへの反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,119／9,012 | 2,883 | 5,893 |
| 育徳財団本節用集 | 5,632／7,752 | 5,632 | 1,248 |

目視校訂の32判定を一括処理した。言海の「蔓紫」「でくはす」「團栗」「苗代苺」と節用集の7見出しを追加し、節用集の細字など21件を独立見出しの対象から除いた。隔離プレビューの競合は0件。公開側で追加11項目を匿名検索と詳細で照合した。 [公開側の照合記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v108-20261227.json)

言海の既存4項目で、語義・見出し・注記の出典枠26箇所を隔離DBで訂正した。検索文書・検索語形・旧IDの履歴が訂正前と一致することを確認した。公開側では3項目に訂正前の出典枠が残り、「定府」は索引のみ。 [出典枠の照合記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-genkai-frame-audit-v108.json) [公開反映用の照合記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-citation-frame-handoff-v108.json)

`scripts/verify-editorial 108 --since 107` は追加・訂正15項目の匿名検索30件と詳細9,902件を20秒で照合した。画面の検証失敗は0件。Metalのキャッシュを再利用して最新版の目視校訂一覧を生成した。この生成で縮小画像の再描画は0件だった。 [目視校訂一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/v108.html)

辞林の原画像照合は239コマ右頁まで。再撮影分を除いて7,359／32,639候補、照合残25,280候補。

## 2026年12月27日 14:02 JST

| 対象 | 隔離DBの登録済み／対象 | 公開DBへの反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,115／9,012 | 2,879 | 5,897 |
| 育徳財団本節用集 | 5,625／7,752 | 5,625 | 1,276 |

目視校訂一覧で判定した26候補を一括検査し、言海の「飛火」「濁醪」「鳥襷」と節用集の8見出しを隔離登録した。「飛火」は火片と瘡の二義を分けた。節用集の細字など15件は独立見出しの対象から除いた。元の判定ファイル、プレビュー、正式な判定表を照合した。 [次の目視校訂一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/v107.html)

`scripts/verify-editorial 107 --since 106` は追加11項目の匿名検索12件と詳細9,891件を18秒で照合した。画面の検証失敗は0件で、前回の詳細9,880件は値が一致した。

14:00 JSTに7辞書の照合済み・公開登録・保留・残件を集計した。辞林は236コマ右頁まで、再撮影分を除いて7,301／32,639候補、照合残25,338候補。 [14時の7辞書の進捗](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261227-1400.md)

14:05 JSTに11項目すべての公開反映を確認した。言海の原文語義4件と節用集の8見出しを匿名検索で照合し、詳細11件は隔離側と一致した。公開DBは623,818件。 [公開側の照合記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v107-20261227.json)

## 2026年12月27日 13:56 JST

| 対象 | 隔離DBの登録済み／対象 | 公開DBへの反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,112／9,012 | 2,876 | 5,900 |
| 育徳財団本節用集 | 5,617／7,752 | 5,617 | 1,299 |

言海390〜413コマの16項目と原文の語義24件を隔離登録した。391コマの「茅」の別名と398コマの「定府」の括弧内の説明は段をまたぐ末尾までつないだ。407コマで「都合」の名詞・副詞を分け、411コマの「傳ふ」は自動詞・他動詞の旧現代語訳と「つたへ」「つたひ」を保持した。 [段をまたぐ出典の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-genkai-folded-citations-v106.json)

節用集92〜95コマの12見出しを隔離登録した。「修理亮」「修理進」「式部丞」の縦符号と補った文字の原画像座標を保持した。小字など17件を独立見出しの対象から除き、累計836件。

`scripts/verify-editorial 106 --since 105` は追加28項目の匿名検索49件と詳細9,880件を16秒で照合した。画面検証の失敗は0件で、前回の詳細9,837件は値が一致した。旧ID15件の詳細・検索文書・語形も一致した。言海4項目で細分した出典枠が文字を切る箇所を原画像で見直し、訂正座標を記録した。該当範囲の登録後の座標訂正は保留。 [座標の訂正記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-genkai-citation-frame-review-v106.json)

`docs/scan-review.md` の手順で、隔離DBの重複判定を含む[目視校訂一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/v106.html)を作成した。次の言海・節用集の26判定を同手順で検査した。

辞林の最新集計は、再撮影分を除いて7,299／32,639候補、残り25,340候補。

13:59 JSTに言海13項目と節用集12見出しの公開反映を確認した。旧ID12件の履歴と匿名詳細37件が隔離側と一致し、「つたへ」「つたひ」も公開検索で確認できた。 [公開側の照合記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v106-20261227.json)

## 2026年12月27日 13:40 JST

| 対象 | 隔離DBの登録済み／対象 | 公開DBへの反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,096／9,012 | 2,863 | 5,916 |
| 育徳財団本節用集 | 5,605／7,752 | 5,605 | 1,328 |

言海331・361〜389コマから21項目、原文の語義と参照記述25件を登録した。331コマの「シルリング」は、別の旧OCRに混じった「錢九厘。」を本文末に戻し、旧ID2件の出典を保持した。386コマでは二つの「給ふ」の語義を分け、既存の現代語訳と「たまは」「たまひ」「たまへ」の検索語形を保持した。388コマ末の「溜」と389コマ頭の「徒目」を分け、見出しと語義の出典を各コマに戻した。 [分割前後の出典の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-genkai-shared-legacy-citations-v105.json)

節用集89〜91コマの「民部少輔」「柵木」「薯蕷」を登録した。「民部少輔」は原表記「―少輔」と「民部」の座標で縦符号の補いを確認した。小字の注記など24件を独立見出しの対象から除き、累計819件。登録残1,328件の内訳は校訂段階の保留1,299件、見出し・境界23件、登録後の再保留6件。

`scripts/verify-editorial 105 --since 104` は追加24項目の匿名検索49件と詳細9,837件を13秒で照合した。画面検証の失敗は0件で、前回の詳細9,795件は値が一致した。旧ID18件の詳細・検索文書・語形が公開側の旧記録と一致した。 [登録と検索の検証記録](evidence/editorial-registration-20261226.json)

Dotが公開反映した言海17項目と節用集3見出しを、匿名詳細34件・旧ID14件とともに照合した。「給ふ」の二項と活用三形を公開検索で確認した。公開DBは623,810件。言海の今回の分割4組は公開反映待ちで、隔離DBと比較した公開未反映の言海候補は233件。 [公開側の照合記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v105-20261227.json) [分割の公開反映待ち一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-public-partition-queue-v105.json)

辞林はDotが234コマ右頁まで原画像を照合した。再撮影分を除いて7,276／32,639候補、残り25,363候補。

## 2026年12月27日 13:20 JST

| 対象 | 隔離DBの登録済み／対象 | 公開DBへの反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,075／9,012 | 2,846 | 5,937 |
| 育徳財団本節用集 | 5,602／7,752 | 5,602 | 1,355 |

言海333〜356コマから38項目・原文の語義と参照記述48件を登録した。334コマの二つの「すがら」は、語義と用例をそれぞれの見出しに結び、旧引用に混じった「數珠」の傍訓は登録済みの「すがり」の出典に結んだ。335コマでは「透綾」の見出しと本文末を同じ項目に戻し、旧OCR二件は両方の詳細と検索語形を保存した。「賺」は333コマ末と334コマ冒頭の出典をつないだ。 [分割した旧引用と照合した出典](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-genkai-shared-legacy-citations-v104.json)

節用集85〜89コマから「寄羅美」「讓」「眠藏」「綿蠻」「面展」「明鑒」「珍敷」「且月」「明孔」「三尋木」を追加した。「讓」の「ユヅル」と「眠藏」の「メンザウ」は傍訓でも引ける。細字の注記など12件を独立見出しの対象から除き、累計795件。登録残1,355件の内訳は校訂段階の保留1,326件、見出し・境界23件、登録後の再保留6件。

`scripts/verify-editorial 104 --since 103` で追加48項目の匿名検索82件と詳細9,795件を照合した。辞書画面の読込検証は失敗0件で、前回の詳細9,718件は値が一致した。旧ID29件の詳細・検索文書・語形を公開側の旧記録と照合した。照合時の隔離DBは623,441件、公開DBは623,834件。 [登録と検索の検証記録](evidence/editorial-registration-20261226.json) [公開反映の残件一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-public-partition-queue-v104.json)

辞林はDotが232コマ両頁まで原画像を照合した。再撮影分を除いて7,261／32,639候補、残り25,378候補。

13:22 JSTに公開側の言海32項目と節用集10見出しを照合した。旧ID23件の保存内容と匿名の詳細65件が隔離側の記録と一致した。「透綾」の本文末と「賺」の333・334コマの出典を公開側でも確認し、節用集の傍訓「ユヅル」「メンザウ」も検索できた。公開DBは623,821件。 [公開側の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v104-20261227.json)

## 2026年12月27日 13:00 JST

7辞書の公開登録・隔離登録・保留・残件を集計した。辞林は230コマ右頁までの照合で7,240／32,639候補、残り25,399候補。公開には言海33,211索引の語義と節用集6,353件を収録している。 [13時の進捗報告](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261227-1300.md)

## 2026年12月27日 12:56 JST

| 対象 | 隔離DBの登録済み／対象 | 公開DBへの反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,037／9,012 | 2,814 | 5,975 |
| 育徳財団本節用集 | 5,592／7,752 | 5,592 | 1,377 |

言海310〜332コマから33項目・原文の語義と参照記述48件を登録した。315コマの「省」と「性」を分け、「性」の四義を確認した。同コマの「唱歌」「しやうが」「生薑」も見出しと語義を区切った。「しやうが」の本文「唱歌ニ同ジ。」は登録し、索引の参照先は保留した。320コマでは「鯱」の三義、続く「社長」「社中」を分けた。331コマの「シルリング」は旧引用の帰属を保留した。 [三つの旧OCRの分割記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-genkai-three-legacy-groups-v103.json) [保留資料](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-genkai-unresolved-boundaries-v103.json)

節用集82〜85コマから「捧」「叫」「城殿扇」「金鴨」「競殿」「灸治」を追加した。81〜86コマの小字の注記など19件を独立見出しの対象から除き、累計783件。登録残1,377件の内訳は校訂段階の保留1,348件、見出し・境界23件、登録後の再保留6件。

一括検証スクリプトで、隔離DBの再実行時の照合、追加39項目の匿名HTTP検索52件、匿名詳細9,718件の取得が7秒で完了した。辞書画面の読込検証は失敗0件で、前回の詳細9,651件は値が一致した。旧ID28件の詳細・検索文書・検索語形が公開側の旧記録と一致した。照合時の公開DBは623,853件、隔離DBは623,460件。 [公開反映の残件一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-public-partition-queue-v103.json) [登録と検索の検証記録](evidence/editorial-registration-20261226.json)

12:59 JSTの公開側照合で、言海30項目と節用集6見出しの反映を確認した。公開DBは623,834件。旧ID25件の保存内容と匿名詳細61件を照合した。今回の公開検索で言海の原文語義4件と節用集の追加見出し6件を確認した。 [公開側の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v103-20261227.json)

## 2026年12月27日 12:39 JST

| 対象 | 隔離DBの登録済み／対象 | 公開DBへの反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,004／9,012 | 2,784 | 6,008 |
| 育徳財団本節用集 | 5,586／7,752 | 5,586 | 1,402 |

言海301〜309コマから34項目・原文の語義と参照記述44件を登録した。306コマの「十二單」は装束と草の二義を確認し、「十七史」の旧OCRに混じった草の本文と「夏枯草」の出典を「十二單」に戻した。309コマでは「締まる」の四義を段の折り返しまで照合し、旧OCRに混じった降雪の用例末を「凍む」に戻した。「凍む」の参照記述は索引「こほる」に結んだ。301コマの旧引用が複数項にまたがる2候補は、校訂案と座標を記録して保留した。 [段をまたぐ出典の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-genkai-folded-neighbour-citations-v102.json) [保留資料](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-genkai-unresolved-boundaries-v102.json)

節用集80〜81コマから「山梁」「差圖」「簺」「差繩」「鰆」「差寄」「差支」を追加した。「サシヅ」「サイ」「サワラ」「サシヨリ」の傍訓を原画像座標付きで登録した。細字の注記など12件を独立見出しの対象から除外し、累計764件。登録残1,402件の内訳は校訂段階の保留1,373件、見出し・境界23件、登録後の再保留6件。

追加41項目を匿名HTTP検索55件で照合し、辞書画面の読込処理で詳細9,651件を検証した。前回の詳細9,582件は値が一致した。旧ID28件で旧詳細・検索文書・検索語形が公開側の記録と一致した。隔離DBは623,482件、照合時の公開DBは623,867件。隔離側で分割済みの178旧IDは公開反映待ちで、160件は分割先の一部が公開済み。 [公開反映の残件一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-public-partition-queue-v102.json) [登録と検索の検証記録](evidence/editorial-registration-20261226.json)

辞林はDotが228コマ右頁まで照合した。再撮影分193候補を除いた照合は7,230／32,639候補、残り25,409候補。従来の候補IDでは7,423／32,832件。

12:43 JSTの公開側照合で、言海27項目と節用集7見出しの反映を確認した。公開DBは623,853件。旧ID21件と匿名詳細56件を照合し、「十二單」の草の語義と「鹽」の第一義で段をまたぐ出典が公開側にも残ることを確認した。節用集は四つの傍訓で検索を確認した。 [公開側の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v102-20261227.json)

## 2026年12月27日 12:15 JST

| 対象 | 隔離DBの登録済み／対象 | 公開DBへの反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 2,970／9,012 | 2,757 | 6,042 |
| 育徳財団本節用集 | 5,579／7,752 | 5,579 | 1,421 |

言海は268〜298コマで28項目・原文の語義と参照記述33件を登録した。284〜285コマの旧OCRを「曝る」「然る」「笊」に分け、欄外の見出しとページ番号の出典をそれぞれ保存した。276コマで「ざなり」と「鯖」、289コマで「終結」と「祝言」、「終始」と「修辭學」を分けた。旧引用の帰属や原字が残る8候補は、画像座標・旧ID・校訂案を保留資料に記録した。 [284〜285コマの照合記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-genkai-cross-page-partition-v101.json) [保留資料](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-genkai-unresolved-boundaries-v101.json)

節用集79〜80コマで「五月男女」「蒼昊天」「左近衛大將」「左京」「雜熱」を登録した。「左近衛大將」は原画像の傍訓「サコンヱノタイシヤウ」でも検索できる。細字の注記など28件を独立見出しの対象から除き、除外は累計752件。登録残1,421件の内訳は校訂段階の保留1,392件、見出し・境界23件、登録後の再保留6件。

追加33項目を匿名HTTP検索49件で照合した。辞書画面の読込処理では詳細9,582件を検証し、前回の9,529件は値が一致した。保存した言海の旧詳細・検索文書・検索語形20件は公開側の旧データと一致した。隔離DBは623,503件、照合時の公開DBは623,877件。隔離側で分割済みの171旧IDは公開反映待ちで、150件は分割先の一部が公開済み。 [公開反映の残件一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-public-partition-queue-v101.json) [登録と検索の検証記録](evidence/editorial-registration-20261226.json)

辞林はDotが226コマ右頁まで照合した。再撮影分193候補を除いた照合は7,222／32,639候補、残り25,417候補。従来の候補IDでは7,415／32,832件。

12:28 JSTの公開側照合で、言海23項目と節用集5見出しの反映を確認した。公開DBは623,867件。旧ID15件の保存内容・公開詳細を照合し、公開検索で「祝言」の第三義、「笊」の本文、「左近衛大將」の傍訓を確認した。284〜285コマの分割先では「然る」と「笊」の語義が公開済み。 [公開側の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v101-20261227.json)

## 2026年12月27日 12:00 JST

| 原本 | 照合済み／対象 | 公開DBの登録済み／見出し総数 | 保留・残件 |
|---|---|---|---|
| 大日本国語辞典 修訂版 | 画像照合件数は未集計／旧OCR保留15,513件 | 110,362／未確定 | 旧OCR再保留15,165件。見出しの網羅性は未確認 |
| 下學集 | 画像照合件数は未集計／保留1,431領域 | 661／未確定 | 保留1,431領域、小字などの帰属判定4,130領域 |
| 類聚名義抄 | KRMの全10巻の項目を固定版と照合 | 32,607／32,607 | 見出しの未登録0件。抹消4行は別記録 |
| 色葉字類抄 | 画像照合件数は未集計／保留6,742枠 | 191／未確定 | 保留6,742枠と中巻3コマの個別保留8枠。公開翻刻1,260行は別集計 |
| 育徳財団本節用集 | 一次校訂7,752／7,752候補 | 6,335／未確定 | 5,574見出し、傍訓676件、原文語義63件、注記77件を隔離登録。既存の「六親」「治部」「五音」に注記を別途追補。未解決候補は1,454件で、校訂段階の保留1,425件と登録後の再保留6件を含む。注記や重複検出の朱点724件を独立見出しの対象から除外した。文明本の公開翻刻は別版 |
| 辞林 | 224コマ右の抜粋まで。原画像照合7,213／32,639候補。94・134・205コマの再撮影分193件を含む旧候補IDの処理は7,406／32,832 | 33,297／未確定 | 照合残25,426件。26日13:21以降の原画像記録で旧候補778件に保留を含み、未紐付けの見出し候補7,498件中1,023件を保留。207〜208コマの「忘八屋」「愚弟」「細女」の公開登録を、出典と匿名検索で確認した |
| 言海 | 一次校訂9,012／9,012候補 | 索引39,409／39,409、語義付き33,131／39,409 | 校訂段階の保留35件。2,942項目に原文の語義・参照記述3,422件を隔離登録し、登録残は6,070件。隔離DBで既存引用との競合0件 |

隔離DBの追加41項目を匿名HTTP検索52件で確認した。登録済みの計8,516項目は匿名権限で詳細を一括取得した。今回の言海40語義と節用集の追加見出し7件を検索で確認し、合計9,529件と既存「六親」「治部」「五音」を辞書画面の読込処理に通した。前回の詳細9,471件は、ID・語義・出典を含めて値が一致した。公開側の言海2,734件と節用集5,574件は隔離登録の内数。公開側への反映待ちは言海208項目と、節用集の既存60項目への追補。再保留1件の取り下げは公開DBでも確認済み。公開DBは623,877件、隔離DBは623,518件。[隔離登録の検証記録](evidence/editorial-registration-20261226.json)

11:57 JSTに、今回の言海28項目と節用集7見出しの公開反映を照合した。言海の旧ID11件の保存内容と公開詳細を確認した。「幻術」は「妖術ニ同ジ。」で検索でき、「ざ」は259・260コマの出典が公開側にも残った。節用集は傍訓「アブラツキ」から「油盞」を引ける。 259〜260コマの分割先11項目のうち10項目が公開済みで、旧IDの分割反映は待機中。 [11:57の公開側検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v100-20261227.json)

11:31 JSTに、今回の言海23項目と節用集11見出しの公開反映を照合した。言海の旧ID9件の保存内容と公開詳細を確認した。「裾」は原文の「一丈二尺」で検索でき、「水鷄」と「菓子重」は両コマの出典が公開側にも残った。節用集の「テツキ」と「アザミ」でも対応する項目を検索できた。 [11:31の公開側検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v99-20261227.json)

11:05 JSTの追跡確認で、v98の言海23項目と節用集3見出しの公開側の詳細が隔離DBの記録と一致した。言海の旧ID17件で旧詳細・引用・検索語形を照合し、「極（きはむ）」を従来の活用形4件で引けることを確認した。節用集の「五音」の注記は公開反映待ち。 [11:05の公開側検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v98-20261227.json)

10:37 JSTの追跡確認で、v97で登録した言海41項目と節用集5見出しの公開側の詳細が隔離登録の記録と一致した。自動詞と他動詞の「叶」が公開側でも「かなへ」から引ける。公開側の旧ID36件と保存記録も照合した。 [10:37の公開側検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v97-20261227.json)

10時の進捗記録は、公開DBの読み取り時点と辞林の画像照合位置を明記した。[2026年12月27日 10時 JSTの報告](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261227-1000.md)

11時の進捗記録は、公開DBと隔離DBの登録数、辞林の照合位置を別掲した。[2026年12月27日 11時 JSTの報告](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261227-1100.md)

12時の進捗記録は、公開DBの収録数と辞林224コマ右までの校訂を集計した。 [2026年12月27日 12時 JSTの報告](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261227-1200.md)

辞林216〜220コマでは、Dotが見出しと読みに基づいて結び付けた候補172件を原画像校訂記録と照合した。このうち新候補との対応は131件。同じ候補に重なった2記録は対応件数から除いた。新候補は語義・出典の照合待ちで、照合済みの母数や登録数には加えていない。 [候補の照合記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-jirin-link-audit-v99.json)

Dotの画像記録では、94コマは93コマ、134コマは133コマ、205コマは204コマの再撮影。205コマは両頁の版面を原画像で照合し、付された58候補がすべて204コマの照合記録を参照することを確認した。再撮影分193件は原画像候補の分母と照合済みの件数から除外した。 [205コマの再撮影参照記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/jirin-205-duplicate-20261227.json)

辞林94コマの再撮影記録は、残存する93・94コマの原画像、画像位置の対応表、旧候補一覧と93コマの校訂記録から72件の参照を再作成した。元ファイルのチェックサムは検証記録に残した。 [94コマの再撮影参照記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/jirin-94-duplicate-reference-reconstructed-20261226.json)

節用集は、朱点を伴う既存OCR一致900件、後続の注を切り分けた69件、画像で誤認字を訂正した119件、朱点直下の原画像を典拠とした4,486件を隔離登録した。49〜51コマから「鮡魚」「輈」「準」「難澁」「粮物」など14見出しを朱点と大字の座標付きで追加した。49コマの「―卿」「―丞」「―尉」には、同じ欄の「中務」の出典座標を添えた。58〜60コマから「欵段」「草薙劔」「會紙」など12見出しを追加し、細字の注釈など27件を独立見出しの対象から除外した。58コマの「―允」は上に印刷された「内藏頭」の「内藏」を出典座標付きで補った。60〜63コマから「杵」「悋」「萁」「蒔畫」「瞙」「屎」の6見出しと傍訓4件を登録した。63〜67コマから「髁」「寔」「堅栗」「闕所」「渕」など13見出しと傍訓4件を登録した。67〜71コマから「副參」「物忌」「物詣」「庶幾」など9見出しと傍訓2件を登録した。70〜71コマから「昆元丹」「紺搔」「胡兒子」「射韝」「言便」の5見出しを座標付きで登録し、「五味」「五教」「五音」の細字列挙など35件を独立見出しの対象から除外した。72〜73コマの「莚」「叡覽」「蟬」を追加し、細字の注記など34件を独立見出しの対象から除いた。74〜76コマで「調渡懸」「嘲哢」「手著」「樗」「薊」など11見出しと傍訓「テツキ」「アザミ」を原画像座標付きで追加し、細字など16件を独立見出しの対象から除いた。77〜78コマで「油盞」「青鷺」「相拘」「亭」など7見出しと傍訓「アブラツキ」を追加し、細字の注記など19件を独立見出しの対象から除いた。52コマの「木槿」とその直後の「槿」は別の朱点・座標を確認し、梅の直後の字形は再保留した。54コマの「―亮」は同じ列の「右京」を出典座標付きで補った。12コマの「帶」には原表記「―皮」「―太刀」「―靴」を原画像座標付きで追補済み。見出しや境界の未確定23件、校訂段階の保留1,425件、登録後の再保留6件を合わせ、未解決候補は1,454件。

節用集43コマの既存「叢林」に「叢者聚也僧衆和合」「一木不作林一僧不作衆」を、「龍蹄」に「逸馬ノ異名」を追補した。それぞれ原本の細字列の座標を保持し、注記の原文で匿名検索できることを確認した。

節用集の既存「五音」に72コマ冒頭の「宮土商金角木徵火羽水」と「唇舌牙齒喉」を原本の二列に分けて追補した。71コマの見出し、既存ID、検索語形は保持し、72コマの出典座標を10箇所添えた。匿名検索で見出しと両列の原文を確認済み。 [原画像の証拠と座標](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-setsuyo-goon-canvas-proof-v98.json) [隔離検索の結果](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-setsuyo-goon-http-v98.json)

辞書画面の読み込みでも、出典座標を保持するようにした。「五音」の両列の原文、72コマへのリンク、10箇所の座標が読み込み後も保持されることを確認した。

節用集45コマの既存「津」に「濱」を、46コマの既存「圖書頭」に「秘書監」を追補した。注記の原文と細字列の座標を保持し、匿名検索で確認した。

節用集49コマの既存「内膳正」に細字「唐名尚食」を追補した。右列の「唐名」と左列の「尚食」の座標を保持し、注記の原文で匿名検索を確認した。

節用集49コマの既存「鮡魚」に細字「醫書用之」を、52コマの既存「木工頭」に「工部尚書」を追補した。どちらも右列と左列の座標を保持し、注記の原文で匿名検索できることを確認した。52コマで「助」「允」に続く朱点は、縦符号と細字の関係が確定するまで保留した。

節用集54コマの既存「胡馬」に「二字共唐音」を、「紅調粥」に「正月十五日赤豆粥也」を追補した。細字列の出典座標を保持し、注記の原文で匿名検索できることを確認した。

節用集59コマの既存「琥珀」に「松脂入地千年所化也」と「色如血也」の細字を追補した。原本の列順を照合し、三つの出典座標とともに保存した。注記の原文で匿名検索できることを確認した。

節用集58コマの既存「水雞」に「鳴聲如扣戸也」を追補した。「鳴聲如」と「扣戸也」の列ごとの座標と読む順を保持し、注記の原文で匿名検索できることを確認した。

節用集の既存「塔婆」「太山府君」「大根」に小字の注記を追補した。「塔婆」は「梵語也此翻方墳」までを登録し、「又云」に続く別称の末字を保留した。「大根」は二列の別称「又云芦菔」「又云蘿蔔」とも検索で確認した。

節用集32〜33コマの既存「考妣」「顔回」「金岡」に、原画像の列順と座標付きで注記を3件追補した。「金岡」は「一條院時人也」「姓巨勢氏官至大納言」を登録し、「日本畫工」に続く一字を保留した。

90コマの十二支の欄で「酉」を追加し、誤って「亥」を結び付けていた朱点は同じIDで「戌」に訂正した。以前の「亥」の詳細・引用・検索語形は履歴に保存した。本来の「亥」の朱点は一つ下にあり、既存候補群に対応するIDがないため画像範囲を記録して保留した。この朱点は既存候補7,752件の外数。

84コマの「金輻輪」には小字「太刀」、96コマの「四恩」には小字「國土恩」「父母恩」を注記として追補した。各項のIDと既存引用を保持した。

言海で旧OCR981件のID、詳細、引用、検索語形を保存した。12件は見出し・語義・位置が一致し、803件は原画像から訂正した。166件の旧記録では結合項目や欄外の引用を整理し、対応する372項目を隔離登録した。103コマの自動詞と他動詞の「出（いづ）」を分けた。他動詞から「いだす」へ原文の参照を結んだ。「一向宗」は103コマ末と104コマ冒頭の本文をつなぎ、両コマの出典座標を記録し、公開DBでも照合した。105コマでは「一錢切」と「一千度祓」を切り分け、中段冒頭に続いた補足を「一錢切」に戻した。名詞「いつはり」と自動詞「いつはる」は、同じ活字「僞」から両方を引ける。107コマの「犬狗（いぬ）」と自動詞「寢寐（いぬ）」は品詞と語義を分けた。112コマの「今」は名詞一義と副詞三義を区別した。113コマでは一つの旧OCRに結合されていた「印形」「隱居」「印矩」を個別の見出しに分けた。116コマの「色添」「色玉」「色付」と、119コマの三つの「動」も、見出しと語義を分けて登録した。121コマの「臼齒」と「薄刀」は同じ読み「うすば」から別々に引ける。125コマでは「埋」と「鶉」の境界を確認し、後者の三義を分けた。129コマで「生變」と「生故郷」、133コマで同じ「え」の「枝」「肢」「柄」、141コマで「机」「御舍利」「御職」、155コマで同じ読み「かう」の「香」「孝」「更」を区別した。137コマの「お」は中段冒頭の「ベシ）」まで参照文をつないだ。150〜151コマの「阿蘭陀鶩」は両コマの語義をつなぎ、前項の「叫」と切り分けた。173コマの「叶」は自動詞と他動詞の旧ID、五義の現代語訳と活用表を保持した。共通する活用形「かなへ」で両項を引ける。180コマの「構」は他動詞の規一・規二と名詞を分け、「紙」と「加味」では旧引用の末尾に混じった傍訓を「加味」に戻した。

187コマで「烏豆」「唐墨」「鱲」を個別に登録し、「カラすみ」で「唐墨」と「鱲」を引けることを確認した。188コマの「搦」「ガラム」「伽藍」、191コマの「黄瓜」「舊里」、193コマの「貴君」「菊銘石」も旧OCRから分けた。「ガラム」の参照文は原文を保存し、参照先リンクは保留。198コマの「極・窮・究（きはむ）」は旧現代語義、旧引用、活用形4件を保持した。旧OCRの引用が複数項にまたがる23候補は、校訂案と旧IDを残して保留した。 [旧引用の帰属が未確定の候補](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-genkai-unresolved-boundaries-v98.json)

203コマでは、旧「共同」の引用に挟まれた「裾」の一節を原画像から特定し、「裾」の本文末までをつないだ。「凶年」には次欄の「凶歲。」を戻した。3項目を隔離登録し、関係する旧ID2件の旧詳細・検索文書・語形を保持した。前回の帰属保留23件のうち、この3件の帰属を確定した。 [旧IDと出典の照合記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-reference-search-v99.json)

言海では214コマ末の「水鷄」と222コマ末の「菓子重」を次コマの本文末までつなぎ、両コマの出典座標を残した。224コマの「歡喜天」の傍訓を「歡喜團」の旧OCRから戻し、原本の参照文「聖天ニ同ジ。」を索引IDに結んだ。今回、旧引用の帰属が残った14候補は画像照合案と旧IDを保存した。 [帰属保留の内訳](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-genkai-unresolved-boundaries-v99.json)

259〜260コマの一つの旧OCRを11項目に分けた。「ざ」の本文は260コマ冒頭まで出典をつなぎ、260コマに続く同音の「さ」8項目は品詞と語義ごとに区別した。総数11項目で最初の分割注記にあった同音見出しの数は検証記録で8項目に訂正した。行標と欄外の「さ」2箇所は履歴に保存した。 [分割先と出典の照合記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-genkai-phonetic-section-v100.json)

233コマの「けむくだつ」「賢君」「元勳」、238コマの「口碑」「後備」「咖啡」、252コマの囲碁の「劫」と佛經の「劫」を旧OCRから分けた。「幻術」は原本の「妖術ニ同ジ。」を「妖術」の索引IDに結んだ。言海の旧引用の帰属が残る4候補は校訂案と旧IDを保留資料に残した。 [旧引用の帰属保留](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-genkai-unresolved-boundaries-v100.json)

言海は原コマから再翻刻した2,666項目を隔離登録した。114コマ末の「刺蟲」は115コマ冒頭へ続く本文をつなぎ、両コマの出典を六つの座標で保存した。120コマの「うしろめたし」は原文の「見エヌ」を確かめ、旧ID・現代語義・検索語形「うしろめたく」を保持した。「色玉」の「石榴」は傍訓「ザクロ」に基づき参照先を結んだ。121コマの「うたてし」は旧IDと現代語義に加え、「うたてき」「うたてけれ」「うたてく」の検索語形と活用表の出典を保持した。123コマの「打解」、125コマの「うつろふ」、130コマの「敬」は各語義の対応を確認し、現代語訳5件、従来の検索語形8件、旧IDと旧引用を保持した。「うつろふ」の「移ル。」は原本の第一義に戻し、旧版の二義は原本の第二・第三義に移した。141コマの「遲（おそし）」は第一義「速カナラズ。」の句点を復元し、第二義に添う「遲鈍」を別表記として検索できることを確認した。旧版の現代語訳2件と引用4箇所を保持した。「覺（おぼゆ）」「重（おもし）」「限（かぎり）」では旧現代語訳8件と旧検索語形5件を引き継いだ。「雲水」と「奧寄」の旧引用に混じった傍訓は、原画像の列位置を照合してそれぞれ次項「うんぜんつつじ」「應援」に帰属を記録した。157コマの「糀」は「筵」「薦」を原本から確認した。186コマの「辛而」はOCRが落とした「ヤ」を補い、「ヤウヤウ」としたうえで旧現代語訳と旧引用を保持した。109コマの「岩梨」は中段末から下段右端へ続く本文の座標を四つ保存した。110コマの原文にある「いひくろむノ訛。」は「言黒（いひくろむ）」の索引IDに結んだ。95コマの「海髮」は中段末尾から下段冒頭へ続く語義を、四つの引用座標で記録した。「いつ」は副詞「何時」と数詞「五」の項を分け、段をまたぐ用例を副詞に戻した。「一人」は「いちじん」と「いちのひと」を語義で区別した。「粗砥」は語義と別表記を載せ、文様を記す一節の一字を保留した。508コマの「穭・稻孫」は語義と用例を登録し、由来説明の二字を保留した。参照先を確定した項目は累計340件。参照先を保留して原文を登録した項目は累計162件。

「優美」（455232517588955420）の公開側は段の位置を記す注記の訂正待ち。訂正後の注記、出典座標、旧IDの応答を照合した。[注記の訂正記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-supplemental-note-v83.json)

「案内状」は87コマ末尾と88コマ冒頭の引用から「事ヲ告ゲ知ラスル書狀。」をつなぎ、88コマの原表記「通牒」でも引ける。「足跡」は77コマの活字見出しの範囲を確認し、「足溜」は同じコマの上下二段に分かれた語義をつないだ。

言海の索引付き旧OCR32項目を原画像で再確認し、別の38項目へ語義を戻した。217コマは「雲形」と「蜘切丸」に分け、欄外の柱は旧引用の履歴に保存した。334コマは数珠の「すがり」と虫名「蜾蠃」を分け、「菅拔」に誤って付いた末尾を数珠の「すがり」に戻した。名前、旧ID、出典と原語義からの検索を隔離DBで確認した。

言海の隔離DBで既存引用との競合は0件。登録残6,070件の内訳は本文・語義境界の確認残6,035件と校訂段階の保留35件。隔離側で分割した166件の旧IDを公開DBで照合した。公開DBに旧IDが残る166件のうち、144件は分割先の一部が公開済み、22件は分割先も反映待ち。旧詳細・検索文書・検索語形は166件すべてで隔離側の保存記録と一致した。旧IDと分割先の一覧を共有する。[公開反映の残件一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-public-partition-queue-v100.json) 旧索引付きの「雲形」と数珠の「すがり」の訂正も反映待ち。

節用集の画像位置の未解決は0件。27コマでは一本の縦符号で「大藏」を繰り返す「―卿」「―大輔」「―少輔」を、原表記と補う二字の座標付きで登録した。22コマの既存「治部」には、独立した朱点がない「――卿」「――丞」を原画像の位置付きで追補した。両注記と「治部」での匿名検索を確認した。候補の登録済み件数は既存項目への追補分を含まない。

言海の公開側で、83コマの「あひどの」「無間」には新しい語義が入り、旧ID 693143885695263755 と 733092580270715527 は残っている。「あひでん」（885754110811375388）と「相共」（916763461776555524）は索引だけの状態。旧引用を両項目に配分した隔離側の検証記録に基づき、公開側で分割の残りを確認する。

公開側の言海「鹽竈」の第二義「みぢんこ」と「しほで」の注「鞖」は、Dotによる訂正後の詳細が隔離DBと一致することを匿名APIで確認した。

節用集8コマの既存「六親」（48869503935315645）には「父母兄弟」「妻子」を原本の列ごとの座標付きで追補した。「父母兄弟妻子」での匿名検索を確認した。小字に付く六つの朱点は前回の除外分に含まれる。公開側は追補待ち。「地獄」「畜生」の既存登録は、「六道」の列挙内にあることと両方の朱点・座標を確認し、対応を証拠に追記した。

## 隔離登録の再実行

Pillowを使える既存のOCR環境で `scripts.prepare_editorial_registration` を実行する。Dotの原画像切り出しの所在を `--dot`、判定表の保存先を `--output` で渡す。判定表には16,764候補それぞれの出典・保留理由を記録する。

`scripts.stage_editorial_registration` は辞書DBを複製したネットワーク隔離コンテナ内の `kojimaru_editorial_qa` に接続する。判定表と `--sha256` を渡して競合を確認し、`--apply` で登録と検証を1トランザクションで行う。追補には直前の登録・詳細のハッシュが必要で、傍訓のv31はv29、語義・注記のv32はv31までの隔離登録を前提とする。同じ判定表で再実行すると、登録済みの項目と出典を照合する。`scripts.check_editorial_registration_http` には判定表とDBの登録記録を渡し、同じコンテナのネットワーク内にあるPostgRESTへ匿名検索を実行する。今回の全件確認も `--workers 1` で実行した。

既存の「六親」「治部」「五音」の追補は、各項目の原画像証拠と対応する判定表を `scripts.stage_setsuyo_baseline_annotation` に渡して再実行できる。原本確認は Pillow のある環境で `--verify-images` を実行し、保存した確認結果のSHA-256を指定して隔離DBへ取り込む。「五音」の証拠には見出しと続きのコマの画像をそれぞれ指定し、細字の原文を原本の二列ごとに保持する。判定表の7,752候補とは別に既存IDの更新を照合する。

### 追補時の匿名検索を差分に絞る

隔離DBで前回の匿名検索が成功していれば、`--since` に前回の判定表とDBの登録記録を渡す。v99の追加43項目は、匿名検索68件で確認できた。

```sh
base=.runtime/dictionary-editorial-20261220/codex-registration
python -m scripts.check_editorial_registration_http \
  "$base-plan-v99.jsonl" "$base-replayed-v99.json" \
  --since "$base-plan-v98.jsonl" "$base-replayed-v98.json" --workers 1
```

新規登録、判定表や詳細が変わった項目、分割を共有する項目を照合し、新たな取り下げ・見出し対象外の候補が非表示かも確認する。出力の `scope` が `changes` のとき、`expected_entries` と `found_entries` は今回の検証対象だけを数える。`total_entries` は登録総数。変更のない項目の検索結果に生じた退行は検出できない。初回や検索仕様の変更後、全件の検証記録を作るときは `--since` を省く。

DB登録前後の照合では同一トランザクション内で PostgreSQL の行バージョンを比較する。対象外の既存行は同じ内容で上書きしても変更として扱う。

### 2026-12-28 20:07 JST Dot
色葉字類抄巻上45・63コマ、793未登録の見出し・読み近接候補から48件を抽出（3.585秒）。26件を原画像で両字段照合、2件は出典競合で保留、24件を本番に登録。公開627835→627859。新規接続の匿名検索で見出し24/24、読み24/24と表示一致。receipt: iroha-new-paired-2004/verified-original/verified.json。語義・注記は未校訂。

### 2026-12-28 20:13 JST Dot
色葉上96・中102コマ。744候補を2.68秒で事前分類し48候補を両字段確認、34項本番登録（627859→627893）、匿名検索68/68一致。OCR範囲競合は事前除外1、矩形競合2は保存時に保留。

### 2026-12-28 20:14 JST Dot
色葉上95・中109コマ。矩形前処理で前回の2/2競合を検出、ほか38件を事前除外。659候補中48を抽出2.70秒。36項を見出し・読みで本番登録、匿名72/72、627916→627952（並行23追加を別扱い）。receipt: iroha-new-paired-2013/verified-original/verified.json。

### 2026-12-28 20:17 JST Dot
色葉中13・21・40コマ、621候補より48抽出2.695秒、33項見出し・読みを本番登録（627952→627985）、匿名66/66。前回と今回とも初回検証で矩形競合0。receipt iroha-new-paired-2015/verified-original/verified.json。

### 2026-12-28 20:22 JST Dot
色葉上46・中43・72コマ、573候補から48を2.64秒で抽出。32項の見出し・読み同時登録、公開627985→628017、新規匿名64/64。初回検証競合0。receipt iroha-new-paired-2020/verified-original/verified.json。

### 2026-12-28 20:24 JST Dot
色葉中82・12、上63コマ。525候補から48抽出2.65秒、39項を両字段登録（628017→628056）、匿名78/78。最初のスクリプト更新がOSのpython3選択で失敗し旧転記が残ったためロールバック検査で拒否、プロジェクトvenvで再生成し成功。今後はset -eとvenvを固定、転記リスト空のテンプレートを使用し、古い転記再使用を禁止。receipt iroha-new-paired-2022/verified-original/verified.json。

### 2026-12-28 20:27 JST Dot
色葉下35・44・54コマ。477候補から48抽出2.64秒、32項登録（628081→628113、同時作業25件は別）、匿名64/64。receipt iroha-new-paired-2025/verified-original/verified.json。

### 2026-12-28 20:29 JST Dot
色葉上34・58、中40コマ。429候補から48抽出2.65秒。32項両字段登録（628113→628145）、匿名64/64。receipt iroha-new-paired-2027/verified-original/verified.json。

### 2026-12-28 20:32 JST Dot
色葉上62・64、下16・11コマ。381候補から48抽出2.65秒、40項両字段登録（628169→628209、並行24追加は別）、匿名80/80。receipt iroha-new-paired-2030/verified-original/verified.json。

### 2026-12-28 20:35 JST Dot
色葉中23・44・72、下96コマ。333候補から48抽出2.70秒、34項両字段登録（628209→628243）、匿名68/68。receipt iroha-new-paired-2032/verified-original/verified.json。毎時報告20:35 accepted （通知ID省略）: 公開628243(+471)、言海36349/39409、辞林35079、大日本111040、色葉3472、下學2219、節用7169（7377/7752朱点、残375）、KRM32607。

### 2026-12-28 20:38 JST Dot
色葉上49、中56、下11・53コマ。285候補から48抽出2.74秒、38項両字段登録（628243→628281）、匿名76/76。receipt iroha-new-paired-2036/verified-original/verified.json。

### 2026-12-28 20:42 JST Dot
色葉下21・41、上98・82、中108コマ。237候補から48抽出2.74秒、34項両字段登録（628282→628316、並行1追加は別）、匿名68/68。receipt iroha-new-paired-2040/verified-original/verified.json。

### 2026-12-28 20:48 JST Dot
色葉13コマから96候補を3.19秒で抽出、73項両字段登録（628316→628389）、匿名146/146。25件完全一致を原画で確認しOCR再転記不要、48件訂正。96候補への拡張は34件/91.07秒=22.4項/分→73件/214.39秒=20.43項/分で、速度改善とは認めない。原画の字の判読と訂正が主な時間。receipt iroha-new-paired-2044/verified-original/verified.json。

### 2026-12-28 20:53 JST Dot
辞林短語義130残候補をUniDic一致で絞り19原画像（14コマ）。15確認中2件は既存同一見出し・読み競合としてROLLBACKで拒否。13全文新規登録（628415→628428）、fresh匿名13/13。79秒=9.87項/分、異なる対象のため色葉との速度比較不可。残り4不明・多義境界保留。次の事前同名除外用 review_priority.py が2競合＋13実登録済み15/15を1.63秒で検出。次回新規処理時に適用し、原画確認前に同名検索競合候補を別キューへ。receipt jirin-dense-full-20261228-2052/verified.json、prefilter-proof.json。

### 2026-12-28 20:57 JST Dot
辞林109短語義残候補に同一見出し・読み事前検査適用、該当0件（2.60秒、座標照合込み）。36候補9コマ中26全文登録（628452→628478）、preview初回合格、fresh匿名26/26。manifest→fresh 72.40秒、21.55項/分（前回13/79秒=9.87項/分、異なる候補なので比較実測のみ、速度倍率の実証ではない）。10件保留。次は残73短語義の難易度を見直し、色葉の短い対照読みも進める。receipt jirin-dense-full-20261228-2055/verified.json。

### 2026-12-28 20:59 JST Dot
色葉93残候補から48件10コマを2.92秒抽出、原画像確認26見出し・傍訓を本番登録（628482→628508、同時追加4は別）、fresh匿名52/52、90.08秒=17.32項/分。前回の狭い高収率レーンが尽きつつある（残45、22件は曖昧保留）、未確定の読みを推測登録しない。receipt iroha-new-paired-2057/verified-original/verified.json。次はJirin残73の短語義または他の実画像確定済み候補を本番反映する。

### 2026-12-28 21:03 JST Dot
色葉の単一近接傍訓レーン残45を全候補原画確認し25候補中1同名競合をrollback検出、24項登録（628508→628532）、fresh匿名48/48、97.72秒。狭いレーンの未検査0、難読・範囲曖昧は保留。累計531項両字段登録。次のボトルネックは傍訓が抽出されていない原画見出し。読み未設定の候補だけ対象に、既登録見出し・出典矩形を除外し904候補、80コマ、72候補2コマを3.18秒で用意。iroha-head-only-2103/manifest.json と sheet-0〜7.png 準備済、まだ未照合・未登録、次回はこのボードから開始。原画で確実に独立した大字見出しだけ登録、読み・語義を未確定のまま保持する。

### 2026-12-28 21:09 JST Dot
色葉の傍訓なし見出し専用レーン：原画144候補中129見出しを登録（61+68、628532→628661）、匿名129/129、読みと語義nullを129/129確認。前半61件は準備後の待機を含む219.84秒。次は前処理3.59秒・manifest→fresh105.76秒で68件、38.58見出し/分（読み・語義は別工程なので両字段速度には換算不可）。105件は既存OCR表記を原画で一致確認、24件訂正。残760候補、保留15。receipt iroha-head-only-2103/verified-original/verified.json、iroha-head-only-2107/verified-original/verified.json。次回同レーンを続ける。曖昧な小字・注記・異版は登録しない。

### 2026-12-28 21:16 JST Dot
色葉見出し専用 +63（628661→628724、匿名63/63、142.08秒）+79（628739→628818、匿名79/79、127.41秒、37.20項/分）。96候補12枚組は72枚組より速度向上未証明。原画312候補中、表記一致218、修正・保留94。歴史UniDic実ファイル296MBを1.16秒で照合、既照合312候補でUniDic一致162のうち原画表記一致143（88.27%）、非一致150のうち75（50%）。校訂済みを意味しない。残591候補中258一致。優先順を変えた96候補6コマを3.23秒で生成、未照合。DBの単純なUniDic sourceキー照合は0件だったため採用せず、実UniDicファイルで確認。次のバッチは iroha-head-only-2116/manifest.json と sheets を使用、既存候補は保留のまま。累計271見出し、全件匿名271/271、読み・語義未確定。receipt 2111,2113、2116/retrospective-file.json。

### 2026-12-28 21:26 JST Dot
色葉UniDic優先96候補を原画確認、84見出しを本番登録（628837→628921、匿名84/84、122.96秒＝40.99件/分、原文一致73、訂正11、保留12）。累計355見出し、原画未検査候補495（保留は別）。読み語義は未確定。全工程での読み取得速度を測るため、直近355頭語の既存OCR近接領域を0.25秒検査したが純仮名候補は57、うち多くが隣項。最初の20見出しを原画拡張クロップで確認し7傍訓候補、4読みの画像座標付き追補のみ登録（見出し数不変、現行628924、匿名8/8）。3件は既存の隣接項矩形との衝突で保留、13は直近に明確な読みがないか不確定。212.39秒で4追加は二段方式の完全な組合せを速くする証拠ではない。今後は読みが実際にある場合に限り頭語と同じ画像確認で捕捉、原画にない・同参照の項は確認状況を明示し、後から無用な画像探索を繰り返さない。receipt iroha-head-only-2116/verified-original/verified.json、iroha-reading-from-heads-2121/verified-original/verified.json。

### 2026-12-28 21:33 JST Dot
一度の原画確認で頭語と読みを扱う色葉48候補を試し、35見出し中10読みも登録（628924→628959）、fresh匿名45/45、230.69秒。読みが未確定の25見出しとは明確に区別。1px余白重複を原画で再切出し確認後に修正、guard維持。直近の頭語単独84/122.96秒より遅い、異なる成果物を同じ速度指標にしない。次の手作業ボトルネックである小字矩形の自動提案を、既存OCR位置と画像の連結成分で実測：初版5/10、2系統＋OCR矩形8/10（各IoU≥.5）だが独立7手動領域では4/7、合計70提案で精査量が増えるため不採用。判読を推測や自動登録へ置換しない。次は既存OCRの明示仮名位置のある候補を優先し、ない場合も見出しと読みを同時に確定できる条件を探す。未検査447候補、追加保留別。receipt iroha-head-with-ruby-2127/verified-original/verified.json、proposal-evaluation.json、proposal-holdout.json。

### 2026-12-28 21:37 JST Dot
色葉の候補445から96を原画照合して73見出し登録（628980→629053）、fresh匿名73/73、123.94秒（35.34件/分）。読み・語義未確定。累計463見出し（うち14読み確認）、単一傍訓両字段531。残349未検査候補、その他保留別。receipt iroha-head-only-2134/verified-original/verified.json。
21:37本番snapshot：公開629053、言海36415/39409、辞林35118、大日本111063、色葉4130（原典3432＋公開翻刻698）、下學2309、節用7169、朱点7377/7752残375、KRM32607、24資料5,532コマ18804828文字。
21:38毎時報告 accepted （通知ID省略）、前回628243→629053（+810）、重複送信不要。
- 2026-12-28 21:42 JST: Dot Iroha head-only 2140 reviewed 96 from 8 original pages: 51 OCR-exact +29 corrected =80 registered; 16 held. Anonymous 80/80, reading/senses NULL. 78.79s end-to-end packet receipt (60.92 headwords/min); production total 629053→629133. Eligible narrow queue 347 before packet, nominal 251 not examined. No full-gloss or reading completion claim.
- 21:46 JST: 2143 reviewed 96: 58 confirmed, 2 same-source duplicate keys held at preview; registered 56; anonymous 56/56; 92.48s=36.33 headwords/min. Queue nominal remaining153. 38 marks held plus 2 duplicates, no readings/senses.
- 21:49 JST: 2147 reviewed 96: 57 confirmed, 1 existing duplicate held at preview; 56 registered; anonymous 56/56, 99.64s=33.72/min. Nominal remaining narrow head-only lane 56 candidates. Headword-only is not full editorial completion.
- 21:53 JST: Jirin 2150 direct originals, 30/36 full headword+reading+sense published; anonymous 30/30 from fresh connection. DB total 629250→629280, six held. Receipt same bytes with source-page repeated reads eliminated: 30 reads (119,079,285 bytes)→11 (43,227,508 bytes), 4 interleaved fresh-process runs median 0.55349s→0.51686s, no claim of cold storage timing or whole-process speedup.
- SQL existing-citation alternative rejected: 30 real registered overlaps exactly equal, 11 pages, 3 fresh transactions median old 0.23934s vs new 0.35574s (new 48.6% slower). Original guard retained. Only verified duplicate file read elimination was adopted in temporary 2150 build.
- 21:55 JST: Jirin 2153 examined remaining36 short noun candidates; 32 full entries (head/read/sense) registered and fresh anonymous32/32. Total 629280→629312. Narrow short-noun lane exhausted; 4 held (numbered or uncertain/merged context), plus earlier holds. Reuse same single-read build.
- 21:58 JST: Jirin broad single-noun candidate rank on missing original pages: 2,691 eligible after live duplicate/positional exclusions across454 pages. Source folder contained only107 JPEGs. Exact NDL IIIF canvas/manifest/byte SHA receipt acquisition 12 pages in4.7529s (121 candidates), next50 in19.1579s (658 candidates), zero errors. Full-res 62 originals, 779 newly reviewable; no OCR rerun. Stored in established .runtime/.../scans/863016 (167+ originals). Records remain unedited until reviewed.
- 22:00 JST: 2159 selected 36 candidates with page densification and separate single-sense lane (724/779 clean priority, 55 held for context/numbered). Original sort touched34 pages/36; new sort touched2 pages/36, selecting 28+8. Actual 32 full reading/sense entries registered and fresh anonymous32/32; total629312→629344. OCR systematic しん/じん substitutions corrected from originals. Four holds. Selection comparison is not same-item throughput benchmark; page reads reduced by schedule. 2156 33 long-candidate manifest still PENDING (mostly merged/numbered; must review or explicitly retain), no false claim of processed. 2159 manifest.pending.json is unreviewed alternate selection, not excluded by the current manifest glob.
- 22:04 JST: Jirin 2202 another 36 from2 pages; 31 full entries registered, fresh anonymous31/31, total629344→629375; 5 held mixed/numbered. Dense page batches maintained.
- 22:08 JST: Jirin 2205 batch36, selected4 original pages, registered33 full entries, anonymous33/33, total629375→629408. Three merged or unclear candidates held. Remaining clean pool649 before current batch, nominal613; broad 700 before packet.
- 22:13 JST: Jirin 2210 36 candidates from3 pages, 33 verified head/read/sense, one held after anonymous API test (旅用; definition 前條に同じ。; reason not yet isolated), 32 registered + fresh32/32; total629408→629440. Three boundary/unclear holds. Generic cross-reference pagination diagnostic next, before any retry; first rollback had no writes.
- 22:14 JST: 旅用 hold caused by first page cutoff, not missing DB/index. Rollback diagnostic proved detail/head pass and exact sense at offset200, page84. Kept original guard and added bounded real pagination fallback (offsets0–900, exact sense ID+entry ID, original detail/head/verify_search all retained; absent or beyond bound rejects), preview+apply+fresh pass. Registered 1, 629460→629461 (20 concurrent other registrations since previous snapshot). ~/temp/dot/kojimaru/jirin-crossref-2214/paginated_checks.py. Future Jirin batches may copy the wrapper and import replacement; apply and verify through the same wrapper, not disable search validation. No repository-wide change.
- 22:17 JST: Jirin 2215 packet36, 6 pages, 34 full entries registered 629478→629512, fresh anonymous34/34. One generic crossreference found at offset200 using fallback; two unclear/merged held.
- 22:18 JST: duplicate validation fallback eliminated without reducing checks. On same34 live entries, 4 paired fresh transactions old median0.265151s→new0.154037s (1.72x, 41.9% shorter validation window only), all exact; both rejected modified expected definition (no DB mutation). New paginated_once.py returns exact missing IDs from batched check, paginates only those; next batch imports it for preview/apply/fresh. Evidence pagination-benchmark.json. No full-workflow speedup claim.
- 22:22 JST: Jirin 2220 enlarged packet48 from3 pages, 38 registered full entries; fresh anonymous38/38 using paginated_once.py throughout (preview/apply/fresh). Total629512→629550. Ten held boundary/numbered/unclear. Next continue from560ish broad eligible before batch minus48; no duplicate work.
- 22:25 JST: Jirin 2223 packet48 from6 pages: 45 complete head/read/sense registered and fresh anonymous45/45; three boundary holds. Total629550→629595. 48-candidate pipeline stable.
- 22:28 JST: Jirin 2225 packet48 (4 pages); 46 visual confirmed, 1 duplicate/source overlap blocked in rollback preflight, 45 committed + fresh anonymous45/45. Total629602→629647; 7 concurrent other registrations since previous result. Two mixed boundaries held.
- Jirin 2230 packet48 from5 pages: 40 fully confirmed and registered, fresh anonymous40/40. Total629667→629707 (20 concurrent other registrations since previous snapshot). Eight unclear/merged held.
- Jirin 2235 packet48 from5 pages: 42 fully confirmed and registered, fresh anonymous42/42. Total629726→629768 (19 concurrent other registrations since previous snapshot); six boundary/unclear holds.
- Jirin 2240 packet48 from7 pages: 37 confirmed, one concurrent duplicate/source overlap held from rollback preview; 36 registered and fresh anonymous36/36. Total629769→629805. Remaining single priority 255 before packet, nominal207 unexamined; broad294 before packet, nominal246. Eleven unclear/merged holds plus duplicate. 22:38 hourly DM already sent.

- 22:45 JST: 辞林48候補・7原画像、36項全語義照合→本番登録・新規匿名完全一致36。12保留。

- 22:50 JST: 辞林48候補・8原画像、33項全語義照合→本番登録・新規匿名完全一致33。15保留。

- 22:53 JST: 辞林48候補・13原画像、27項照合、既存と競合2を保留、25項本番登録・新規匿名完全一致25。

- 22:55 JST: 辞林48候補・8原画像、34項照合、既存と競合1を除外、33項本番登録・新規匿名完全一致33。

- 22:57 JST: 辞林48候補・9原画像、34項全語義照合→本番登録・新規匿名完全一致34。14保留。

- 23:00 JST: 辞林48候補・7原画像、33項照合、競合1保留、32項本番登録・新規匿名完全一致32。

- 23:05 JST: 辞林48候補・6原画像、28項照合、競合2保留、26項本番登録・新規匿名完全一致26。

- 23:10 JST: 辞林48候補・16原画像、30項照合、競合2保留、28項本番登録・新規匿名完全一致28。

- 23:13 JST: 辞林48候補・9原画像、29項全語義照合→本番登録・匿名完全一致29。19保留。

- 23:15 JST: 辞林48候補・10原画像、31項全語義照合→本番登録・匿名完全一致31。17保留。

- 23:20 JST: 辞林48候補・6原画像、27項全語義照合→本番登録・匿名完全一致27。21保留。

- 23:23 JST: 辞林48候補・6原画像、28項全語義照合→本番登録・匿名完全一致28。20保留。

- 23:25 JST: 辞林48候補・10原画像、32項照合、競合2保留、30項本番登録・匿名完全一致30。

- 23:27 JST: 辞林48候補・8原画像、25項照合、競合1保留、24項本番登録・匿名完全一致24。

- 23:30 JST: 辞林48候補・12原画像、23項全語義照合→本番登録・匿名完全一致23。25保留。

- 23:35 JST: 辞林48候補・7原画像、27項全語義照合→本番登録・匿名完全一致27。21保留。

- 23:40 JST: 辞林48候補・8原画像、30項照合、競合1保留、29項本番登録・匿名完全一致29。

- 23:45 JST: 辞林48候補・8原画像、25項全語義照合→本番登録・匿名完全一致25。23保留。

- 23:50 JST: 辞林48候補・7原画像、22項全語義照合→本番登録・匿名完全一致22。26保留。

- 2026-12-28 23:55 辞林48候補から29項（原画像・読み・語義・境界確認）を本番登録、fresh anonymous 29/29、全公開630454→630483。未確定19項は保留。

- 2026-12-29 00:00 辞林48候補から26項を本番登録、fresh anonymous 26/26、全公開630483→630509。保留22項。

- 2026-12-29 00:05 辞林48候補から18項本番登録、fresh anonymous 18/18、全公開630509→630527。原画像20コマ8.14秒取得で137候補追加。

- 2026-12-29 00:10 辞林48候補から34項本番登録、fresh anonymous 34/34、全公開630548→630582。保留14項。

- 2026-12-29 00:15 辞林48候補から34項本番登録、fresh anonymous 34/34、全公開630582→630616。保留14項。

- 2026-12-29 00:20 辞林48候補から22項本番登録、fresh anonymous 22/22、全公開630634→630656。原画像20コマ8.23秒で120候補を確保。

- 2026-12-29 00:25 辞林48候補から30項本番登録、fresh anonymous 30/30、全公開630660→630690。保留18項。

- 2026-12-29 00:30 辞林48候補から26項本番登録、fresh anonymous 26/26、全公開630690→630716。原画像20コマ8.69秒で104候補確保。

- 2026-12-29 00:35 辞林48候補から30項本番登録、fresh anonymous 30/30、全公開630735→630765。保留18項。

- 2026-12-29 00:40 辞林48候補から23項本番登録、fresh anonymous 23/23、全公開630778→630801。原画像20コマ8.16秒、89候補確保。

- 2026-12-29 00:45 辞林48候補から30項本番登録、fresh anonymous 30/30、全公開630801→630831。保留18項。

- 2026-12-29 00:50 辞林48候補から24項本番登録、fresh anonymous 24/24、全公開630864→630888。重複・範囲衝突2項はロールバック検査で拒否、別途保留。

- 2026-12-29 00:55 辞林単一語義の準備済候補が4まで減少。2項本番登録・匿名2/2、全公開630892→630894。原画像80コマを31.67秒で取得し254候補を追加確保（20コマ×4）。

- 2026-12-29 00:57 辞林原画像追加取得直後に48候補を再選定し32項本番登録、fresh anonymous 32/32、全公開630904→630936。

- 2026-12-29 01:00 辞林48候補から32項本番登録、fresh anonymous 32/32、全公開630940→630972。保留16項。

- 2026-12-29 01:05 辞林48候補から23項本番登録、fresh anonymous 23/23、全公開630972→630995。保留25項。

- 2026-12-29 01:10 辞林48候補から23項本番登録、fresh anonymous 23/23、全公開630995→631018。原画像80コマ31.72秒取得、135候補を追加準備。

- 2026-12-29 01:15 辞林48候補から32項本番登録、fresh anonymous 32/32、全公開631082→631114。保留16項。

- 2026-12-29 01:20 辞林48候補から23項本番登録、fresh anonymous 23/23、全公開631120→631143。保留25項。

- 2026-12-29 01:25 JST: 辞林22項の見出し・読み・語義を原画像照合、本番631143→631165、別接続匿名検索22/22。短文優先候補の未取得原画像52/52を20.63秒で取得。残0、次は長文・品詞別レーンを拡張。

- 2026-12-29 01:30 JST: 辞林22項を登録、本番631165→631187、匿名検索22/22。長文候補へ拡張済み、未確定は保留。

- 2026-12-29 01:35 JST: 辞林10項＋誤結合候補から独立した6項＝16項登録。匿名検索16/16。派生6項の親OCR候補6/6非昇格のまま保持済み。本番631249。短文レーン枯渇後の複数項混在を分離する手順を実証。

- 2026-12-29 01:40 JST: 派生26項を登録、匿名検索26/26・親候補保持26/26。本番631249→631275。次は元候補全体の長さ制約を掛ける前に先頭独立項を抽出。

- 2026-12-29 01:45 JST: 分離27項本番登録・匿名検索27/27・親候補保持27/27、631275→631302。

- 2026-12-29 01:50 JST: 分離27項本番登録・匿名検索27/27・親候補27/27、631370→631397。次は誤結合内の後続見出しを抽出。

- 2026-12-29 01:55 JST: 誤結合内部後続20項本番登録・匿名検索20/20、親17/17状態不変、631400→631420。

- 2026-12-29 02:00 JST: 後続25項本番登録、匿名25/25・親22/22不変、631420→631445。

- 2026-12-29 02:05 JST: 後続21項本番登録、重複1項除外、匿名21/21・親20/20不変、631445→631466。

- 2026-12-29 02:10 JST: 後続17項本番登録、匿名17/17・親16/16不変、631530→631547。全25,064候補の構造的ボトルネックを計測：非連続8,594、次見出し候補欠落4,987。次見出しの領域回収レーンを検証。

- 2026-12-29 02:15 JST: 全見出し位置から境界復元した15項本番登録、匿名15/15、631554→631569。非連続範囲のうち後方転倒3,582、前方間隙5,744（全候補、読み等の別条件を除く）を分類。空白のみの間隙を独立対象化し、原画像確認は維持。

- 2026-12-29 02:20 JST: 9項＋4分離項＝13項登録、匿名13/13、親4/4不変。公開631618。非連続候補は全原OCR範囲で一意に再構成し、原画像照合を維持する方式へ。

- 2026-12-29 02:25 JST: 再構成16項本番登録、重複1項除外、匿名16/16・親16/16不変、631618→631634。次はUniDic一致を優先し、判読成功率改善を測る。

- 02:30 JST 辞林: 20項本番登録、重複源1項除外。原候補20/20保持、独立匿名取得20/20。公開631693。

- 02:35 JST 辞林: 18項本番登録、原候補18/18保持、独立匿名取得18/18。公開631711。

- 02:40 JST 辞林: 20項本番登録、原候補20/20保持、独立匿名取得20/20。公開631731。

- 02:45 JST 辞林: 15項本番登録、原候補15/15保持、独立匿名取得15/15。公開631824。

- 02:50 JST 辞林: 17項本番登録、原候補17/17保持、独立匿名取得17/17。公開631847。

- 02:55 JST 辞林: 12項本番登録、重複1項除外、原候補12/12保持、独立匿名取得12/12。公開631859。

- 03:00 JST 辞林: 12項本番登録、原候補12/12保持、独立匿名取得12/12。公開631907。

- 03:05 JST 辞林: 19項本番登録、原候補19/19保持、独立匿名取得19/19。公開631927。

- 03:10 JST 辞林: 8項本番登録、原候補8/8保持、独立匿名取得8/8。公開631974。

- 03:15 JST 辞林: 6項本番登録、原候補6/6保持、独立匿名取得6/6。公開632017。

- 03:20 JST 辞林: 27項本番登録、原候補27/27保持、独立匿名取得27/27。公開632045。

- 03:25 JST 辞林: 23項本番登録、原候補23/23保持、独立匿名取得23/23。公開632069。

- 03:30 JST 辞林: 16項本番登録、原候補16/16保持、独立匿名取得16/16。公開632116。原OCR列順が乱れた項目の物理順を復元。

- 03:35 JST 辞林: 21項本番登録、原候補21/21保持、独立匿名取得21/21。公開632137。

- 03:40 JST 辞林: 19項本番登録、原候補19/19保持、独立匿名取得19/19。公開632200。

- 03:45 JST 辞林: 19項本番登録、原候補19/19保持、独立匿名取得19/19。公開632250。

- 03:50 JST 辞林: 21項本番登録、重複2項除外、原候補21/21保持、独立匿名取得21/21。公開632275。

- 03:55 JST 辞林: 24項本番登録、親候補24/24保持、独立匿名取得24/24。公開632325。

- 04:00 JST 辞林: 25項本番登録、親候補25/25保持、独立匿名取得25/25。公開632350。

- 04:05 JST 辞林: 26項本番登録、親候補26/26保持、独立匿名取得26/26。公開632376。

- 04:10 JST 辞林: 13項本番登録、親候補13/13保持、独立匿名取得13/13。公開632445。

- 04:15 JST 辞林: 17項本番登録、親候補17/17保持、独立匿名取得17/17。公開632463。

- 04:20 JST 辞林: 18項画像照合、座標重複12項を登録前拒否、6項本番登録、親候補6/6保持、匿名6/6。公開632469。微小接触例は採用せず、事前狭義OCR重複検査のみ採用。

- 04:25 JST 辞林: 16項本番登録、親候補16/16保持、独立匿名取得16/16。公開632486。座標と原OCR範囲の厳密事前検査により今回は登録予定全件が重複なし。

- 04:30 JST 辞林: 16項本番登録、親候補16/16保持、独立匿名取得16/16。公開632522。次はOCR順不整合から紙面同一縦列の復元候補を試験。

- 04:35 JST 辞林: 段末紙面復元6項本番登録、親候補6/6保持、独立匿名取得6/6。公開632528。段末では左側の本文継続を除外する追加確認が必要で、通常の厳密候補選定へ戻す。

- 04:40 JST 辞林: 14項本番登録、親候補14/14保持、独立匿名取得14/14。公開632592。

- 04:45 JST 辞林: 9項本番登録、親候補9/9保持、独立匿名取得9/9。公開632613。

- 04:50 JST 辞林: 6項本番登録（2項独立見出し分割）、親候補6/6保持、独立匿名取得6/6。公開632635。次は括弧誤認識の見出し境界復元。

- 04:55 JST 辞林: 18項本番登録、親候補18/18保持、独立匿名取得18/18。公開632697。見出し括弧誤認識を拾う候補選定は登録18/18で実証。次はOCR句点欠落候補。

- 05:00 JST 辞林: 句点欠落候補25項確認、ほとんどが段跨ぎ欠損。平杆1項のみ物理順復元して本番登録、匿名1/1、親候補1/1維持。公開632701。句点条件緩和は不採用。

- 05:05 JST 辞林: 13項本番登録、親候補13/13保持、独立匿名取得13/13。公開632750。次は横罫線による同一段の物理順復元候補。

- 05:10 JST 辞林: 同一段から4項本番登録、親候補4/4保持、独立匿名取得4/4。公開632772。33候補中4項のため主系列は括弧境界復元を維持。

- 05:15 JST 辞林: 5項本番登録、親候補5/5保持、独立匿名取得5/5。公開632801。次は原NDL座標全量を使用した選定。

- 05:20 JST 辞林: 原NDL座標全量方式初回31/48項本番登録、親候補31/31保持、独立匿名取得31/31。公開632855。直前5/48より候補選定の実収率6.2倍、別候補群のため同一入力の処理速度比較ではない。

- 05:25 JST 辞林: 原NDL座標全量方式20/48項本番登録、親候補20/20保持、独立匿名取得20/20。公開632876。次バッチは72候補へ拡張試験。

- 05:30 JST 辞林: 72候補へ拡大した初回34項本番登録、親候補34/34保持、独立匿名取得34/34。公開632910。

- 05:35 JST 辞林: 72候補、確認25項のうち現行DB重複1除外、24項本番登録、親候補24/24保持、独立匿名取得24/24。公開633001。

- 05:40 JST 辞林: 8項本番登録、親候補8/8保持、匿名取得8/8。公開633048。残候補の語義長・別欄混入が増えたため、次は原OCR見出しアンカー品詞の拡張と短い連続範囲優先。

- 05:45 JST 辞林: 複合品詞拡張14項本番登録、親候補14/14保持、匿名取得14/14。公開633066。次は原候補が見出し1範囲しか持たない577件も全文座標で再構成。

- 05:50 JST 辞林: 原画像で別欄末尾を除外し15項登録、親候補15/15保持、匿名取得15/15。公開633085。本文末尾の大きな縦方向空白を利用して全候補から同型の再構成を試験。

- 05:55 JST 辞林: 縦列空白法30項本番登録、独立匿名取得30/30、公開633154。親候補参照の新ID対応漏れは修正（今回の親候補は登録後の確認のみ、前後比較未成立）。

- 06:00 JST 辞林: 縦列空白法21項本番登録、親候補21/21前後一致、独立匿名取得21/21、公開633176。

- 06:05 JST 辞林: 縦列空白法12項本番登録、親候補12/12前後一致、独立匿名取得12/12、公開633214。次は物理空白の候補抽出閾値100→60pxの試験。

- 06:10 JST 辞林: 60px候補方式20項本番登録、親候補20/20前後一致、独立匿名取得20/20、公開633264。候補選定閾値35pxを追加試験、実登録ガードは不変。

- 06:15 JST 辞林: 35px候補方式13項本番登録、親候補13/13前後一致、独立匿名取得13/13、公開633309。次は見出し本文が同一OCR矩形にある候補の文字範囲を分割して一括検出。

- 06:20/22 JST 辞林: 同一矩形分割12項本番登録、親候補・匿名12/12、公開633321。次は全取得画像の左右頁別段境界を座標密度から計算し、物理順復元。

- 06:25 JST 辞林: 47項本番登録、親候補47/47前後一致、独立匿名取得47/47。公開633411。左右頁別段境界方式。

- 06:28 JST 辞林: 26項本番登録、親候補26/26前後一致、独立匿名取得26/26。公開633438。左右頁別段境界方式。

- 06:32 JST 辞林: 37項本番登録、親候補37/37前後一致、独立匿名取得37/37。公開633475。左右頁別段境界方式。

- 06:37 JST 辞林: 29項本番登録、親候補29/29前後一致、独立匿名取得29/29。公開633507。左右頁別段境界方式。

- 06:42 JST 辞林: 24項本番登録、親候補24/24前後一致、独立匿名取得24/24。公開633531。左右頁別段境界方式。

- 06:49 JST 全辞書横断: 原OCR引用文字列と公開項目の範囲を一括突合。未昇格候補881件は全範囲が既存公開項目に覆われる（辞林470、下學集375、色葉32、大日本4）。現在のscan-packetsには823件残存（辞林449、下學374）。新規登録の候補からのみ除外可能。校訂済み扱いにはしない。根拠 ~/temp/dot/kojimaru/coverage-audit-20261229-0648/covered.json。

- 06:50 JST 範囲全一致881件のうち現在の登録キュー823件を新規挿入専用キューから除外。原キューはSHA一致のまま保持、除外項目は校訂専用として分離。~/temp/dot/kojimaru/coverage-audit-20261229-0648/new-registration-scan-packets.jsonl。既存原OCRとMetalの独立照合試験56範囲0.051秒、本文32範囲の両者一致14中3誤り、無人校訂として不採用。

- 06:53 JST 辞林: 全原NDL座標から旧抽出にない完全見出し2,676、厳密表記候補774、ライブ原文重複567除外、新規未校訂専用候補207（本文39）を登録。全207匿名検索関数成功。公開校訂済み件数に算入しない。

- 06:56 JST 辞林: 新規未校訂候補から原画像段別復元18件、9項を公開DBに登録、親候補9/9前後一致、独立匿名検索9/9。公開633608。次は残り候補の独立認識スコア付き72件（校訂は必ず原画像）。

- 07:03 JST 辞林: 本文なし758候補から既存OCR段・列再構成95件（厳密単一矩形部分抜粋84、境界推定11）と追加の明示品詞後の原文部分15件、合計110本文候補を未校訂専用に追加。原文引用一致、匿名本文取得110/110、登録0.293+0.279秒。既存公開校訂件数に加えない。

- 07:07 JST 辞林: 独立認識の優先順候補72件から別欄混入を原画像で除去して16項本番登録、親候補16/16前後一致、独立匿名16/16。公開633670。次は追加本文110件の同一矩形分割候補10件。

- 07:15 JST 色葉字類抄: 欠けていた原画像48/48（1130候補、14.63秒、既存画像を再取得せず）、見出し+傍訓33確認、重複1除外、32本番登録・独立匿名32/32。語義・注記未確定。公開633734。辞林同一矩形8項追加、匿名8/8（公開633680時点）。

- 07:18 JST 色葉字類抄: 7コマから120見出し候補を一括選定、80原本見出し確定・本番登録（読み・注記未確定）。匿名80/80、153.32秒（31.31項/分）、DB書込2.74秒、本番633814。次120項を準備。

- 07:20 JST 色葉字類抄: 全コマ文脈で分類欄混入3件と字形疑義1件を発見。直前に追加した4件のみ可逆退避し本番項目から撤回、原OCR・OCR候補・領域参照は保持。他項目変更なし。分類ラベルを候補優先キューから除く。未取得原本をさらに48コマ（候補774、15.21秒）取得、エラー0。
- 07:21 JST 色葉字類抄: 次の120候補から見出し52項を本番登録、匿名52/52、読み・注記・語義未確定。公開633892。07:23、旧ペアシートの19件中17件が既存（重複チェックで拒否）と判明、未登録2項のみ見出し・傍訓確認登録、匿名2/2、本番633894。今後、既存シートの再使用にも最新DBの事前突合を必須とする。次の新規48コマから分類欄除外・大字と読みに限定した新しいペア候補を準備。

- 07:26 JST 色葉字類抄: 新規96候補（分類欄・小字除外、17原画像）を確認し30の見出し＋傍訓を本番登録。匿名30/30、語義未確定、公開633924。比較対象辞書の独立見出し＋読み完全一致は96候補中0件（同じ色葉の新規登録を除外）、この方法による自動校訂は不採用。分類見出し疑義143件を別キューに抽出し、次の120見出し候補を808件から選定（3.76秒）済み。未確認を校訂扱いしない。

- 07:29 JST 色葉字類抄: 分類欄・小字を事前分離した120候補から原本見出し56項を本番追加、匿名56/56、読み・語義未確定。86.77秒（38.72見出し/分、別候補のため前バッチとの厳密比較ではない）、SQL2.42秒。公開634007。

- 07:34 JST 色葉字類抄: 処理を216候補（21コマ）に拡大、選定4.18秒、全シート確認→92見出し登録→独立匿名92/92、123.41秒（44.73見出し/分、別候補、全項校訂速度ではない）、SQL2.38秒、公開634147。読み・語義未確定。残る原画未確認候補を引き続き処理。

- 07:34 JST 色葉字類抄: さらに未取得原本48/48、候補510件、14.06秒・エラー0（前の96コマは再取得なし）。次216候補を新規画像も含めて選定、~/temp/dot/kojimaru/iroha-head-only-20261229-0745/。次は全シートを新規確認して登録。

- 07:38 JST 色葉字類抄: 216候補から77見出し（読み・注記・語義未確認）を本番登録、匿名77/77、185.46秒、SQL2.54秒。全体634272（06:39の633507から+765）、言海36890/39409（+14語義）、辞林37853（+57）、大日本112254（+291）、色葉4739（+417）、下學2905、節用7257、KRM32607。節用朱点7465/7752（287残）。定期DM送信済み。次は別の短いペア候補と色葉の残見出し。

- 07:39 JST 次の色葉傍訓付き96候補（26コマ、175候補から3.65秒で選択）を準備。~/temp/dot/kojimaru/iroha-new-paired-20261229-0750/compact-0.png〜7.png、未レビュー。分類欄・小字・本番既存引用を事前除外。原画像照合から開始する。

- 07:43 JST 色葉字類抄: 96候補の原本照合から見出し・傍訓の38項を追加（語義・注記未確定）、独立匿名38/38、SQL7.49秒、本番634310。残っていた未取得原本27/27コマを8.39秒で取得（159候補、再取得なし、エラー0）。未審査ペア候補87件を47コマから選定、4.37秒、次のシート準備済み（~/temp/dot/kojimaru/iroha-new-paired-20261229-0755/compact-0.png〜7.png）。未審査、次回原本照合。

- 07:48 JST 色葉字類抄: 87候補から見出し・傍訓35項追加、独立匿名35/35、語義注記未確定。SQL7.09秒、本番634375（他担当追加も含む）。根本原因の一つは旧段組み判定が大字の直下にない小字読みを除外すること。原OCR位置から横方向・下方向の近傍を探索し、旧未対応218候補を0.34秒で抽出、6候補は複数位置で保留。既存原本確認73項で位置71/73を再現（文字列の正しさを保証するものではない）。最新DB範囲・分類欄・同時作業を除外、89候補（65コマ）を6.02秒で準備。~/temp/dot/kojimaru/iroha-wider-paired-20261229-0800/compact-0.png〜7.png、未確認。自動校訂はしない。

- 07:53 JST 色葉字類抄: 拡張傍訓位置候補89のうち先頭24を確認し、別項・別欄の読み混入が多発するため近傍だけの方法は不採用（残65は未審査、候補証拠保存）。代わりに新規216見出しを全シート照合し87確定、既存重複1を除外、86登録・独立匿名86/86。117.08秒（44.07見出し/分）、SQL2.33秒、全体634482。読み・語義未確定。直前登録86のうち53について原本の余白付き傍訓候補シートを1.34秒で生成（~/temp/dot/kojimaru/iroha-reading-recovery-20261229-0805/context-0〜6.png）。未審査。読みの実際の位置を選択し、既存頭項へ追加。既存登録を増やすだけでなく不足フィールドを埋める。ユーザー07:53「遅い！！」に返信済み、次回は速度改善の実効結果を示す。
- 07:57 JST 最新の既確認済み登録計画v235を一括DB照合：言海3,895/3,895・節用6,486/6,486のreadyは全て登録済み（未登録0）。処理の滞留はここではない。DHSJR（https://github.com/daikaku/DHSJR）を調査、前田本の字音注データでNDL黒川本とは別、CC BY-NC-SA 4.0のため本番への一括転用は未実施。課題は全辞書の語義・注記、候補の画像認識に絞る。

- 08:03 JST 色葉: 既存86見出しの不足フィールド用53候補から14項の読みに9・語義4・注記2を追加反映。原本見出し引用・旧校訂証跡を保持、項目総数は増やさず（634516時点）、独立匿名14/14。プレビュー3.42秒、実反映3.29秒。~/temp/dot/kojimaru/iroha-reading-recovery-20261229-0805/verified-original/apply.json。言海の残2,508項時点の内訳：既存校訂案2,394＋参照112、原OCR領域一致138、画像既確認領域34、位置推定932、本文境界要確認1,404。既存校訂案は全語義逐字転写ではない例あり、すでに別API検索可能。Codex側の対象につき無断で全量校訂済み昇格しない。ユーザー08:02「遅い！」に速度の根本改善を指示された。

- 08:07 JST 独立したNDL古典籍OCR-Lite（公式コミット8293e0e、42MB認識モデル）を原本確認済み色葉87見出しで検証。推論2.89秒、正字一致38/87、元OCR66/87、両者一致33のうち誤り2。3種前処理を追加6.78秒、4 variants全部同じでも23件中1誤り。無人校訂として不採用。辞林の既存原本確認428領域でApple Visionの独立比較も開始（~/temp/dot/kojimaru/koten-independent-20261229-0805/apple-vision、session21210実行中、ANE sandbox警告、結果未確定）。全辞書の未校訂候補本文欠落：大日本376、辞林648、色葉3027、下學483、節用263。後3辞書は見出し/小字注記型で既存body欄未実装。既存OCR座標から原文注記部分抜粋を抽出する方法を次回試験、語義として無人昇格しない。言海の既存校訂案とOCR一致117/138だが多くがすでに未校訂本文抜粋登録済み（135/138）、全語義の逐字校訂を示さない。

- 08:14 JST ユーザー「遅い！」→「lispectでこの処理を高速化可能？」→「pythonで良ければそれで良いが」。Python続行、処理言語変更不要。言海2394校訂案と全原OCRの厳密文字列照合0.056秒、129ページ唯一一致、うち126は既存の引用内（122既に本文抜粋有、4未登録）、3は引用外。自動昇格の大幅な余地なし。古辞書3773未校訂項の機械注記探索0.15秒で13候補しかなく、誤帰属も見られるため未登録。色葉残る大字見出し候補330全件（93コマ）を6.91秒で選定し、先頭72を目視した（23候補確認、未登録）。次は ~/temp/dot/kojimaru/iroha-head-only-20261229-0815/sheet-4.png〜18.png（partial-review.jsonに1〜72の確認済み）。このバッチを最後まで確認し一括登録。Apple Vision session21210はまだ実行中、ANE警告あり、完成結果未確認。

- 08:19 色葉字類抄: 原画像見出し330候補を仕分け、112件を見出しのみ追加。読み・語義未設定。登録2.4825秒、匿名112/112確認、公開総数634782（登録直後）。誤認・別項混在候補は不採用。作業資料 iroha-head-only-20261229-0815。次は辞林の見出し・読み・語義を優先。

- 08:23 JST 辞林：原画像の語義末尾と隣項の混入を分離、18件の全語義候補のうち12件は既登録IDで除外。残6項（家政、撮影、變種、忍術、返璧、立脚地）を実登録・別接続匿名6/6、公開634788。証拠 jirin-boundary-trim-20261229-0820。現在の言海は36901/39409、未語義2508。既存案2394は全て未語義IDで、別2153案は語義既登録、参照112未・269既登録。未語義2508のisolated_verified=trueは0。原則の変更なし、案を承認済みとして一括公開できない。次は古い候補の再目視を避けるため最新DBのID・座標競合を画像抽出前に照合し、辞林の未処理候補を優先。

- 08:28 JST 辞林：過去の原画取得済み560コマの低収益候補を繰り返さず、新規候補の残る209コマ（1182候補）を既知ID除外後に順位付け。上位48コマ647候補の原画を18.23秒・失敗0で取得（jirin-prefetch-20261229-0825）。一括範囲ガードで165件→38件、32件の原画像を精査し、26项の見出し・読み・本文を実登録＋匿名26/26（jirin-new-scans-20261229-0825）。公開634847。次は新規未取得161コマの上位を同じ方法で取得して続行。既取得・既登録の二重作業を避ける。

- 08:29 JST 辞林：次の48コマ291候補の原本取得17.76秒、失敗0。現行DBで66→11候補、7項の見出し・読み・語義を原画確認・実登録・独立匿名7/7、公開634854（jirin-new-scans-20261229-0830）。この2回で未取得96コマ938候補の原図を取得・33語義追加。残りの未取得113コマは候補244。次はこの残りを過去の保存画像と重複させず取得し、連続境界のほか葉段別の解釈で未登録項を抽出。ランキングスクリプト jirin-prefetch-20261229-0830/rank.py を再利用。

- 08:33 JST 辞林：残り113コマ244候補の原本を41.44秒（失敗0）で全部取得。既存候補用の原図209コマの取得を完了。葉段分離87→25候補、18精査から13項、連続境界59→1の亞聖1項（次見出し綜絲を実画像で特定）、14語義公開・匿名14/14。公開634960。資料 jirin-new-leafband-20261229-0835 と jirin-new-scans-20261229-0835。新規取得209コマ全体で47語義を追加した。残りは既存候補の別POS・複数語義・本文境界に集中、同一画像再取得禁止。

- 08:39 JST 新ボトルネック：辞林の既存見出し・読み確定で語義未設定936項（66コマ）を抽出。全件の原OCR座標から310件の連続本文候補、72件を5コマに集約0.86秒。既存ID、読み、見出し、旧出典、他行を維持した語義専用追加経路を作り、1〜36の原画像を確認、24語義を実追加・別接続匿名24/24。1件啓發は他項引用との重複で保留。新規公開項目数は不変のため語義追補数として報告。資料 jirin-missing-public-senses-20261229-0840 と 0840b。次の回は同じ manifest の sheet-6〜11（37〜72）を目視して別フォルダで decisions、publish_fields.py をコピーし、既存原画cropをコピー、preview→apply→verify。全件再読込禁止。次に残り238/310を新しいシートに抽出。

- 08:44 JST 辞林の見出し確定済み語義不足：初回72中残36から18語義追補（下男1件引用競合で保留、0840c）、続く238候補から96を11コマに集約、先頭48中42語義追補（0845a=22、0845b=20）。本回60語義、累計84、匿名60/60追加確認。公開項目数不変、未語義936の当初集合→852（他者変更を含まない差分）。次は jirin-missing-public-senses-20261229-0845/sheet-8〜15（49〜96、未確認）を同じ既存crop・ID維持方式で進める。次に未選択142候補。原画の中で隣項の断片は明示除外し、引用競合は保留。

- 08:54 JST ユーザー08:47/08:50言海の遅延に500x指示、言海に優先切替。辞林0845c22＋0845d17の39語義を実追加匿名39/39、累計123。初期936→813（他者変更除く）。未選択142連続候補は保存して中断。言海実未語義2498のうち旧照合172・全巻境界候補2152、境界不明346。既存未校訂本文専用APIは1537/2498、残961。旧資料＋全巻連結＋両側見出し＋照合済み案から試したところ9件しか新抽出できず（0.10秒）、未登録のまま。言海 dot-prior-20261229-0850: 既存校訂記録から48件の原図を0.44秒で展開、Packed-0〜2を直接確認して11候補、10項を原画像確認・本番語義登録、1項は旧引用不一致で保留。登録1.465秒、匿名HTTP10/10・旧重複履歴7/7検証、現在36921/39409、残2488。ユーザーに結果報告済み。次は同じ genkai-50page-20261228-1218/dot-prior-20261229-0850/Packed-3〜6 に続く未確認候補を別フォルダで compact.py 方式により処理。旧選択の新規 long lane dot-priority-20261229-0850 の72件も未登録。同一Codex作業 p195〜252 は除外。国語研CC BY見出し語（既存索引）があるが、全文校訂テキストは未発見。別版『大言海』を代用しない。言海最優先を継続し、一括処理を目指す。

### 2026-12-29 08:59 JST
Dot: 言海の過去照合済みのうち未登録172件を再抽出。そのうち原OCR末尾と既存の確認済み本文が一致する43件を特定（要約・見出しのみ・抜粋等は除外）。旧OCR複数語義の分割を要する利分・龍骨・蓮華3件を原画と照合し、旧引用範囲を欠落なく再編成する既存group経路で登録した。別の3件（圓頭・不仁身・めり）も登録。合計6語義付き見出し追加、旧暫定重複6件を統合、匿名検索6/6・旧IDリダイレクト6/6。言海36,932/39,409（残2,477）。本番総数635,108。DotはCodex作業範囲p195–252に入らず、引き続き言海優先。次は既存group closureから複数語義・複数見出しの閉じた群を密集選び、既存の明示的な逐字確認結果を再入力せず再利用；不足部分だけ原画比較する。作業フォルダ dot-prior-20261229-0855 および dot-receipt-groups-20261229-0858。

### 2026-12-29 09:04 JST
Dot: 同一コマの候補をページ全体のOCR結合結果と原典の座標で一括選別し、元画像を一度だけ読み込む方式を実行。559コマ22候補を0.209秒で準備・8項登録、583コマ15候補を0.198秒で準備・5項登録。旧OCR重複13件統合、匿名検索13/13・旧IDリダイレクト13/13、実登録1.410秒と1.257秒。言海36,945/39,409（残2,464）、本番635,095。準備時間だけで500倍達成とはしない。新しい選別コードは genkai-50page-20261228-1218/dot-dense-20261229-0900/select_dense.py。次は密集コマ605,596,626等、同じコードで新しい作業ディレクトリを作り、明確な原画のみ一括登録。既存の完全な構造化原画証拠ファイル全件を検索した結果、未登録は14件だけ（12件は192–204、2件は607、既知の旧OCR重複の不整合）。これらを無条件に再登録しない。Codexの195–252範囲は触らない。

### 09:09 JST
605コマ15候補の準備0.195秒、4項を原画照合して登録、旧重複4件統合、匿名4/4・転送4/4、DB登録1.295秒。言海36,951/39,409、残2,458。次の一括処理用に dot-receipt-groups-20261229-0910 に旧OCR複数項連結の既存照合済み23候補を抽出済み（select.logとpartition-sheet-*.jpg）。単独の短項目だけを繰り返さず、旧OCR全引用範囲が一意に閉じた群を一括レビュー・登録する。既存group_decisions.pyを実画像に沿って更新し、promote_group.py preview→apply→verify_partition.py。画像欠損、ルビ・隣語混入の場合は保留し勝手に承認しない。

### 09:14 JST
4+3+2+2=11項を登録、旧OCR7件統合、匿名11/11・転送7/7。言海36,962/39,409（残2,447）。本番635,220。旧OCRの傍訓が別項に誤帰属し統合を妨げるボトルネックを特定。dot-context-group-20261229-0912/prepare_group.py に原画からの読みの矩形補正、傍訓別フィールド、全元文字範囲を一度だけカバーする検査を追加（既存repoは未変更）。実例「律令格式・里程・吏道」「油斷・ゆタンポ」「禊・味噌漉」を実登録で成功。ruby-triage.py は小幅のOCR箱が右側から接する本字欄を提案（確定ではない）、6既知の原画帰属を再現、579項/847小領域を0.31秒で絞り、旧OCR範囲が閉じる306群370項を抽出。次回 dot-ruby-queue-20261229-0915 の partition-sheet-*.jpg, select.log から、実画像を照合し、明確な傍訓は c フィールドに別保存。本文・見出しにないゴミは推測登録しない。全範囲カバー必須。ユーザーの目標500倍は未達。

### 09:18 JST
Dot: 傍訓分離・隣項への正しい帰属・語義順序復元を18項で実登録成功（旧OCR16件統合、匿名18/18・転送16/16）。言海36,999/39,409（残2,410）、本番635,190（他のCodexの旧行統合でも上下する）。2バッチの実DB処理1.772/1.899秒。次の dot-ruby-queue-20261229-0919 は23項3枚、原画準備0.393秒。Packed-0〜2とselect.log。グループの全引用範囲を分割・保持して、傍訓はc、本文はs、読み/見出しh。判断困難は保留。既存のグループ選別は306群から処理・閲覧済み群を除外し、さらに一括抽出する packed_group.py を利用。次回は19xxの表示を先に校訂、その後同一の方式で新フォルダを作り、本番実登録を続ける。

### 09:24 JST
19項の実登録（18+もせに1）、旧OCR15件統合、匿名19/19・転送15/15、言海37,018/39,409（残2,391）。本番635,211。Dreamer提案の前後位置制約は583コマの「もせに」原画（OCRやせよ）で唯一の接尾語位置130を確認、実登録成功。ただし既存genkai_locations.pyの最適単調パスDPもあり、旧receiptには既に位置あり。前後制約の二重処理はしない。欠落位置の場合だけ利用。次は同じ370項の傍訓分離群の実登録を優先する。dot-ruby-queue-20261229-0919 の packed_group.py を新規フォルダへコピーして使用し、過去選択済み群を除外。

- 09:29 JST Dot：言海14項原画像校訂・本番登録、旧重複13件退避、公開検索14/14一致。37,039/39,409、残2,370。0925グループ完了、未確認グループは保留。Codex担当195–252は対象外。

- 09:34 JST Dot：原画像照合済11項を追加、旧重複10件退避、実検索11/11一致。37,056/39,409、残2,353。疑わしい隣接傍訓・難読は保留し、次バッチは隣項傍訓のある群を後回し。

- 09:38 JST Dot：14項照合・本番登録、新規接続実検索14/14、旧重複11件退避。言海37,096/39,409（残2,313）。次回候補選別を総文字数だけでなく1項あたりのOCR断片数優先に変更、実処理速度は次回測る。


### 2026-12-30 10:00 JST 7辞書の公開件数

10:00:22 JSTの公開スナップショットで、CodexとDotの登録IDを照合。大日本国語辞典は語義付き120,789／121,065、残276項。言海は39,036／39,409、残373項。育徳財団本節用集は8,348／8,498朱点判定済み、保留150、公開7,362項。下學集はこの1時間に既存37項へ語義を追補し、全3,343朱点の判定を再確認。

Codexの直近作業は、大日本国語辞典29項・34語義の追補と既存項2件の出典訂正、言海2項・3語義、下學集18項・18語義。廻筒簺博奕は原本の字形に訂正し、旧表記の検索を維持した。公開詳細51項・匿名検索155件を照合。

[7辞書の毎時報告](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261230-1000.md) [本番集計と重複検査](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-source-proof-20261230-1000.json) [公開照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-0944/progress-proof.json)


### 2026-12-30 10:26 JST 原画像の語義と傍訓を本登録

大日本国語辞典36項に46語義を追補し、出典が混じっていた既存5項は元の公開IDを維持して訂正。言海135コマの「えばる」「鱏」は別々の索引項として本登録し、旧OCRの全文と転送を保存。下學集は既存7項に小字語義を追加した。

色葉字類抄の既存17項に原画像の傍訓を追補。旧入稿に保留印がない項も、既存見出しの承認SHA-256と原画像の一致を確認して受け付ける。呵嘖の傍訓と隣の勘責の引用上端を原画像で区分。別の翻刻に同じ読みがある筑紫は同形競合として保留。四辞書の公開詳細68項、匿名検索191件を照合。ETLテスト910件は907件成功、3件スキップ。

10:26:09 JSTの残件は大日本国語辞典225項、言海371項、節用集143朱点。色葉字類抄は原画像由来3,213項のうち1,205項に傍訓欄あり。 [本番集計と検索の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-1003/progress-proof.json)


### 2026-12-30 10:56 JST 語義・用例・傍訓・注記の本登録

下學集11項に11語義、言海「牙儈」「説破」に2語義、大日本国語辞典5項に9語義を本登録。大日本の「なんにも」は用例2件を原画像から採録し、語義の冒頭「なににも」を誤って見出しにした旧IDを転送した。言海では隣接項と混じった旧2項の出典を分離し、旧項の残りの本文と公開IDを保存した。

色葉字類抄は41コマの原画像から小字候補の確認票72項を1.49秒で作成し、傍訓1件・注記10件を本登録。武德門の注記と敷政門の見出しが重なった出典範囲を原画像で分離した。4辞書の公開詳細32項と匿名検索75件が一致。大日本の出典検索は同じ結果で1.70〜1.88倍に短縮。ETLテストは912件中909件成功、3件スキップ。

10:55:45 JST時点の残件は大日本169項、言海369項、節用集139朱点。 [本番と計測の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-1030/progress-proof.json)


### 2026-12-30 11:00 JST 7辞書の公開件数

11:00:27 JSTの公開DBを取得。原OCR取得済みは7辞書・5,532コマ。

| 辞書 | 原画像で確認した範囲 | 公開登録済み／対象総数 | 保留・残件 |
|---|---|---|---|
| 大日本国語辞典 | 五巻の旧未登録OCR候補751／751件を判定済み | 語義付き120,915／既登録見出し121,064 | 公開語義空欄149項、うち旧保留フラグなし50項 |
| 言海 | 一次校訂9,012／9,012候補 | 語義付き39,040／39,409 | 語義残369項 |
| 辞林 | 全巻の確定集計8,080〜8,209／31,934候補 | 38,456／全巻の目標総数は未集計 | 公開語義空欄0項 |
| 色葉字類抄 | 全巻の確定数は未集計 | 4,473項（原画像由来3,213、公開翻刻1,260）／全巻の目標総数は未集計 | 原画像由来の項の傍訓欄あり1,206／3,213 |
| 育徳財団本節用集 | 8,360／8,498朱点 | 7,374見出し | 朱点保留138箇所 |
| 下學集 | 3,343／3,343朱点を判定 | 3,015／全巻の目標総数は未集計 | 全巻調査で原画像優先0箇所、帰属未確定0箇所。公開欄の傍訓空欄1,332項、語義空欄2,800項 |
| 類聚名義抄 | 固定版10／10巻 | 32,607／32,607 | 0項 |

辞林の親候補は公開IDへの対応が3,213／26,478件、未対応23,265件。

10時台のCodexは、大日本国語辞典の既存46項を追補・訂正し、新規0項を登録。言海は索引4項の語義を登録。辞林0項、色葉字類抄0項、節用集0項、下學集0項を本登録した。全辞書の既存項の追補・訂正は95項。

Dotは大日本国語辞典の既存86項に語義を追補し、別の7項の出典境界を訂正。本登録した新規項目は大日本国語辞典0項、言海の語義0項、辞林0項、色葉字類抄0項、節用集12項、下學集0項。既存項の追補・訂正は101項。
 [7辞書の公開集計](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261230-1100.md) [件数と出典の証跡](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-source-proof-20261230-1100.json)


### 2026-12-30 11:01 JST 辞林の担当範囲

Codexは辞林の0633-lexical確認票25〜48（24候補）の原画像照合と登録を担当。Dotの大日本国語辞典・節用集の作業と並行する。候補IDは[分担記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-editorial-1101/jirin/active-review.json)に固定。
