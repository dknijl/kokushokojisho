# 言海の旧OCR引用をまとめて校正する

ユーザー用のコマンドとしてインストールするには、リポジトリのルートで `ln -s "$PWD/scripts/prepare-genkai-proofs" "$HOME/.local/bin/prepare-genkai-proofs"` を実行する。インストール後は任意のディレクトリから呼び出せる。

リポジトリのルートで、校訂証跡の所在と原画像のハッシュを含む既存の profile.jsonl を指定する。出力先には新しいディレクトリを使う。

```sh
profile="$HOME/temp/dot/kojimaru/genkai-50page-20261228-1218/group-next/profile.jsonl"
out=".runtime/genkai-review-$(date +%Y%m%d-%H%M%S)"
scripts/prepare-genkai-proofs "$profile" "$out"
```

ローカルの PostgreSQL から未登録索引と公開引用を読み取り専用の同一トランザクションで取得する。索引と校正ファイルの両方の範囲を調べ、旧IDを共有する項目を一つの群にまとめる。旧語義が複数ある場合、全語義の引用が同一のときだけ一組として扱う。現代語訳、用例、活用形、校訂済み語義のある旧項目は通常の分割対象から外す。

画像転写の引用を原OCRとの重複判定に使うのは、引用に原OCRの文字範囲が記録されている場合に限る。転写本文内の文字位置は重複判定から除き、原画像と公開出典は登録前に確認する。

- `queue/routes.jsonl` に全項目の判定、旧ID、割り当てた引用領域を保存する。複数の旧ID、引用の欠落や重複、証跡不一致は群ごとに保留する。
- `queue/group-live.json` と `queue/profile.jsonl` は分割候補の選別に使う。群内の全キーを一緒に確認する。独立項目は `independent` で抽出できる。
- `sheets/ページ番号/` の画像と packets.json の同じ番号を照合する。各カードの draft_text は既存の校訂案で、要約を含む。body_differences の各要素は OCR 本文中の開始・終了位置、原OCR、校訂案の順。終了位置は含まない。
- `queue/suggestions.json` は原OCRの切り分け案。語義の数、傍訓、隣項との境界、見出しを原画像で確認する。未確認の案を登録決定として扱わない。登録時は既存の分割検査で最新の旧ID・引用・転送先を再検証する。

## 再測定

```sh
.venv/bin/python -m scripts.benchmark_genkai_proofs "$out/snapshot.jsonl" "$profile"
.venv/bin/python -m scripts.benchmark_genkai_proofs "$out/snapshot.jsonl" "$profile" --full
```

同じ入力に対し、順番を入れ替えて3回ずつ実行し、中央値を比較する。各工程は独立の比較で、倍率は掛け合わせない。--full は同じ検査を行うキャッシュなしの逐次実装と最適化版で、時刻を含む集計以外の全出力の SHA-256 一致を検査する。DB取得、シート描画、人による確認、公開登録は計測外。

2026年12月29日10時35分のスナップショット（SHA-256 6ec686f2599307d5e90c7cfb01a96b3edebcae168f72ad259d278ec9ca5f7302）では未登録2,032項のうち1,889項に重複があった。937群1,027項の引用を割り当て、独立136項を加えた1,163項の原画像357枚を生成した。残り869項は保留。下書き224項は確認対象に含む。

| 処理 | 比較用実装 ms | 改善後 ms |
|---|---:|---:|
| 対象外ページを範囲展開前に除外 | 15.06 | 10.56 |
| 64文字区間ごとの引用照合 | 38.01 | 26.64 |
| 同じ項目と旧IDの組を一度だけ処理 | 6.79 | 3.15 |
| 校訂証跡の読込と検証結果を共有 | 433.95 | 84.95 |
| OCR領域を開始・終了位置で索引化 | 118.14 | 70.14 |
| 同一ページの画像ハッシュ計算を共有 | 1981.98 | 348.86 |
| 画像検証を4並列化 | 361.85 | 98.06 |
| 校正用ファイル一式の生成と一致確認 | 3139.91 | 784.74 |

## 複数の旧項目にまたがる引用の一括登録

一つの旧OCR項目に複数の別見出しの引用が混入している場合は、原画像で確認した帰属先ごとに旧引用を記録する。登録時は参照先の項目を先に組み立て、旧引用の全範囲が各項目または欄外記録に一度ずつ割り当てられることを確認する。関係する旧項目と公開語義を同じ取引で更新する。

208コマでは、絎・草枯・臭木・剉碓・楔の5項を本登録し、旧4行の引用27範囲を照合した。旧ID4件の転送と、匿名検索24件を別接続で確認した。 [旧引用の帰属と原OCR照合](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-208-connected-1712/archive-verification.json) [公開検証](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/genkai-208-connected-1712/verified.json)

76・426・504コマは、旧4項の引用を原画で7見出しに配分し、一度の取引で本登録した。504コマの「被告」の先行OCR行に含まれていた傍訓「カニカク」は、字の位置から隣の「牽（ひこじろふ）」に結び付けた。旧4IDの転送と新7項の匿名検索31件を確認した。 [登録と公開検索](../.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/priority-setsuyo-genkai-1833/genkai-connected/verified.json)
