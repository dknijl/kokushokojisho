<script lang="ts">
 import type { Entry } from './lib/api';
 let { transcription, compact = false }: {transcription: NonNullable<Entry['transcription']>; compact?: boolean} = $props();
</script>
<section class="transcription" aria-label="KRM翻刻データ">
 <p><span class="tag">KRM翻刻</span> {transcription.version} · <strong>{transcription.entry_id}</strong> · {transcription.volume} · {transcription.radical}部</p>
 {#if transcription.readings.length}<h2>和訓</h2>
  <ul>{#each transcription.readings as reading}<li><strong>{reading.wakun_form}</strong> — {reading.wakun_elements}</li>{/each}</ul>
 {/if}
 <details open={!compact}><summary>注記・校訂情報</summary>
  <dl>{#each transcription.notes as note}{#if note.definition_elements || note.remarks}
   <dt>{note.definition_type_name || '注記'} <small>({note.definition_seq_id})</small></dt>
   <dd>{note.definition_elements}{#if note.remarks}<p>編者注：{note.remarks}</p>{/if}</dd>
  {/if}{/each}</dl>
 </details>
 <p class="processing">{transcription.credit}</p>
 <p class="processing">{transcription.changes}</p>
 <div class="citation-links"><a href={transcription.url} target="_blank" rel="noopener noreferrer">KRM {transcription.version} ↗</a><a href={transcription.license.url} target="_blank" rel="noopener noreferrer">{transcription.license.label} ↗</a></div>
</section>
<style>
 .transcription { margin: 1.5rem 0; border-block: 1px solid var(--line, #d5ddda); padding: 1rem 0; }
 h2 { font-size: 1.1rem; margin-bottom: .5rem; }
 ul { padding-left: 1.5rem; }
 dt { margin-top: .7rem; font-weight: 600; }
 dd { margin: .3rem 0 .7rem 1rem; overflow-wrap: anywhere; }
 dd p { font-size: .9em; }
 small { font-weight: normal; }
 summary { cursor: pointer; padding: .6rem 0; }
</style>
