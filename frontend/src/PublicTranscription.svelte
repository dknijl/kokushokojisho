<script lang="ts">
 import Wlsp from './Wlsp.svelte';
 import type { Entry } from './lib/api';
 let { transcription }: {transcription: NonNullable<Entry['source_transcription']>} = $props();
 let kwrs = $derived(transcription.dataset === 'kwrs');
</script>
{#if transcription.dataset === 'wlsp'}
 <Wlsp source={transcription} />
{:else}
<section class="public-transcription" aria-label="公開翻刻データ">
 <p><span class="tag">公開翻刻</span> {transcription.title} · {transcription.version} · <strong>{transcription.entry_id}</strong></p>
 {#if kwrs}
  <p>{transcription.citations[0].edition_label}</p>
  {#if transcription.derived_headword}<p>見出し欄が空のため、注文の冒頭を検索用の見出しにしています。</p>{/if}
  {#if transcription.note_status==='not_in_dataset'}<p>この行には名称のみが記載されています。</p>{/if}
 {:else}
 {#if transcription.note_status==='not_in_dataset'}<p>この項目の注文は公開データにありません。見出し・読みと原典を確認できます。</p>{/if}
 {#each transcription.citations as citation}<p><a href={citation.source_url} target="_blank" rel="noopener noreferrer">{citation.edition_label} · {citation.page}コマ · 原本画像を開く ↗</a></p>{/each}
 {/if}
 <details><summary>翻刻の原表記・注記・作成者</summary>
  {#if transcription.readings.length}<h3>読み・字ごとの音訓</h3><ul>{#each transcription.readings as reading}<li>{reading.label}{reading.character_position ? `（${reading.character_position}字目）` : ''}：{reading.original}</li>{/each}</ul>{/if}
  <dl>{#each transcription.fields as field}{#if field.value && !['前田本画像URL','黒川本画像URL','NDLリンク'].includes(field.label)}<dt>{field.label}</dt><dd>{field.value}</dd>{/if}{/each}</dl>
  <p>{transcription.credit}</p><p>{transcription.changes}</p>
  <p>{transcription.snapshot_date}取得。{#if !kwrs}原本画像の権利表示はPDMです。{/if}</p>
 </details>
 <p><a href={transcription.entry_url} target="_blank" rel="noopener noreferrer">{kwrs?'この巻の翻字本文':'公開元の項目'} ↗</a> · <a href={transcription.url} target="_blank" rel="noopener noreferrer">データの出典・凡例 ↗</a> · <a href={transcription.license.url} target="_blank" rel="noopener noreferrer">{transcription.license.label} ↗</a></p>
</section>
{/if}
<style>
 .public-transcription {margin:1rem 0;padding:1rem 0;border-block:1px solid var(--line,#d5ddda)}
 summary {cursor:pointer;padding:.6rem 0} dt {font-weight:600;margin-top:.5rem} dd {margin:.2rem 0 .7rem;white-space:pre-wrap;overflow-wrap:anywhere}
</style>
