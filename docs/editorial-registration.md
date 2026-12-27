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

隔離DBで前回の匿名検索が成功していれば、`--since` に前回の判定表とDBの登録記録を渡す。たとえば、隔離APIに接続できるETL環境でv96からv97への変更を確認するには、次のように実行する。

```sh
base=.runtime/dictionary-editorial-20261220/codex-registration
python -m scripts.check_editorial_registration_http \
  "$base-plan-v97.jsonl" "$base-replayed-v97.json" \
  --since "$base-plan-v96.jsonl" "$base-replayed-v96.json" --workers 1
```

新規登録、判定表や詳細が変わった項目、分割を共有する項目を照合し、新たな取り下げ・見出し対象外の候補が非表示かも確認する。出力の `scope` が `changes` のとき、`expected_entries` と `found_entries` は今回の検証対象だけを数える。`total_entries` は登録総数。変更のない項目の検索結果に生じた退行は検出できない。初回や検索仕様の変更後、全件の検証記録を作るときは `--since` を省く。

DB登録前後の照合では同一トランザクション内で PostgreSQL の行バージョンを比較する。対象外の既存行は同じ内容で上書きしても変更として扱う。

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
