<script lang="ts">
 import type { Entry } from './lib/api';
 let { index, machine }: {index: NonNullable<Entry['headword_index']>,machine?:Entry['machine_extraction']} = $props();
</script>
<section class="headword-index" aria-label="国語研の見出し索引">
 <p><span class="tag">見出し索引</span> <strong>{index.entry_id}</strong> · 底本 {index.location}</p>
 {#if machine?.engine==='editorial-registration' && machine.definition_status==='extracted'}<p>校訂記録と原本の出典を照合した語義を掲載しています。</p>
 {:else if index.definition_status==='unlinked'}<p>語義未照合。この索引には語義が含まれていません。原典の記述を確認してください。</p>
 {:else if machine?.index_binding?.policy==='same_tier_image_order_pair_v1'}
  <p>同じ見出しの2項目を原画像の掲載順と索引順で区別しています（未校正）。</p>
 {:else if machine?.image_reference}<p>見出し・読み・品詞を原画像の翻刻と照合しました（未校正）。</p>
 {:else}<p>コマ・見出し・読み・品詞の一致により、以下の未校正OCRへ結合しています。</p>{/if}
 {#each index.citations as citation}<p><a href={citation.source_url} target="_blank" rel="noopener noreferrer">言海 · {citation.page}コマ · 原本画像を開く ↗</a></p>{/each}
 <details><summary>見出しデータと出典</summary>
  <dl>{#each Object.entries(index.fields) as [label,value]}{#if value && label!=='底本画像'}<dt>{label}</dt><dd>{value}</dd>{/if}{/each}</dl>
  {#if machine?.index_binding?.policy==='same_tier_image_order_pair_v1'}
    <p>{machine.index_binding.ordered_pair.note}</p>
  {:else}<p>{index.changes}</p>{/if}
 </details>
 <p><a href={index.url} target="_blank" rel="noopener noreferrer">{index.credit} ↗</a> · <a href={index.license.url} target="_blank" rel="noopener noreferrer">{index.license.label} ↗</a></p>
</section>
<style>
 .headword-index {margin:1rem 0;padding:1rem 0;border-block:1px solid var(--line,#d5ddda)}
 summary {cursor:pointer;padding:.5rem 0} dt {font-weight:600} dd {margin:0 0 .5rem;overflow-wrap:anywhere}
</style>
