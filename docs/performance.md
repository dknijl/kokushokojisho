# Measured search performance

These are synthetic load measurements, not dictionary-quality results. The 200 ms p95 target is **not met for broad searches** on this local setup.

PostgreSQL 18.7 / PGroonga 4.1.1 / Groonga 16.1.8 in an arm64 Colima Docker VM; shared_buffers 128 MB, work_mem 4 MB, PostgREST pool 10. Each warm case uses 40 HTTP requests with ten concurrent workers. The path is directly to PostgREST on the private Docker network, excluding public Nginx/TLS. First-observation timing is recorded separately but is not a controlled OS cold-cache test. The data intentionally includes very common terms, rare terms, and variant characters.

| Query case | 100k rows p95 | 1m rows p95 | 1m failures / 40 |
| --- | ---: | ---: | ---: |
| Rare term | 139.2 ms | 34.8 ms | 0 |
| Variant `笔衟` | 6.0 ms | 14.7 ms | 0 |
| OR | 11.8 ms | 210.8 ms | 0 |
| Frequent `草木` | 275.3 ms | 2014.0 ms | 26 timeouts |
| Frequent term, offset 5000 | 269.4 ms | 2014.3 ms | 38 timeouts |

Raw requests/failure counts, load duration, environment settings and plans are in `docs/evidence/benchmark-*.json` and `benchmark-*-plan.txt`. Timeout latency is included in p95, not discarded as if those requests succeeded. The lower 1m rare-term timing is an observed effect of this small local run and cache/plan history, not a claimed scaling speedup.

Run `python3 scripts/integration.py --benchmark` to recreate the isolated benchmark. It drops only its own temporary database after recording evidence. It does not seed the public service. Limits and query semantics were not relaxed to meet a target.

Broad searches must score and order many matching rows. Before a production rollout, repeat on the intended host with representative real public projections, inspect the inner SQL plans, and evaluate the plan's proposed cursor/result-snapshot approach. No truncation of matching candidates, alternate search engine, forced index-only production policy or changed ranking has been introduced to conceal these costs.

## 2026-12-29に公開データで再計測

見出し検索は、順位を付けて取得ページを確定してから、返す33行の強調範囲を計算する。語義検索は原文と感情分類で使う索引を分け、共通実行計画でも該当する索引を利用できる。既存関数と比較した14条件で、本文、順位、スコア、強調範囲が一致した。

| 検索条件 | 既存の実装 | 変更後 |
| --- | ---: | ---: |
| 見出し検索「草木」、500件目から | 127.1 ms | 11.5 ms |
| 語義検索「こと」、先頭 | 6回目に4,218 ms | 22.3 ms |
| 語義検索「こと」、500件目から | 計測中に時間切れ | 19.2 ms |

見出し検索と変更後の語義検索500件目は、初回を除いた中央値。語義検索先頭は6回目の観測値。計測は同じColimaのDBで行い、変更後の関数はセッション内だけに定義した。マイグレーションはロールバックを前提に匿名ロールで確認した。

出典座標や校訂メモだけを変更する際は、内容が一致する検索用の順位表・語義表・感情語表の行を更新しない。公開データを複製した一時表700項を5回更新した試験では、この3表への書き込みが10,730行分から0になり、700項の更新時間の中央値は125.1 msから98.2 msになった。語義本文の変更・語義の削除、検索対象の出典変更、分類の変更後は3表とも従来実装と一致した。

検索画面は公開情報と検索結果を並行して要求する。公開情報の応答を止めても検索要求が送られ、画面遷移後に古い応答が表示されないことをブラウザで確認した。

### 辞林の引用競合検査と他辞書への適用

2026年12月29日、辞林の15コマ・125範囲の照合では、同一辞書の37,906項からハッシュ表を15回作り、3,044件の引用に対してOCR範囲の展開を25,104回実行していた。コマに該当するIDで資料を絞り、OCR範囲は候補との結合前に一度だけ展開する。競合検査のSQLに限りJITを止め、実行後に呼出元の設定を復元する。

同一トランザクションで現行の公開データを使い、既存IDを除外しない場合と更新対象のIDを除外する場合を比較した。4辞書とも重複・引用競合とその根拠が変更前と一致した。後者の3回の中央値は辞林32項で775→222 ms、大日本国語辞典70項で1,482→736 ms、色葉字類抄5項で573→88 ms、下學集4項で544→55 ms。計測は `find_conflicts` の範囲。公開表の更新は含まない。[比較結果](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-all-dictionary-review-20261227/jirin-recheck-2218/real-conflict-check.json)
