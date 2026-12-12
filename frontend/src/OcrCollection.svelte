<script lang="ts">
  import Highlight from "./Highlight.svelte";
  import { ApiError, getOcrPage, getOcrSources, searchOcr, type OcrPage, type OcrRow, type OcrSource } from "./lib/api";
  import { ocrUrl, type readLocation } from "./lib/navigation";
  let { location }: { location: ReturnType<typeof readLocation> } = $props();
  let loading = $state(false);
  let error = $state("");
  let rows = $state<OcrRow[]>([]);
  let page = $state<OcrPage | null>(null);
  let sources = $state<OcrSource[]>([]);
  let more = $state(false);
  let retry = $state(0);
  $effect(() => {
    const route = location;
    retry;
    const controller = new AbortController();
    loading = true; error = ""; page = null; rows = []; more = false;
    async function load() {
      try {
        const signal = controller.signal;
        const collection = await getOcrSources(signal);
        if (signal.aborted) return;
        sources = collection;
        if (route.path.startsWith("/ocr-page/")) {
          const result = await getOcrPage(route.path.split("/")[2], signal, route.q, route.mode);
          if (!signal.aborted) page = result;
        } else if (route.q.trim()) {
          const result = await searchOcr(route.q, route.mode, route.page, route.source, signal);
          if (!signal.aborted) { rows = result.rows; more = result.hasMore; }
        }
      } catch (cause) {
        if (!controller.signal.aborted) error = cause instanceof ApiError ? cause.message : "OCR本文を読み込めませんでした。";
      } finally { if (!controller.signal.aborted) loading = false; }
    }
    void load();
    return () => controller.abort();
  });
  function pageUrl(number: number) {
    return `/ocr-page/${page!.source_id}_${number}?${new URLSearchParams({ q: location.q, mode: location.mode, source: location.source, page: String(location.page) })}`;
  }
</script>

<section class="results" aria-busy={loading} aria-label="OCR本文">
  <p class="processing"><span class="tag">未校正OCR</span> 誤読・脱字・読み順の乱れを含みます。現代語の説明ではありません。引用時は原本をご確認ください。</p>
  {#if loading}<p role="status">OCR本文を読み込んでいます…</p>
  {:else if error}<div class="error" role="alert"><p>{error}</p><button onclick={() => retry++}>再試行</button></div>
  {:else if location.path.startsWith("/ocr-page/")}
    {#if page}
      <a href={ocrUrl(location.q, location.mode, location.page, location.source)}>← OCR検索へ戻る</a>
      <h1 class="small-title">{page.source.title} · {page.page}コマ</h1>
      <p>{page.source.author} · {page.source.edition_label}</p>
      <div class="citation-links"><a href={page.source_url} target="_blank" rel="noopener noreferrer">原本画像を開く ↗</a><a href={page.source.catalog_url} target="_blank" rel="noopener noreferrer">書誌 ↗</a><a href={page.source.rights.url} target="_blank" rel="noopener noreferrer">{page.source.rights.label}・利用条件 ↗</a></div>
      <p class="ocr-text"><Highlight text={page.raw_text || "このコマにはOCR本文がありません。原本画像をご覧ください。"} positions={page.highlights} /></p>
      <nav class="pagination" aria-label="原資料のコマ">
        {#if page.page > 1}<a href={pageUrl(page.page - 1)}>← 前のコマ</a>{/if}
        <span>{page.page} / {page.source.page_count}コマ</span>
        {#if page.page < page.source.page_count}<a href={pageUrl(page.page + 1)}>次のコマ →</a>{/if}
      </nav>
      <p class="processing">{page.source.processing_notice}</p>
    {:else}<div class="empty"><h1>このコマは収録されていません</h1><a href="/sources">収録資料を見る</a></div>{/if}
  {:else}
    <div class="results-heading"><h2>「{location.q}」のOCR検索結果</h2><span>{rows.length ? `${location.page * 50 + 1}–${location.page * 50 + rows.length}コマ目` : "0件"}</span></div>
    <form class="ocr-filters" action="/ocr" method="get">
      <input type="hidden" name="q" value={location.q} /><input type="hidden" name="mode" value={location.mode} />
      <label>資料で絞り込む <select name="source" value={location.source}><option value="">全資料</option>{#each sources as source}<option value={source.id}>{source.title} {source.edition_label}</option>{/each}</select></label>
      <button class="secondary" type="submit">絞り込む</button>
    </form>
    {#if !rows.length}<div class="empty"><h3>該当するOCR本文は見つかりませんでした</h3><p>短いことばや歴史的仮名遣いでも検索してください。OCRの誤読で一致しない場合があります。</p><a href="/sources">収録資料を確認する →</a></div>
    {:else}<ol class="result-list" start={location.page * 50 + 1}>{#each rows as row}<li class="ocr-result"><a class="result-link" href={`/ocr-page/${row.id}?${new URLSearchParams({ q: location.q, mode: location.mode, source: location.source, page: String(location.page) })}`}><div><h3>{row.title}</h3><span class="reading">{row.edition_label} · {row.page}コマ</span></div><div class="result-description"><p><Highlight text={row.excerpt} positions={row.highlights} /></p><span class="source-count">未校正OCR · 本文を読む →</span></div></a></li>{/each}</ol>
    <nav class="pagination" aria-label="OCR検索結果のページ">{#if location.page > 0}<a href={ocrUrl(location.q,location.mode,location.page-1,location.source)}>← 前の50件</a>{/if}<span>{location.page + 1}ページ</span>{#if more && location.page < 100}<a href={ocrUrl(location.q,location.mode,location.page+1,location.source)}>次の50件 →</a>{/if}</nav>
    {#if more && location.page === 100}<p>検索語や資料で絞り込んでください。</p>{/if}{/if}
  {/if}
</section>
