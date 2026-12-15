# Try 国書古辞書 on Ubuntu 26.04

Use a fresh Ubuntu 26.04 machine with systemd, amd64 or arm64, at least 2 GB of available RAM and a free loopback port 8080. Allow about 3 GB of free disk space. The installer needs internet access for system packages and the frontend build. The indexed dictionary is included in this checkout.

From the repository root, run the script with its filename as shown.

```sh
sudo ./example/ubunutu_setup.sh
```

Enter the **CPU cores** and **available memory in GB** you can spare for this example. The installer starts the services and checks a search in each of the eight dictionaries before printing the URL.

1. Open [国書古辞書 and search for 春](http://127.0.0.1:8080/search?q=春). Use the 辞書 dropdown to compare the same headword across eight dictionaries. Open an entry to see its wording and sources.
2. In the [reader](http://127.0.0.1:8080/read), enter `春`, press **文章から辞書候補を抽出**, then click the word to see dictionary candidates.
3. Try [毛知都岐 in 和名類聚抄](http://127.0.0.1:8080/search?q=毛知都岐&dictionary=kwrs) to find 望月 by text in its annotation. The [OCR search for 春](http://127.0.0.1:8080/ocr?q=春) searches page text separately.

For a remote Ubuntu host, run `ssh -L 8080:127.0.0.1:8080 user@host` from your computer and open the same links.

## Connect from Svelte

The installer builds the repository's [Svelte frontend](../frontend/src/lib/api.ts) and SDK with the temporary Node.js 26 toolchain pinned in [`.nvmrc`](../.nvmrc). Nginx serves the build and forwards allowed requests under `/api/rpc/` and `/api/v1/rpc/` to PostgREST. In a component in the same app, use the existing typed helper.

```svelte
<script lang="ts">
  import { searchEntries } from "./lib/api";
  const results = searchEntries("春", "literal", 0);
</script>

{#await results then page}
  {#each page.rows as row}
    <a href={`/entries/${row.id}`}>{row.headword} · {row.reading}</a>
  {/each}
{:catch error}
  <p>{error.message}</p>
{/await}
```

For another Svelte app, proxy `/api` to `http://127.0.0.1:8080` in Vite and send the same JSON request shown below with `fetch`. Keep the path prefix. No database credentials go in client code.

```sh
curl -fsS http://127.0.0.1:8080/api/rpc/search_entries \
  -H 'Content-Type: application/json' \
  -d '{"q":"春","query_mode":"literal","page_size":5,"page_offset":0}'
```

The RPC can return one extra row to signal another page. See the [API reference](../docs/api.md) for lookup, entry details and OCR requests.

## Configuration and checks

Anonymous PostgREST requests run in read-only transactions. Svelte sends search text and lookup parameters by POST to read-only RPCs. The installer applies [migration 047](../db/migrations/047_anonymous_read_only.sql) after restoring the sample and on each rerun. It checks that PostgREST rejects a request requiring a writable transaction with HTTP 405 and PostgreSQL code `25006`.

- Preview settings with `./example/ubunutu_setup.sh --plan`. PostgreSQL uses 25% of the supplied memory for shared buffers (up to 8 GiB), with a 62.5% cache estimate. Parallel workers scale with CPU count. The PostgREST pool uses the smallest of twice the core count, twice the memory in GB and 32. These are starting estimates for this read-only demo.
- The script adds the [PGDG and Groonga package repositories](https://pgroonga.github.io/install/ubuntu.html), installs PostgreSQL 19 and PGroonga, and downloads [PostgREST 16.8](https://github.com/PostgREST/postgrest/releases/tag/v16.8). It checks SHA-256 digests for downloaded archives and verifies the physical backup with `pg_verifybackup`.
- Configuration lives in `/etc/kojimaru/`. The dedicated PostgreSQL instance uses `/var/lib/kojimaru/collection/pgdata` and a local Unix socket. PostgREST connects through peer authentication and uses the restricted `kokusho_anon` role. Rerunning setup preserves the recognized sample, rebuilds the web app, replaces generated configuration and restarts the sample services.
- The installer enables and reloads Ubuntu's Nginx service. The example uses `/etc/nginx/conf.d/kojimaru.conf`, `/var/www/kojimaru` and `127.0.0.1:8080`. Ubuntu's default Nginx site may also serve a welcome page on port 80. Existing sites and PostgreSQL clusters are left in place.

```sh
sudo systemctl status kojimaru-db kojimaru-api nginx
sudo journalctl -u kojimaru-db -u kojimaru-api -n 50
sudo -u postgres psql -h /run/kojimaru-db -p 5419 -d kokusho \
  -c 'SELECT api.get_release_info()' \
  -c "SELECT indexrelname, idx_scan FROM pg_stat_user_indexes WHERE indexrelname LIKE '%pgroonga%'"
```

## Sample and credits

`data/kojimaru-pg19.tar.xz` is a 50,565,324-byte physical backup from a separate Ubuntu PostgreSQL 19.0 cluster with PGroonga 4.1.1. It contains **21,912 entries, 16,790 senses, 69,310 lookup forms and 1,002 OCR pages**. The entry, OCR and variant indexes are already built. The backup contains no database passwords. Use it only as a standalone sample cluster.

| Dictionary | Sample entries |
| --- | ---: |
| 和名類聚抄 | 3,300 |
| 類聚名義抄 | 3,300 |
| 色葉字類抄 | 1,451 |
| 下學集 | 661 |
| 節用集（文明本を含む） | 3,300 |
| 辞林 | 3,300 |
| 言海 | 3,300 |
| 大日本国語辞典 | 3,300 |

The [export](export.sql) takes published entries across 26 source records and up to 45 OCR pages from each of 24 volumes. It favors shared headwords and entries with modern glosses, and keeps original IDs, readings, annotations and citations. OCR and machine-extracted text are uncorrected. AI-generated modern glosses are unreviewed. Some entries have no recorded sense.

- 国立国語研究所 [二十巻本和名類聚抄［古活字版］](https://www2.ninjal.ac.jp/textdb_dataset/kwrs/) and [『言海』見出しデータベース Ver.202510](https://www2.ninjal.ac.jp/textdb_dataset/genk/) are used under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). See the [transcription notes](../docs/kwrs-import.md) and [index corrections](../docs/genkai-index.md).
- Ikeda, Shoju. [KRM: Database of the Kanchi-in Manuscript of Ruiju Myōgishō, v1.2.7](https://doi.org/10.5281/zenodo.22164768). Zenodo. The KRM transcription and its [adaptations for search and page links](../docs/krm-import.md) are distributed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
- 辞書語彙データベース [色葉字類抄 v2023-02](https://jisho-goi.kojisho.com/jiruisho) and [文明本節用集 v2023-11](https://jisho-goi.kojisho.com/bunmei) are used under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). [Import notes](../docs/jisho-goi-import.md) describe search forms added to the transcriptions. Contributor names and source links appear in the [sources view](http://127.0.0.1:8080/sources).
- The [National Diet Library editions](../docs/ocr-collection.md) are marked PDM. The sample includes searchable OCR excerpts and links to the scans.
- Variant mappings retain their [MIT notice](../vendor/kokusho-itaiji-search/LICENSE).

To rebuild the sample, apply migrations 001–046 in order, each in its own transaction, to an empty `kokusho` database in a fresh PostgreSQL 19 cluster. Run `psql -Xq -v ON_ERROR_STOP=1 -v entries=3300 -v pages=45 -f example/export.sql` against the populated source database. Pipe its output to `psql -X -v ON_ERROR_STOP=1` on the isolated target, then apply [finish.sql](finish.sql) there. With the target idle, take a plain `pg_basebackup -X fetch -c fast`, verify it, archive the backup directory contents with GNU tar using `--sparse`, and compress with `xz -T1 --lzma2=preset=6,dict=1MiB`. Update the installer's checksum and sample counts when replacing the archive.
