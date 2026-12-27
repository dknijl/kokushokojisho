# 隔離登録の再実行

## 登録後の確認をまとめて実行する

このMacでは、判定表・プレビュー・適用記録が揃ったら、リポジトリのルートで次を実行する。例はv100の検索に成功し、v101の登録が完了した時点のもの。

```sh
scripts/verify-editorial 101 --since 100
```

隔離DBを読み取り専用で再照合しながら、追加・変更分を匿名HTTPで検索する。全詳細を匿名権限で取得し、登録記録のハッシュ、分割元、旧IDの参照先も確認する。初回や検索仕様の変更後は `--since` を省いて全件検索する。公開DBや隔離DBへの登録・更新は行わない。

結果は `.runtime/dictionary-editorial-20261220/verification-*` に保存する。成功時に再照合記録・匿名検索結果・圧縮した詳細の3ファイルを従来の保存場所にもリンクする。既存の結果があれば比較し、相違があるときは上書きせず停止する。

続いて各版固有の語義・参照先の確認と画面テストを実施する。全件検索を実施した版から最新の版まで、保存済みの記録を一括で照合できる。

```sh
.venv/bin/python -m scripts.check_editorial_chain 99 101
```

各版のプレビュー・適用・再照合の一致、前版との接続、検索対象数、匿名詳細の全件、参照先と画面の検証記録を確認する。実行中に内容が完全に同じ詳細が再出現した場合だけ、その照合に使ったハッシュを再利用する。保存済みの記録の照合では現在のDB・APIや原画像は確認しない。

隔離DBを作り直した場合は次のコマンドで照合用の索引を追加できる。現在の隔離DBには適用済み。

```sh
docker --context colima exec -i kojimaru-editorial-qa psql -X -U postgres \
  -d kojimaru_editorial_qa < scripts/index_editorial_qa.sql
```

## 判定表の作成と登録

Pillowを使える既存のOCR環境で `scripts.prepare_editorial_registration` を実行する。Dotの原画像切り出しの所在を `--dot`、判定表の保存先を `--output` で渡す。判定表には16,764候補それぞれの出典・保留理由を記録する。

`scripts.stage_editorial_registration` は辞書DBを複製したネットワーク隔離コンテナ内の `kojimaru_editorial_qa` に接続する。判定表と `--sha256` を渡して競合を確認し、`--apply` で登録と検証を1トランザクションで行う。追補には直前の登録・詳細のハッシュが必要で、傍訓のv31はv29、語義・注記のv32はv31までの隔離登録を前提とする。同じ判定表で再実行すると、登録済みの項目と出典を照合する。`scripts.check_editorial_registration_http` には判定表とDBの登録記録を渡し、同じコンテナのネットワーク内にあるPostgRESTへ匿名検索を実行する。今回の全件確認も `--workers 1` で実行した。

既存の「六親」の追補は、原本の2列を検証した証拠と今回の判定表を scripts.stage_setsuyo_baseline_annotation に渡して再実行できる。原本確認は Pillow のある環境で --verify-images を実行し、保存した確認結果のSHA-256を指定して隔離DBへ取り込む。判定表の7,752候補とは別に既存IDの更新を照合する。

## 追補時の匿名検索を差分に絞る

隔離DBで登録を適用した後は、`scripts/verify-editorial` で再実行時の照合、匿名検索、全詳細の取得を一度に検証する。以下はv108からv109への変更を検証する例。

```sh
scripts/verify-editorial 109 --since 108
```

v109は追加19項目の匿名検索19件と匿名詳細9,921件の取得を含めて12秒だった。登録済み項目は計8,770件。

新規登録、判定表や詳細が変わった項目、分割を共有する項目を照合し、新たな取り下げ・見出し対象外の候補が非表示かも確認する。出力の `scope` が `changes` のとき、`expected_entries` と `found_entries` は今回の検証対象だけを数える。`total_entries` は登録総数。変更のない項目の検索結果に生じた退行は検出できない。初回や検索仕様の変更後、全件の検証記録を作るときは `--since` を省く。

DB登録前後の照合では同一トランザクション内で PostgreSQL の行バージョンを比較する。対象外の既存行は同じ内容で上書きしても変更として扱う。

言海の二つの旧OCR記録に同じ見出しの本文が分かれていた場合は、原文と一致する座標・文字範囲を確認し、関連する旧IDを同じトランザクションで保存する。

