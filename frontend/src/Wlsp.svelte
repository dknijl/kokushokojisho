<script lang="ts">
  import type { Entry } from './lib/api';
  import { searchUrl } from './lib/navigation';

  let { source }: { source: NonNullable<Entry['source_transcription']> } = $props();
  let citation = $derived(source.citations[0]);
</script>

<section aria-label="分類語彙表の意味分類" class="wlsp">
  <p><span class="tag">分類語彙表</span> ver.{source.version} · {source.entry_id}</p>
  <h3>意味分類</h3>
  <p class="path">{citation.edition_label}</p>
  {#if source.classification_code}
    <a href={searchUrl(source.classification_code, 'literal', 0, 'wlsp')}>
      同じ分類番号の語を見る →
    </a>
  {/if}
  <details>
    <summary>見出し・読みと原データ</summary>
    <dl>
      {#each source.fields as field}
        {#if field.value}<dt>{field.label}</dt><dd>{field.value}</dd>{/if}
      {/each}
    </dl>
    <p>bunruidb.txt 第{citation.page}行から</p>
    <pre>{citation.quote}</pre>
    <p>{source.changes}（{source.snapshot_date}取得）</p>
  </details>
  <p>{source.credit}</p>
  <p><a href={source.url} target="_blank" rel="noopener noreferrer">国語研の解説 ↗</a> ·
     <a href={source.entry_url} target="_blank" rel="noopener noreferrer">配布ファイル ↗</a> ·
     <a href={source.license.url} target="_blank" rel="noopener noreferrer">{source.license.label} ↗</a></p>
</section>

<style>
  .wlsp {margin:1rem 0; padding:1rem 0; border-block:1px solid var(--line); overflow-wrap:anywhere}
  .path {font-size:1.15em; font-weight:600}
  details {margin-block:1rem}
  summary {cursor:pointer; padding:.5rem 0}
  dl {display:grid; grid-template-columns:auto 1fr; gap:.25rem 1rem}
  dt {font-weight:600}
  dd {margin:0}
  pre {white-space:pre-wrap}
</style>
