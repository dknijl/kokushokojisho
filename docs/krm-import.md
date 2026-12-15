# KRM v1.2.7 の取込

類聚名義抄は、Ikeda, Shojuによる [KRM v1.2.7（Zenodo 22164768）](https://zenodo.org/records/22164768) のTSVから取り込む。OCRやLangExtractは使用しない。

10巻・32,607項目、119,403注記、36,352和訓、27,984音注レコードを保持する。42,329件の文字レコードのうち4件は原データで `〔抹消〕` とされ、対応する見出し項目がない。これらは削除せず、原TSVと取込例外記録に保存する。残る42,325件は見出し項目に結合される。1,322行のNDL対応表で全見出し項目を原本のコマへ対応付ける。

## 固定版とライセンス

固定内容は [data/krm-v1.2.7.json](../data/krm-v1.2.7.json) に記録した。Zenodoのバージョン値は `v1.2.7`、公開ZIPのMD5は `a8110779fb1aab32aab7f438472f1aaf`。取得時に照合し、以後はZIPと各TSVをSHA-256で検証する。ZIPのSHA-256は `3216e3650eb9890d85e888c107878956cd6d79c913ab4011905a1331fb55007b`。

同梱READMEの引用欄には旧版v1.2.6の記述が残っているが、取得・引用の版はユーザー指定のZenodoレコードとアーカイブのv1.2.7に固定する。GitHubのmainや最新リリースへ自動追従しない。

翻刻データと本サービスによる結合・検索用の加工は [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) で提供する。作者、タイトル、版、DOI、変更内容とライセンスURLを各項目のAPI、項目詳細、読解画面、出典・利用条件一覧に表示する。NDL原本画像のPDMと翻刻データのCC BY-SAを混同しない。原本画像は取得・転載していない。

引用：Ikeda, Shoju. *KRM: Database of the Kanchi-in Manuscript of Ruiju Myōgishō*. v1.2.7. Zenodo. https://doi.org/10.5281/zenodo.22164768

## 原本のコマへの対応

Zenodo 22164768 の配布版は `v1.2.7`。同じZIPにある `krm_main.tsv` と `krm_ndl.tsv` のファイル内の版はそれぞれ `1.2.22` と `1.1.5` である。[Glyph Atlasの固定リビジョン](https://github.com/mkpoli/glyph-atlas/blob/c371f1a799cf0e4a0cb0550762ba9f474abe49a4/data/sources/hdic-krm.yaml)が示す `1.2.24` とは区別する。DOIだけで版の一致を判定しない。

取り込み時に `krm_main.tsv` の `entry_id` をキーに、[HDICの対応表](https://shikeda.github.io/docs/krm/02-data-overview/02-07-ndl/)の `Book` と `Kazama` を引く。たとえば `K01001310` の `K01` は仏上、続く `001` は風間版1ページ。1,322行を巻と風間版ページでまとめると1,244組になり、各組のURLは一意だった。天理版では法上37ページが19コマ（風間版31ページ）と22コマ（風間版37ページ）に分かれるため、天理版ページは照合に使わない。

上流IDは `dict.source_entries.source_entry_key`、公開項目の `transcription.entry_id`、典拠の `transcription_location.entry_id` に残る。[移行045](../db/migrations/045_krm_ndl_page.sql) は[全件照合済みの取り込み](evidence/krm-full-comparison.json)の典拠を使う。両TSVのハッシュを含む固定情報と取り込みコードから算出した `artifact_id`、版、ID、原典位置、コマの照合に失敗した場合や、同じ巻・風間版ページに異なるURLがある場合は、検索結果の `ndl_page_url` を空にする。見出しからの推定は行わない。別の取り込みに切り替える際は再照合し、許可する `artifact_id` を更新する。

既存の公開データには移行045だけで反映できる。次の操作にある再取り込みや再公開は不要。

## 操作

```sh
uv sync --locked
uv run kokusho-dictionary krm fetch
uv run kokusho-dictionary krm validate
./scripts/compose run --rm etl krm import --dry-run
./scripts/compose run --rm etl krm import --publish
./scripts/compose run --rm --entrypoint python etl scripts/check_krm.py
```

DB操作は既存ComposeのETL／publisher接続を使う。`--publish`を付けない `import` は非公開の正本へ格納する。同じ版・取込処理を再実行した場合、取込履歴は再利用し、公開項目は安定IDで更新する。他の辞書の項目を置き換えない。原TSVは `data/raw/objects/` に改変せず保存される。

## データの扱い

- TSVのコメント行、引用符で囲まれたタブ・改行を扱い、値と原TSVの行・フィールド位置を保持する。Unicode正規化で原データを上書きしない。
- `entry_id`、`definition_seq_id`、`wakun_id`等の明示キーで結合する。重複ID・孤立参照はエラーにし、曖昧なNDL対応は保留する。
- 注文・和訓・音注・字体注・義注と編者注を区別する。現代語の語義を生成しない。KRMの原字形欄や声点表記も残す。
- `wakun_form`を検索語形とし、元の`wakun_elements`を別に保持する。例えばF00001は検索語形「まぼる」、翻刻「マホル」。これをOCRの自動訂正とは扱わない。
- 同一項目の複数和訓を配列で保持する。明示的な `／` 区切りの語形は検索用に分けるが、原値も保存する。見出しを構成する文字は「構成文字」として検索し、同義の異体字だとは推定しない。
- 既存の `ingest.source_assets/pages/extraction_runs/candidates` と `dict.works/editions/source_entries/source_senses/forms/citations` を再利用。TSV原本は `ingest.pages` のファイル単位レコード、全列と結合関係は候補payload、公開読解用データは `published` に保存する。ここでの原文位置はOCRでなくTSVのUnicodeコードポイント位置である。
- `transcription` に個別の注記・和訓・音注レコードを返す。`senses` の注文全体は互換性を保つための表示で、注記全てを一つの意味だと解釈しない。

## 受入確認

[全巻件数・API検証結果](evidence/krm-acceptance.json) を `scripts/check_krm.py` で再生成できる。ブラウザ検証は `frontend/tests/browser/krm.spec.ts`。`人` および `F00001` から [公開項目](http://192.168.0.200:9090/entries/726613374725259298) を取得し、[NDL 2586891・6コマ](https://dl.ndl.go.jp/pid/2586891/1/6) へのリンクとKRMのライセンス表示を確認する。リンククリックのテストは原本画像を取得せず、遷移先URLを検証する。

これはKRMの固定版全件の取込検証であり、本サービスで独立した学術校訂・正解データ評価を実施したという意味ではない。色葉字類抄・節用集およびLangExtract共通基盤は別途継続する。

## 公開項目の全件照合（2026-12-12）

固定TSVをハッシュ検証後に再読込し、各項目IDから公開形式を再構成した。公開DBの対象項目を64件ずつ読み、IDの重複や欠落がなく、全32,607件の内容が一致することを確認した。各引用のCC BY-SA 4.0、NDL原典URLと保存済みIIIFマニフェストのCanvasも照合した。[照合結果と原典別の件数](evidence/krm-full-comparison.json)を参照。この照合は取り込みの再現性を調べたもので、翻刻の学術的な正誤の判定は行っていない。
