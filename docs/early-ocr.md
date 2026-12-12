# 色葉字類抄・節用集の未翻刻部分

2026-12-12 時点。原典と利用条件は[資料一覧](ocr-collection.md)と[公開翻刻の記録](jisho-goi-import.md)を参照。[節用集101コマ](setsuyo-101.md)と[中巻3コマの実推論と画像照合](iroha-middle-3.md)では、取得した原画像とOCR座標から読み順を復元した。ほかのコマの比較用処理には既存のNDL OCRとIIIF座標を使う。KRM v1.2.7 は専用のTSV取込を使う。

| NDL原典 | CLIの辞書名と巻 | 翻刻のあるコマを除外 | 処理対象 | 抽出例のコマ | 独立評価用のコマ |
| --- | --- | ---: | ---: | --- | --- |
| [色葉字類抄・上](https://dl.ndl.go.jp/pid/3438233) | `iroha --volume 上` | 21 | 85 | 15、51 | 52、53 |
| [色葉字類抄・中](https://dl.ndl.go.jp/pid/3438234) | `iroha --volume 中` | 16 | 97 | 31、87 | 35、36 |
| [色葉字類抄・下](https://dl.ndl.go.jp/pid/3438235) | `iroha --volume 下` | 21 | 108 | 68、75 | 76、77 |
| [節用集・育徳財団版](https://dl.ndl.go.jp/pid/3439535) | `setsuyo --volume 本文` | 0 | 115 | 27、103 | 101、102 |

既存の[辞書語彙データベース](https://jisho-goi.kojisho.com/)から巻ごとに原典PIDとコマを照合する。公開翻刻のあるコマは、原文の範囲が確定できないのでコマごと除外する。同じコマに含まれる未翻刻箇所も残る。コマ指定のないときは該当コマを飛ばし、離れたコマを接続しない。除外コマを明示したときはモデルへ送る前に停止する。文明本節用集の翻刻の位置は別の原典（PID 1286982）に属する。

## 実行と照合

```sh
uv run kokusho-dictionary lx extract --dictionary iroha --volume 上 --page 52-53 --model dry-plan --dry-run
uv run kokusho-dictionary lx extract --dictionary setsuyo --volume 本文 --page 101-102 --model dry-plan --dry-run
uv run python scripts/inspect_early.py
```

上の2件は計画のみ。実モデルを指定して行う場合は[取込手順](langextract-implementation.md)に従う。各コマの原文、ハッシュと引用、原画像上の位置を検査する。候補は原文に含まれ、見出しが最初の行の冒頭にあり、引用がOCR行の境界に収まることを条件とする。続く行の中心が先頭行の横幅を外れる、上下の間隔がその幅の半分を超える、段をさかのぼる、コマをまたぐ場合は確認用に保留する。原本では正しい項目でもOCRの行分割によって保留されることがある。

3件目は、規則だけで拾った候補の[集計](evidence/early-ocr-inspection.json)と `data/processed/early-inspection/index.html` を作成する。LangExtractを使わず、各コマで原文、候補位置、保留箇所とNDLへのリンクを確認できる。生成した辞書候補は未校正で、公開DBには書き込まない。

- 色葉字類抄は漢字列と片仮名列が同一行か同じ列に続く場合を対象とした。上300件、中372件、下302件の候補と、列や段が離れた894件の保留を記録した。
- 節用集は独立した漢字列の形と縦横の比率を使った。見出し候補3,247件。読みや語義は加えていない。本文や分類名を含み得る。
- 本文が空の6コマも対象コマ数に含む。候補数や照合成功数から見出し総数や精度は推定できない。

## 独立評価

`data/reviews/` に次のファイル名の末尾へ `-gold-draft.json` を付けた未記入の注釈用ファイル、`-gold-draft.json.sources.json` を付けた原文、`-baseline.json` を付けた比較用の規則抽出結果を保存した。

| ファイル名の先頭 | 規則による予測 | 位置を保留 |
| --- | ---: | ---: |
| `iroha-upper-52-53` | 8 | 3 |
| `iroha-middle-35-36` | 11 | 6 |
| `iroha-lower-76-77` | 5 | 1 |
| `setsuyo-101-102` | 61 | 0 |

注釈担当者は原文と原典から独立に作成し、[評価手順](langextract-evaluation.md)に従って確認する。予測と評価対象の照合は人手確認後に行う。検証用DBで用いた固定応答9件は取込と検索の接続を試すためのもので、実モデルの評価対象には含めない。