## 匿名詳細の一括取得

詳細一覧は、再実行で検証済みの判定表と登録記録を `scripts.export_editorial_registration_details` に渡してJSONLで取得する。隔離DB内の読み取り専用トランザクションで匿名ユーザーの権限を適用し、PostgRESTと同じ `api.get_entry` を呼ぶ。v99のHTTP応答9,471件と一括取得結果を比較し、全件の値が一致した。

```sh
base=.runtime/dictionary-editorial-20261220/codex-registration
python -m scripts.export_editorial_registration_details \
  "$base-plan-v102.jsonl" "$base-replayed-v102.json"
```

v102は詳細9,651件を取得し、v101の9,582件と値が一致した。追加分は新規登録41項目と旧IDからの参照28件。

## 大日本国語辞典・辞林・下學集・色葉字類抄・類聚名義抄の確認

登録した項目の `extraction_id` が分かる場合は、Compose の ETL から `--key` を必要な件数だけ指定できる。類聚名義抄では `krm:` に翻刻の項目番号を続ける。

```sh
./scripts/compose run --rm --no-deps --entrypoint python etl \
  -m scripts.check_coordinate_import \
  --key 1870620_29_4773_3153 --key 863016_5_1656_1756 \
  --key kagakushu:2538644_8:85 --key iroha-original:3438233_67:10 --key krm:F00001
```

各IDに対応するDBの詳細と匿名APIの応答を照合し、出典を絞った検索と語形検索を試す。対象IDの欠落・重複はエラーになる。同じ資料の同じ検索語はまとめて検索する。既定の並列数は2。負荷を抑えるには `--workers 1` を指定する。

指定したID以外の変更や取り下げ、原資料との一致はこの確認の対象外。座標付きの登録全件を原資料から再照合する場合は `--key` を省く。類聚名義抄の全10巻は `scripts/check_krm.py` で別途照合する。KRMの登録元を特定するハッシュには取り込みコードも含まれるため、既存の版を検証する際はその版のコードを使う。

登録用の索引は `053_registration_indexes.sql` で追加する。抽出ID・取り込み元・先頭の引用資料・翻刻版の検索に使う。座標の重複判定では引き続き個々の引用範囲を照合する。

## 原文語義と公開反映の一括処理

言海の見出し索引と旧OCRでは一項の範囲が異なる。旧OCRの一件をそのまま一語義とは数えない。v123〜124では校訂済みの隣接項目をまとめて照合した。旧OCRが二つ以上の見出しを含む場合のほか、欄外の柱や隣の傍訓が混入した場合もある。前項の末尾に次の項目の本文が含まれていれば、前項の修正と次項の登録を一緒に反映する。

- `scripts.publish_genkai_partitions` は、隔離版の書き出しと公開前の全行、校訂記録を使う。v123では独立して反映できた190組を処理した。v124の `--complete` では追加の前項データと隣接項目を照合し、依存する組を処理した。専用の入力には `preceding-v124.json`、`corrected-v124.json`、`peer-v124.json` がある。旧ID、全文、検索文書、語形と校訂根拠は `published.entry_redirects` に保存する。
- `scripts.publish_editorial_delta` は旧IDの変更も既存語義の置換もない追加版に使う。隔離DBの検証、原文検索、画面検証、`scripts.check_editorial_chain` の出力を揃える。検証記録のハッシュ、前版の登録済みID、両DBの出典ページを照合し、今回の登録IDだけを取得する。
- 公開処理はこのMacのColima上の `kojimaru-db-1`、DB名 `kokusho` に限定する。引数に版番号のみを渡した場合、実際の書き込みと匿名詳細の検査をトランザクション内で行い、最後にロールバックする。`--apply` と試験時のSHA-256を指定した場合のみコミットする。公開済みの版は再適用しない。前後のデータを含む試験SQL、判定表、公開記録は `.runtime/dictionary-editorial-20261220` に保存する。既存台帳のファイル名は互換性のため維持し、実行者は記録内の `operator` に記載した。

v126の実行例。公開済みのため履歴の参照用。

```sh
.venv/bin/python -m scripts.check_editorial_chain 99 126 > .runtime/dictionary-editorial-20261220/codex-verified-chain-v126.json
.venv/bin/python -m scripts.publish_editorial_delta 126
```
