# 下學集の全コマ処理と5辞書の隔離検索試験

2026-12-12 UTC、Mac `dkcmini2k26` の既存作業場所 `/Users/dkc/Sites/Src/kojimaru` で実行。基点は `bb0b0ad27304d58ab503b5401de5602554956675` で、言海ほかの未コミット変更がある。別チェックアウトの作成、言海の生成、共有DBの辞書更新、コミット、配備は行っていない。

**下學集は2巻87コマすべてのOCRを処理し、暫定見出し661件を得た。5辞書合計2,200件を一時DBに登録し、すべてのIDを実際の検索・照合・詳細取得で確認した。** 稼働中の辞書への今回の登録増分は0件。コマの処理完了から全語収録率や人手校訂率は算出できない。

## 下學集の原本と対象

[NDL PID 2538644](https://dl.ndl.go.jp/pid/2538644) の [IIIF manifest](https://dl.ndl.go.jp/api/iiif/2538644/manifest.json) と保存済みOCRを照合した。『下學集 2巻』、東麓破衲 [著]、元和3 [1617]、PDM。全87コマのcanvas・原寸7113×5933・入力ハッシュを検査する。2026年12月12日に照合した8画像のハッシュとコマ別件数は[処理記録](kagakushu-coverage.json)を参照。

| 範囲 | 本文コマ | 暫定項目 | 読み | 語釈 | 採用した引用 | 判定保留枠 |
|---|---:|---:|---:|---:|---:|---:|
| 上巻 8〜35 | 28 | 253 | 11 | 11 | 289 | 493 |
| 下巻 36〜80 | 45 | 408 | 20 | 13 | 454 | 855 |
| 字形比較 80〜84 | 本文と80を共有 | 0 | 0 | 0 | 0 | 83 |
| 計 | 73 | 661 | 31 | 24 | 743 | 1,431 |

1〜7は前付等、8右と35左は目録側、36右は余白側、80右は下巻末、80左から「點畫少異字」、84に刊記、85〜87は後付等。80を全体コマ数に二度足さない。全6,431枠を引用に使用した743枠、理由付き保留1,431枠、帰属未確定の小字・その他4,130枠、対象外127枠に分けた。上・下の説明候補を両方とも保持した字形比較は79組。比較字を二字熟語として数えない。

### 画像照合と読み順

画像照合はAIによる。朱点候補と縦書きの文字高・幅、次の朱点との関係を確認し、画像上の候補114枠を採用59件と保留55件に分けた。残りの本文66コマではOCRの枠と文字列から602件を暫定選択し、画像照合済みと区別した。見出しの異なりは660表記。同じ「師匠」が20・44の異なる原文位置にあり、各出現を保持した。語釈を結び付けられなかった637件には空の語義配列と明示した未抽出状態を使った。用例1件・独立した注記1件・フィールド保留14件は見出しに従属する。

| 原画像 | 観察と採否 |
|---|---|
| [8](https://dl.ndl.go.jp/pid/2538644/1/8) | 左の「彼蒼」は枠23、矩形 [2527,2242,207,460]、OCR位置 [85,87)。次の小字は右枠25「天」、左枠24「也」。元の並びをそのまま連結すると逆転する。「玉虎」は画像の玉兎と一致せず保留。 |
| [14](https://dl.ndl.go.jp/pid/2538644/1/14) | 「端午」は枠70に続いて74・75を右から左へ読み、隣列上端の71・72へ続く。4引用を保持した。「支ト那ニス」などOCRの字面には再読が必要。 |
| [35](https://dl.ndl.go.jp/pid/2538644/1/35)・[36](https://dl.ndl.go.jp/pid/2538644/1/36) | 巻境界で目録側を除外。下巻「寶祚」の小字は「天子ノ之」「位也」。「重椎」は画像の祚とOCRが異なり保留。「除目」の返り点を推測で補わなかった。 |
| [50](https://dl.ndl.go.jp/pid/2538644/1/50) | 「羊羹」を採用。「素麺」は画像の「索麵」と一致せず保留。同じコマの「酒異千石」も説明に使わない。 |
| [75](https://dl.ndl.go.jp/pid/2538644/1/75) | 「仰而唾」の引用は次コマへ続くため、見出しだけを採用し、末尾の不確かな引用を保留。 |
| [80](https://dl.ndl.go.jp/pid/2538644/1/80)・[84](https://dl.ndl.go.jp/pid/2538644/1/84) | 「奔走」等と終題、字形比較の上下の注、元和三年の刊記を分離。 |

画像未照合の例も位置とともに残した。31の「麝香」についてOCR枠41の [281,289)「麝香眠二石竹一ヲ」だけを用例とし、語釈と著者が混在する隣枠は保留。59の「後素」は「絵異名也」と注記「見ス二論語一也」を分けた。62の「牽牛花」は枠39と右の「アサガヲ」枠38を結合した。すべて未校正で、OCRの誤りを含み得る。下學集9コマでNDLからHTTP 403が返り、追加画像取得を停止した。8〜84の77コマ中、残る69コマの画像照合は未実施。

### 実装と保存先

- [抽出処理](../../etl/kokusho_etl/kagakushu.py)、[画像取得と検査](../../scripts/kagakushu_scans.py)、[回帰試験](../../etl/tests/test_kagakushu.py)。抽出処理は保存済みの原画像・OCRだけを読み、異版、画像や引用の変更、決定の欠落、同じ行の二重利用、左右逆転を検出する。
- 画像の決定は[上巻](../../config/extraction/kagakushu-upper.json)・[下巻](../../config/extraction/kagakushu-lower.json)・[末尾](../../config/extraction/kagakushu-end.json)。ほかの本文は[OCRによる暫定選択](../../config/extraction/kagakushu-ocr.json)。[読み・語釈・例注・保留](../../config/extraction/kagakushu-fields.json)のキーは「コマ番号:0起点のOCR枠番号」。
- 生成物は `data/processed/kagakushu-2538644/fe5edadb6de007f1f6660d846c7805bec93218054de08aae3b7b01dfea10232e.json`。同じ場所に8枚のJPEG・取得記録・API応答を保存した。`pages[].ledger` は全OCR枠、`entries` は候補、`unresolved` は根拠付き保留。引用はPID、コマ、canvas、原文のUnicode文字範囲 [開始,終了)、逐字引用、原画像左上起点の [x,y,幅,高さ] を保持する。部分引用でも元の枠を保存し、一文字ごとの座標は推計しない。

## ほかの辞書と重複の扱い

| 資料 | 判定した範囲 | 隔離登録 | 保留と残件 |
|---|---|---:|---|
| [色葉字類抄](iroha_original.md) 古典保存会 1926〜28年、3438233・3438234・3438235 | 上85/106・中96/113・下108/129。公開翻刻58コマと中3の既存20件を含む1コマを除外 | 53・72・46、計171件。読み65・語釈3 | 6,742候補枠保留。本文260コマのうち7コマで一部採用、253コマは全候補保留。重複除外したコマ内の未翻刻箇所も要特定 |
| [節用集](setsuyo_original.md) 育徳財団 1937年、3439535 | 115コマを分類。本文3〜106のうち既存101の15件を除く103コマで抽出 | 746件。読み7・語釈6 | 朱点候補8,498点のうち7,752点保留。107〜110の付録候補を保留。108取得時のHTTP 403で108〜110の画像未照合 |
| [辞林](printed_hold_recovery.md) 三省堂 1907年、863016 | 877/877コマ、旧保留35,156件 | 274件 | 34,882件再保留。既存の画像抽出がある51〜53は除外 |
| [大日本国語辞典](printed_hold_recovery.md) 修訂全5巻、1870620・1870644・1870670・1870700・1870727 | 538・525・586・556・544、計2,749/2,749コマ、旧保留15,513件 | 32・83・44・126・63、計348件 | 15,165件再保留。段境界、本文内の用例・語義分け、読み誤認が残る |

色葉の判定対象289コマ、節用集の対象本文103コマ、近代2辞書の旧保留50,669件の各処理漏れは0。保留の単位は辞書ごとに異なる。誤検出・同一座標・部門名を含むため未収録語数には換算しない。節用集の独立経路では759値に逐字の位置がある。既存のOCR行単位検査に通るのは247項目。行内の切出し488件、離れた引用11件は追加審査が必要。辞林の基準はv5の32,833件で、画像から追加された1件を含む現行32,834件と区別した。

保存先は `data/processed/iroha_original/<PID>.json`、`data/processed/setsuyo_original/{entries,held,pages}.jsonl` と `report.json`、`data/processed/printed_hold_recovery/<PID>/<artifact_id>.json`。それぞれ[色葉の巻別集計](iroha_original.json)、[節用集の照合結果](setsuyo_original.json)、[旧保留の巻別集計](printed_hold_recovery.json)のハッシュを使用する。生成物の保管場所はGit管理外で試行版を含む。ディレクトリを一括合算しない。

## 検索と再実行

[隔離実行スクリプト](../../scripts/kagakushu_integration.py)は既存のPostgreSQLクラスタ内に一時DBを作成する。稼働DBから読むのはスキーマと正規化用2表だけ。専用PostgRESTを起動し、2種類のSQL接続とAPIの版識別子を検査した。既存のOCR取込・検索文書作成処理を呼び出す[検査コード](../../db/tests/kagakushu_api.py)と[候補の変換](../../etl/kokusho_etl/kagakushu_preview.py)を分離した。全巻置換の `publish-provisional` は既存データと今回の部分抽出を共存させる操作には使えない。現行の公開方針からこの増分の安全な投入先・反映手順は確定できず、実サービスに投入していない。

- [API検証結果](kagakushu-api.json)は11資料、OCR 4,176コマ、2,200件・655語釈・用例1件。元の引用5,548件を原文・OCR矩形と照合した。各成果物を同じ一時DBに再投入し、全詳細と見出しIDの件数が変わらないことを検査した。
- 全2,200件を直列で `search_entries`（資料指定）、`lookup_word`、`get_entry` に通した。各回で対象の同形語を固有IDで特定し、詳細全文が一致した。26件は追加で強調表示、出典canvas、`get_ocr_page` の原文と引用範囲を照合した。保留5語は出ず、別資料指定で「端午」は出なかった。`lookup_at` で「今日は端午」から「端午」、仮名照合で「あさがを」から「牽牛花」、`search_examples` で「麝香」の用例が見つかった。
- [画面側の型](../../frontend/src/lib/api.ts)に抽出元 `NDL-coordinate` を追加した。初回検査で近代2辞書の引用の権利情報が文字列になっていることを検出し、既存の公開形式に合わせて権利名とURLの組に直した。[画面の検索関数と公開SDKの試験](../../frontend/tests/kagakushu.test.ts)では同じ26件を専用PostgRESTで確認。ブラウザの相対パスを専用APIに解決し、ネットワーク応答を使用した。Vitest 28件成功、Svelteの型検査はエラー・警告とも0件。ブラウザ描画、稼働中のフロント、公開サービスでの検証は含まない。
- 最終の検証DB `kokusho_test_kagakushu_a7a83d3e82b9376f3c848d47` と専用コンテナは削除済み。保持した応答は `data/processed/kagakushu-2538644/rpc-f9240c4daf77c8bf1d844176b73dc582cd94e5e2be5670f4155f23fb75cb3425.json`。API検証記録の `responses_sha256` と一致する。

下學集の固有7テストはすべて成功。初回のETL全体試験では、ローカルHTTP待ち受け不可の2件と、並行生成中の言海143コマ設定未作成の1件で停止した。ループバックを利用できる環境で前者を再検査し、他担当が設定を作成した後に後者も再検査した。最終のETL全体試験は326件すべて成功した。

実行場所はリポジトリ直下。保存済みのNDLデータ、8画像と取得記録、既存のPython環境、NumPyと `djpeg`、統合試験には既存のCompose環境とNode依存物を使った。画像取得コマンドは初回だけ指定8枚を取得し、今回は既存8枚の照合でも再実行した。

```sh
.venv/bin/python scripts/kagakushu_scans.py 8 14 35 36 50 75 80 84
.venv/bin/python -m kokusho_etl.kagakushu > /tmp/kojikagaku-run.json
cmp /tmp/kojikagaku-run.json docs/evidence/kagakushu-coverage.json
.venv/bin/python -m kokusho_etl.iroha_original --check
PYTHONPATH=etl:. .venv/bin/python -m scripts.setsuyo_original
.venv/bin/python -m kokusho_etl.printed_hold_recovery > /tmp/printed_hold_recovery_replay.json
cmp docs/evidence/printed_hold_recovery.json /tmp/printed_hold_recovery_replay.json
.venv/bin/python scripts/check_printed_hold_recovery.py
.venv/bin/python -m unittest discover -s etl/tests -p 'test_kagakushu.py' -v
PYTHONPATH=etl:. .venv/bin/python -m unittest discover -s etl/tests
python3 scripts/kagakushu_integration.py --iroha --setsuyo --printed --client
./scripts/compose run --rm --no-deps node run check
```

抽出器、設定、OCR、manifestのハッシュは[処理記録](kagakushu-coverage.json)、DB検査と変換処理のハッシュは[API検証結果](kagakushu-api.json)に記録。追加の実行時SHA-256は以下の通り。

| ファイル | SHA-256 |
|---|---|
| `scripts/kagakushu_integration.py` | `6516f48e9193d788430e9b79889c4fa58198d24cdcbb7a0113dddeea326f06e3` |
| `etl/tests/test_kagakushu.py` | `d96d523bf03add19e11138f657810d2dc935e345b64365a6c688cd1ee507bdd2` |
| `frontend/src/lib/api.ts` | `4c7da3d4cd76dd3f236b8d2d7afb2a48ee9e950511637e04d87ea0a5d89d3530` |
| `frontend/tests/kagakushu.test.ts` | `e7950084a1be6fe8cd5dab9cbd75b12991b4bfa6827ab0358b4257e74851435a` |

## 並行作業の確認

- [辞書状況表](../dictionary-status.md)の2026年12月12日23時57分の集計では、[言海142コマ](genkai-142-section.json)までの登録後に39,409索引項目中4,834件が語義に対応し、34,575件は語義未照合。旧OCR由来の16,769件は重複を含む。141の保留17件と142の「弟切草」の判読、後続コマ、旧OCRとの照合、参照先の校訂が残る。進行中の143の設定生成と公開は担当側に委ねた。
- [公開翻刻の固定表](jisho-goi-acceptance.json)を `prepare_public_tables` で再検査した。色葉字類抄は1,261行中1,260件、注文0件。行ID397は中62オ・PID 3438234の64コマに「（ノフ）」とあるが見出し欄が空。文明本節用集は6,245行中6,244件、注文2,060件。「夫／ヲツト」はリンクが `#N/A` で原典位置の訂正が必要。文明本のPID 1286982と育徳財団のPID 3439535は別資料で、欠落を互いに補っていない。KRMは既存32,607件を維持した。
