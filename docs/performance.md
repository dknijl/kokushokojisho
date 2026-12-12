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
