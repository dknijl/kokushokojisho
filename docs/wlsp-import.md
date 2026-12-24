# 分類語彙表

[国立国語研究所の分類語彙表](https://clrd.ninjal.ac.jp/goihyo.html)を標準辞書として収録した。検索対象を「すべての辞書」にすると古辞書と一緒に引ける。「分類語彙表」に絞ると、例えば「春」は「季節」「途中・盛り」「感情・気分」の3項目に分かれる。各項目から同じ分類番号の語を検索できる。同じ分類に含まれる語がすべて同義とは限らない。

## 出典と利用条件

国立国語研究所(2004)『分類語彙表増補改訂版データベース』(ver.1.0)

上記は[配布元が指定する引用表記](https://github.com/masayu-a/WLSP/blob/e809cf8203f8ab2ab2adef60d2fd0b2f643ac524/readme.txt)。使用した[配布版](https://github.com/masayu-a/WLSP/tree/e809cf8203f8ab2ab2adef60d2fd0b2f643ac524)は ver.1.0.1（2018年3月14日）。著作権者は国立国語研究所。原データと今回の加工分には[CC BY-NC-SA 3.0 非移植](https://creativecommons.org/licenses/by-nc-sa/3.0/deed.ja)が適用される。非営利で利用し、再配布時には出典、変更内容、ライセンスを明示し、翻案物の共有時は継承条件を守る。商業利用の相談先は配布元のREADMEにある。プログラムはMIT、他の辞書は各資料の条件に従う。

## 収録範囲と加工内容

- 配布版の `bunruidb.txt` は101,067行。国語研の案内にある101,070件との差は、レコードID 024807、024809、053757 が配布ファイルにないため。欠番を補わず、区切り記号「＊」の240行を検索対象から除いた。
- 併記の分割行5,016行を元の見出し番号にまとめ、895分類、95,811項目を登録した。元の見出し本体・見出し・読みと分割行の各表記を検索できる。「市立」は「しりつ」「いちりつ」の両方で同じ項目に一致する。分類の異なる同形語は統合していない。
- 詳細には類・部門・中項目・分類項目と分類番号を表示する。分類を語義や品詞に変換せず、語義配列は空にした。原データの15列は併記分も含めて引用に残した。逆読みは原データの確認用で、検索用の読みには加えていない。
- APIの資料ID `9000000001` はこのアプリ内の識別子。項目ID `WLSP:030548` は「国語」のレコードIDに由来する。CSVの物理行番号は30,546行目。引用の `page` は先頭行の1始まりの番号、文字位置は CP932 で復号したファイル全体を基準とする0始まりの半開区間。

## 取得・取り込み・検証

通常の開発用DBを起動し、以下をリポジトリのルートで実行する。他の辞書と同じく原ファイルはGitに含めない。[固定版の情報](../data/wlsp-1.0.1.json)にあるコミットから原本、解説、利用条件を取得し、SHA-256を検証して `data/raw/objects` に保存する。取得済みなら再取得しない。

```sh
./scripts/compose build etl web
./scripts/compose run --rm etl wlsp fetch
./scripts/compose run --rm etl wlsp validate
./scripts/compose run --rm etl wlsp import --dry-run
./scripts/compose run --rm etl wlsp import --publish
./scripts/compose up -d web api
./scripts/compose run --rm --no-deps --entrypoint python etl scripts/check_wlsp.py
```

同じ版は再登録しても重複しない。異なる版で既存の公開内容を自動的に置き換えない。[検証結果](evidence/wlsp-acceptance.json)には原本と登録・公開データを照合した項目数、読解用の語形数、APIで確認した「国語」のIDを記録した。
