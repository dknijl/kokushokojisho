# LangExtractの独立評価

`lx evaluate` は保存済みの抽出結果を独立した人手確認データと比較する。モデルを呼ばず、DB・公開内容を変更しない。[色葉字類抄](iroha-middle-3.md)と[節用集](setsuyo-101.md)で実推論の使用量と画像に基づく暫定照合結果を記録した。人手確認済みの正解データによる独立評価は未実施。単体試験の数値は合成データの計算結果であり、辞書の精度ではない。

## 画像補正した翻刻の確認

`uv run python scripts/annotation_review.py --run "$RUN"` で当該実行の入力だけを使った画面を作る。判読時の属性や保留理由は含めない。原画像との照合後は同じ実行IDと `--check 保存したJSONのパス` で検査する。補正翻刻に誤りがあれば確認済みとせず、入力を直して再推論する。

## 原文を選択して記録する

手元で `data/reviews/independent/index.html` を開く。生成する場合はプロジェクトのルートで `uv run python scripts/annotation_review.py` を実行する。各資料の画面は、固定した原文とNDLのリンクを含む。モデルや比較用パーサーの予測、抽出例、過去の注釈は含めない。選択内容は外部に送信されない。

1. 項目全体を選択して「項目を追加」を押す。直後のコマの冒頭まで続く場合は、両方のコマにまたがって選択できる。
2. その範囲の中で見出し・読み・語義などを選び、それぞれ記録する。複数の読みや語義は個別に登録する。文字位置はUnicodeコードポイントで自動記録する。
3. 中断前に「下書きを保存」でJSONをダウンロードする。同じ資料の「下書きを開く」から再開できる。原文のハッシュ、範囲、文字列の一致を確認し、異なる資料や範囲の重複を拒否する。編集・再読込後は確認欄が未選択に戻る。
4. 担当者が原典に照らして対象の全コマを漏れなく確認した場合のみ、「全項目の確認と書き出し」で担当者名、確認方法、判断が難しかった箇所を記入し、確認済みJSONを保存する。作業を依頼された人が原典を確認できない場合は下書きのまま残す。
5. 保存したJSONを `uv run python scripts/annotation_review.py --check 保存したファイルのパス` で点検する。確認済みの申告と原文位置を検査するもので、担当者や判断の正しさの認証は行わない。このファイルを `lx evaluate` の `--gold` に指定する。

| 資料 | コマ | 確認済みファイルの標準名 | 比較用の規則抽出（評価時のみ使用） |
| --- | --- | --- | --- |
| 言海 | 98–99 | `genkai-992954-gold.json` | `genkai-parser-baseline-20261212.json` |
| 辞林 | 51–52 | `jirin-863016-gold.json` | `jirin-parser-baseline-20261212.json` |
| 色葉字類抄・上 | 52–53 | `iroha-3438233-gold.json` | `iroha-upper-52-53-baseline.json` |
| 色葉字類抄・中 | 35–36 | `iroha-3438234-gold.json` | `iroha-middle-35-36-baseline.json` |
| 色葉字類抄・下 | 76–77 | `iroha-3438235-gold.json` | `iroha-lower-76-77-baseline.json` |
| 節用集・本文 | 101–102 | `setsuyo-3439535-gold.json` | `setsuyo-101-102-baseline.json` |

## 任意のコマの正解データを準備する

```sh
uv run kokusho-dictionary lx gold-template --dictionary genkai --volume 1-4 --page 98-99 --output data/reviews/genkai-gold.json
uv run kokusho-dictionary lx gold-template --dictionary jirin --volume 1907 --page 51-52 --output data/reviews/jirin-gold.json
uv run kokusho-dictionary lx gold-template --run RUN_ID --output data/reviews/run-gold.json
```

テンプレートは `entries: []`、`review.status: draft` で作る。モデルや既存パーサーの出力を正解欄へコピーしない。原文・出典・Canvasは隣接する `.sources.json` に保存する。既存の注釈ファイルを上書きしない。

[色葉字類抄と節用集の8コマ](early-ocr.md)にも独立した注釈用ファイルを用意した。この4冊の比較では、指定したコマのみを縦書きの座標と表記に基づく規則で処理する。語義の推定は行わない。

言海・辞林で準備済みの資料は `data/reviews/genkai-lx-gold-draft.json`（98–99コマ）、`data/reviews/jirin-lx-gold-draft.json`（51–52コマ）。どちらも未注釈・未審査。対象の**全コマを漏れなく注釈**する。手本のあるコマは、別の範囲でも評価から除外する。辞林は50コマ、言海は97コマを手本として使用する。

各項目は次の形式で記入する。以下は形式説明用で、実資料の正解ではない。位置は0始まり・終端を含まないUnicodeコードポイント。

```json
{
  "id": "curator-stable-entry-id",
  "source_segments": [{"page_id": "PID_PAGE", "char_start": 10, "char_end": 19}],
  "fields": {
    "headword": [{"text": "見出し", "source_segments": [{"page_id": "PID_PAGE", "char_start": 10, "char_end": 13}]}],
    "reading": [],
    "definition": []
  }
}
```

属性名は `headword, reading, historical_reading, definition, part_of_speech, variants, onyomi, kunyomi, examples, citations, category, annotations`。各属性は個別の配列と原文範囲を持ち、見出しは1個必須。存在しない読み・語義を補わず、複数語義・用例を結合しない。校訂した文字列を原文位置へ直接置かない。

改ページをまたぐ項目は `source_segments` を順序通り並べる。前コマ末尾と直後のコマ冒頭が連続する必要がある。属性も改ページをまたぐ場合、その `text` は元コマの文字列を改行1文字で連結した値とする。離れた範囲を勝手につなぐことはできない。

