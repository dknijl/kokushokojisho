# 歴史系 UniDic の横断検索と翻刻の解析

国文学研究資料館での非営利の学術利用を想定し、国立国語研究所の[歴史系 UniDic](https://unidic.ninjal.ac.jp/) 2026年12月版（軽量版）を通常の横断検索と「翻刻を読む」画面に追加した。

## 利用条件と加工内容

- 著作権者は国立国語研究所「通時コーパス」プロジェクトおよび小木曽智信。配布物の原表記は NINJAL Diachronic Corpus Project and Toshinobu OGISO。
- 辞書と国書古辞書による加工版の利用条件は [CC BY-NC-SA 4.0（表示・非営利・継承 4.0 国際）](https://creativecommons.org/licenses/by-nc-sa/4.0/deed.ja)。国書古辞書のプログラムの MIT ライセンスとは区別する。
- 国書古辞書が語彙、品詞、活用、文字種、未知語のコスト、接続情報を抽出し、ブラウザ用に再構成・圧縮した。解析に不要なアクセント等の列は収録していない。加工版の各ファイルに出典、著作権者、変更内容、利用条件を記録し、配布時には同じディレクトリの権利表示ファイルも添える。各版の AUTHORS、LICENSE、README.txt はこのファイルに収めた。
- [国語研の利用条件](https://unidic.ninjal.ac.jp/license)に従い、研究成果の公表時には使用した UniDic を明記する。参考文献は各版のページを参照。

|対象|配布元と版|
|---|---|
|上代・中古|[上代語](https://unidic.ninjal.ac.jp/archive/unidic-jodai-v202612)、[中古和文](https://unidic.ninjal.ac.jp/archive/unidic-chuko-v202612)、[和歌](https://unidic.ninjal.ac.jp/archive/unidic-waka-v202612)|
|中世|[中世文語](https://unidic.ninjal.ac.jp/archive/unidic-chusei-bungo-v202612)、[中世口語](https://unidic.ninjal.ac.jp/archive/unidic-chusei-kougo-v202612)|
|近世|[近世文語](https://unidic.ninjal.ac.jp/archive/unidic-kinsei-bungo-v202612)、[近世江戸口語](https://unidic.ninjal.ac.jp/archive/unidic-kinsei-edo-v202612)、[近世上方口語](https://unidic.ninjal.ac.jp/archive/unidic-kinsei-kamigata-v202612)|
|近代・近現代|[近代文語](https://unidic.ninjal.ac.jp/archive/unidic-kindai-bungo-v202612)、[旧仮名口語](https://unidic.ninjal.ac.jp/archive/unidic-qkana-v202612)、[近現代口語小説](https://unidic.ninjal.ac.jp/archive/unidic-novel-v202612)|
|漢文|[漢文系](https://unidic.ninjal.ac.jp/archive/unidic-kanbunkei-v202612)|

## 横断検索

通常の検索欄に表記「をかしき」、読み「ヲカシキ」、語彙素「可笑しい」、品詞「形容詞」、活用型「文語形容詞-シク」、活用形「連体形」などを入力する。辞書を「歴史系 UniDic」に絞ることもできる。詳細検索の `をかしき 連体形` は同一項目内の AND 検索で、条件が異なる語形にまたがることがある。詳細画面では各語形と出典を確認できる。

- 配布ファイルの `sys.dic` にある12辞書分の18,076,563レコードを抽出した。語彙素ID・語彙素・語彙素読み・品詞の一致するものをまとめ、285,077項目を登録した。見出しは語彙素、読みは語彙素読みを使う。語義は付与しない。
- 活用型、活用形、書字形基本形、仮名形基本形、書字形、仮名形、発音形が同じものをまとめ、2,211,374通りの語形情報と収録辞書の対応を保存した。コストやアクセントの差は区別しない。未指定を示すアスタリスクは検索対象に含めない。
- 公開IDは上記の項目キーから決定する。収録辞書を区別したまま、横断検索では12辞書を1資料として数える。詳細の `unidic.groups` で語形と各配布版を対応付ける。[API仕様](api.md)と[集計値・ハッシュ](../data/unidic-search-202612.json)を参照。

## 読解画面での使い方

1. `/read` で「いとをかしきものなり。」と入力する。
2. 「中古和文 UniDic」を選び「UniDicで解析」を押す。解析は1回1,024文字まで。初回は選んだ辞書だけを同一サイトから読み込む。転送量は約15〜88 MB、展開後は約41〜193 MB。辞書を切り替えると前の辞書を読み込んだワーカーを終了する。
3. 「をかしき」の行には読み「ヲカシキ」、原形「をかし」、語彙素「可笑しい」、品詞「形容詞-一般」、活用型「文語形容詞-シク」、活用形「連体形-一般」が表示される。原形を押すと「をかし」で古辞書を引ける。

ブラウザ内で UniDic の単語コストと接続コストを使って最小コストの経路を求める。読みは仮名形、原形は書字形基本形を表示する。未知語には読みや原形を補わない。空白・改行で解析区間を分け、結合文字を分割せず、照合時のみ NFC に正規化する。空白や未知語の扱い、同点時の候補選択等で MeCab と結果が異なる場合がある。

解析時に本文は送信しない。表記・原形を押した時だけ、その語を既存の辞書検索 API に送る。読解用の候補 API には従来の辞書を使い、UniDic の検索項目は `search_entries` と `get_entry` で提供する。

## 取得と検証

リポジトリ直下で実行する。12辞書を準備する場合は以下のとおり。

```sh
python3 scripts/unidic.py all
python3 scripts/unidic_search.py prepare
make up
./scripts/compose build etl
./scripts/compose run --rm --no-deps --entrypoint python etl scripts/unidic_search.py publish
```

検索だけなら最初のブラウザ用辞書生成を省略できる。`prepare` は全12版を取得・検証し、`data/processed/unidic-202612.jsonl` を生成する。`publish` は固定した SHA-256 を確認し、出典・検索文書・詳細・公開件数を同一トランザクションで登録する。既存の同じ版の再登録は行わない。マイグレーション048と049が必要。旧Ubuntuサンプルには含めない。

ブラウザ用の `scripts/unidic.py` は引数なしでは中古和文のみを準備する。指定した辞書を追加するには `python3 scripts/unidic.py waka kindai-bungo` のように[固定版の一覧](../data/unidic-202612.json)のキーを指定する。元の ZIP は `data/raw/unidic/` に保存する。版ごとに SHA-256 と権利表示を検証し、異なる配布物の取り込みを止める。

生成した `frontend/unidic/` は Compose の web に読み取り専用でマウントする。辞書を後から追加した場合は画面を再読み込みする。別の静的サーバーを使う場合は同ディレクトリを `/unidic/` に配置し、拡張子 .gz のファイルを自動展開せずに配信する。元の ZIP と加工版は Git 管理外。ブラウザ用の辞書がなくても横断検索は使える。

```sh
./scripts/compose run --rm --no-deps node test
./scripts/compose run --rm --no-deps browser-tests npx playwright test unidic.spec.ts
```

2026年12月24日の検証では、各辞書で同じ10例を処理し、MeCab 0.996 と計1,324語の表記・読み・原形・語彙素・品詞・活用型・活用形が一致した。これは実装の照合結果であり、古文の解析精度の評価は別途必要。
