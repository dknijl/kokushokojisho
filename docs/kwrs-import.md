# 二十巻本和名類聚抄［古活字版］

[国立国語研究所の翻字本文](https://www2.ninjal.ac.jp/textdb_dataset/kwrs/)（2017年11月9日公開、[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)）全20巻を2026年12月15日に取得した。底本は元和3年刊、国立国会図書館蔵 WA7-102。[NDLの書誌・画像](https://dl.ndl.go.jp/pid/2606770)は資料一覧から、各巻のTXTは個々の項目から開ける。各巻の翻字担当者は配布ファイル末尾から読み取り、項目ごとに表示する。

## 検索できる範囲

配布元が目録などを省いた翻字本文の全8,511行を登録した。凡例の例示や更新履歴は検索項目に含めていない。巻・部・類・丁・表裏・行は配布元の所在欄のまま残した。同じ所在に複数の名称が並ぶため、IDは巻番号と巻内の本文行順で区別する。

- 3,357行は見出し語欄を使い、割注を含む原表記も保持した。
- 残る5,154行は見出し語欄が空のため、注文の先頭から割注または全角空白の手前までを検索名にした。原欄は空のまま保存し、画面に明記する。巻六の「山埼」（`KWRS:06:0002`）などが該当する。
- 4,871行は注文・割注付き。名称だけの3,640行に語義は作っていない。万葉仮名などは原文で検索できる。読みの推定や現代語訳は行っていない。

「望月」（`KWRS:01:0005`）は注文中の「毛知都岐」でも引ける。検索APIでは `source_ids: ["2606770"]` を指定する。`source_transcription.dataset` が `kwrs` の場合、引用の `page` は巻番号、`edition_label` は原文の所在、`source_url` は国語研の巻別TXT。NDLのコマ対応は推測していない。

## 保存と再実行

[固定版の一覧](../data/kwrs-20171109.json)に巻別の件数・SHA-256と出典ページのSHA-256を記録した。元ファイルは `data/raw/objects` に保存した。引用位置はBOMと改行を含む元のUTF-8テキストに対するUnicodeコードポイントの半開区間。巻三「乳」の引用符付き改行と巻七「利根郡」の注文列欠落は原行を保持した上で処理する。

```sh
./scripts/compose build etl web
./scripts/compose run --rm etl kwrs fetch
./scripts/compose run --rm etl kwrs validate
./scripts/compose run --rm etl kwrs import --dry-run
./scripts/compose run --rm etl kwrs import --publish
./scripts/compose run --rm --no-deps --entrypoint python etl scripts/check_kwrs.py
```

同じ固定版の再登録では行を追加しない。配布ファイルが変わった場合は取り込みを停止する。[検証記録](evidence/kwrs-acceptance.json)は原文、登録内容、公開項目と検索用表記を照合し、全巻の先頭行で検索・読解・詳細APIを確認した結果。
