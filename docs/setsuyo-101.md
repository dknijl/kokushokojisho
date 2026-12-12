# 節用集　育徳財団版 101コマ

[国立国会図書館の原典](https://dl.ndl.go.jp/pid/3439535/1/101)は PDM。文明本の公開翻刻とは異なる資料。既存のOCRと画像を照らすと、大字と右脇の片仮名、小字の注文の順が崩れていた。例えば「伯勞」「百舌鳥」「鵙」が一つのOCR領域に入り、「物相」の近くでは「盛飯器」が「盛飯起」となっていた。

見開きの右から左へ13列を確認し、朱点を目安に大字の始まりを判読した。冒頭の「知客以下」付近は前頁からの続きか未確定のため除外し、各分類の見出しも項目に数えなかった。OCRの109領域は分類・除外箇所を含めて対応付けた。複数の項目にかかる座標は共有する。各属性の位置は補正翻刻の文字範囲を指す。画像上の矩形は項目単位。

[103コマ](https://dl.ndl.go.jp/pid/3439535/1/103)の画像で確認した「拙者」「小師」「錢」「青銅」「青蚨」を例示し、[補正翻刻と抽出設定](../config/extraction/setsuyo-101.json)で実推論した。モデルには[判読記録](../config/extraction/setsuyo-101.audit.json)の正解属性・保留情報を渡さず、照合に使った。判読はAIによるもので、独立した人手評価は未実施。

## 実測と公開

初回の構文エラーは停止し、失敗時の生応答を保持した。汎用の出力項目では語義を異表記へ誤分類したため、Ollamaで使うJSONの構造を見出し・読み・語義・注記に絞った。[最終推論と公開結果](evidence/setsuyo-101.json)は dk9b:latest で13リクエスト、入力8,626トークン、出力2,084トークン、約111秒。ローカル実行の電力費は未計測。

| 測定対象 | 一致数 |
| --- | ---: |
| 補正翻刻で復元した枠と引用範囲 | 61 / 61 |
| 全属性（判読保留含む） | 48 / 61 |
| 判読保留のない枠の見出し | 17 / 17 |
| 明記された読みと見出しの組 | 14 / 14 |
| 明記された語義 | 5 / 5 |

文字列の混入は0件。読みのない「萌黃」に「同」を読みとして付与した1件、「物怪」の異表記注を語義とした1件、画像判読保留44件の合計46件を公開対象から除いた。重複登録を防ぐため、同じ実行の再投入で公開IDが変わらないことを確認した。公開15件のうち原語義のある5件は「物相」「文書」「持籠」「海雲」「蒙昧」。この結果は改段を与えた開発時の比較で、自動組版解析の精度や全巻の精度は示さない。

## 再現

保存済みのNDL OCRとIIIFマニフェストに加え、次の画像が必要。既存の画像は再取得不要。ハッシュは抽出前と取り込み時に照合する。

```sh
dir=data/processed/setsuyo-3439535
mkdir -p "$dir"
for n in 101 103; do
  curl --proto '=https' --proto-redir '=https' -fsSL "https://dl.ndl.go.jp/api/iiif/3439535/R0000$n/full/full/0/default.jpg" -o "$dir/$n.jpg"
done
uv run kokusho-dictionary lx extract --dictionary setsuyo --volume 本文 --page 101 \
  --provider ollama --model dk9b:latest --base-url http://127.0.0.1:11434 --workers 1 --timeout 180 --retries 1
```

返された実行IDを RUN に設定する。今回の実測は `aad6426685d7dcf04aaf2e3090b1ea122bff5db18590292619e5da3c870e988e`。

```sh
uv run kokusho-dictionary lx visualize --run "$RUN"
uv run kokusho-dictionary lx import --run "$RUN" --dry-run
./scripts/compose run --rm --no-deps -e PYTHONPATH=/workspace/etl etl lx import --run "$RUN" --publish
uv run python scripts/annotation_review.py --run "$RUN"
```

`visualize` は画像との比較と、LangExtractの原文照合HTMLを出力する。人手評価用には最後のコマンドで生成した独立の画面を使う。補正翻刻を評価の出発点とするため、未校正OCRによる101〜102コマの従来の評価シートとは位置を共有しない。