担当者が原典・境界・全項目を確認した後に限り、`review` へ `status: human_confirmed`、`reviewer`、ISO日時の `reviewed_at`、確認方法 `method`、`all_pages_exhaustively_annotated: true` を記録する。これは担当者の申告であり、ソフトウェアが人による作業の実在を認証するものではない。AI説明案の暫定公開許可は、学術的正解データの確認を代替しない。

## 評価と比較

```sh
uv run --env-file .env kokusho-dictionary lx extract --dictionary genkai --volume 1-4 --page 98-99
uv run kokusho-dictionary lx evaluate --run RUN_ID --gold data/reviews/genkai-gold.json
uv run kokusho-dictionary lx evaluate --run RUN_ID --gold data/reviews/genkai-gold.json --baseline data/reviews/parser-predictions.json
```

抽出側も同じコマを指定する。停止中の実行、欠けたコマ、原文ハッシュの違い、未審査の正解、原文外の位置、項目を越える属性、重なる項目、重複注釈を拒否する。検証で除外されたモデル候補も、生応答の監査対象に残る。

既存の座標パーサーによる比較用ファイルを、モデル設定なしで作成できる。

```sh
uv run kokusho-dictionary lx baseline --dictionary genkai --volume 1-4 --page 98-99 --output data/reviews/genkai-parser.json
uv run kokusho-dictionary lx baseline --dictionary jirin --volume 1907 --page 51-52 --output data/reviews/jirin-parser.json
uv run kokusho-dictionary lx baseline --run RUN_ID --output data/reviews/parser-predictions.json
```

`lx baseline` は公開に使っている `structured.extract_dictionary` を変更せず実行する。編集済みの説明や読解用の種データは加えない。パーサーは全巻を読み、比較対象コマで始まる項目をすべて `raw_predictions` に保存する。末尾が対象コマ外へ続く場合も保持する。未解決箇所は `unresolved` に残す。出力は正解データではなく、既存ファイルを上書きしない。DB・公開データを変更しない。

自動出力は `schema_version: 2, prediction_format: ndl-coordinate-parser-v1`。原文・引用範囲、全OCRとコードのハッシュ、パーサー名・版、処理範囲・時間を保存する。評価時には対象コマと原文ハッシュを照合し、引用から各属性の位置を再計算する。保存された監査結果を鵜呑みにしない。正規化済みの読みや、再構成した語義を原文どおりに修復してから採点することはない。

値が原文引用内にない場合、または複数箇所に出現して位置が決まらない場合も、予測を削除しない。位置は空配列とし、見出し・属性位置の不一致として数える。読み・語義の完全一致はパーサーが返した配列をそのまま比較する。重複見出しもPrecisionの分母に含め、複数候補から都合のよい語義を選ばない。これは**厳密な原表記・位置の比較**であり、正規化した読みの検索性能や語義の意味的な正しさの評価ではない。

境界は引用した原文範囲の集合をコマ・位置順に比較する。触れ合う範囲だけを結合し、途中に欠けた原文は埋めない。座標から再構成した読み順自体は境界指標で評価できない。時間は全巻を処理した時間であり、少数コマだけを処理したLangExtractの時間と直接比較しない。全巻を読むパーサーと、指定コマのLangExtractでは入力文脈も異なる。

手作業で用意した従来形式（`schema_version: 1`、`dictionary, source_id, pages, entries, method`）も受け付ける。この形式の予測は、従来どおりすべての属性に有効な原文位置が必要。**実モデルと人手確認済み正解による精度比較は未実施**。比較ファイルの出力成功だけで精度検証完了とはしない。

| 指標 | 数え方 |
| --- | --- |
| 見出しPrecision・Recall・F1 | 表記と原文位置が一致する出現のTP・FP・FN。同じ字の別出現は別件。未抽出もFNに含む。 |
| 読み・語義の完全一致 | 配列全体が原表記・順序とも一致する割合。対応見出し内の率と、未抽出を失敗として含む全正解項目での率を併記。空配列同士は「記載なし」の一致。 |
| 項目境界 | コマ・開始・終了位置が一致する範囲のPrecision・Recall・F1。見出しとは別に計測。 |
| 属性の原文位置 | 対応見出し・属性名・文字列・全原文位置の組のPrecision・Recall・F1。欠落属性もFN。 |
| 未抽出 | 見出しの表記・位置で対応しなかった正解IDの一覧。 |
| 原文にない情報 | フィルター前の全チャンク・全試行の属性値のうち、項目原文にない値の割合。項目本文自体が入力にない割合も別途記録。重なった窓の重複応答も含む。 |
| 速度・使用量・費用 | 実行記録の時間、文字数、報告トークン数、利用者指定単価による推計。欠けた記録は不明。 |

分母0は `null`。原文にある文字列を別項目へ誤って割り当てた場合は、存在確認だけでは判定できず、独立した正解との対応・位置・語義比較が必要。OCR自体の誤読も完全一致率だけでは解決しない。

`data/processed/langextract/RUN_ID/evaluation/REPORT_ID/` にJSON・HTML・使用した正解ファイル・任意のbaselineをハッシュ付きで保存する。HTMLからLangExtract自身の可視化へ進める。同一入力の再評価は同じレポートを再利用し、別の正解による評価を上書きしない。評価処理は公開を自動承認しない。

境界検証は `code.boundary.v1`、指標の独立した計算確認は `code.verification.v1` に従う。`test_langextract_evaluation.py` は手計算のTP/FP/FN、同字の別出現、欠落語義、改ページ、手本の混入、原文ハッシュ違い、未審査拒否、生応答監査、再実行、インストール済みCLIからHTMLまでを検証する。
