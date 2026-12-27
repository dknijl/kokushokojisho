<script lang="ts">
 import type {Entry} from './lib/api';
 import Highlight from './Highlight.svelte';
 let {extraction,hasSenses=false}:{extraction:NonNullable<Entry['machine_extraction']>;hasSenses?:boolean}=$props();
 const labels:Record<string,string>={headword:'見出し語',reading:'読み',historical_reading:'歴史的仮名遣い',definition:'原辞書の語義',part_of_speech:'品詞',variants:'異表記',onyomi:'音読み・字音',kunyomi:'訓読み・和訓',examples:'用例',citations:'引用文献',category:'分類',annotations:'注記',printed_context:'原文の用例・注記'};
</script>
<section class="machine-extraction" aria-label="原文から抽出した情報">
 <p class="processing">{extraction.engine==='editorial-registration'?'原文照合済み・暫定登録':'機械抽出・未校正・未審査'}</p>
 {#if extraction.engine==='editorial-registration' && extraction.editorial_receipt.indexed_reference}
  {@const reference=extraction.editorial_receipt.indexed_reference}
  <p>参照先 <a href={'/entries/'+reference.index_id}>{reference.word}{reference.part_of_speech ? '（'+reference.part_of_speech+'）' : ''}</a></p>
 {/if}
 {#if extraction.image_correction?.targets && extraction.image_correction.targets.length>1}
  <p>原画像に合わせて旧OCRの項目を分けました。</p>
  <ul>{#each extraction.image_correction.targets as target}
   <li><a href={'/entries/'+target.id}>{target.headword}（{target.reading}）{target.part_of_speech ?? ''}</a></li>
  {/each}</ul>
 {/if}
 {#if extraction.image_reference}
  <p>原画像からのAI補正翻刻 · {extraction.image_reference.category}</p>
  {#if extraction.image_reference.deferred_field}
   <p>原画像の{{reading:'読み',annotations:'異体字の注記',side_note:'左の割注'}[extraction.image_reference.deferred_field]}は判読保留のため、翻刻と検索対象から除いています。</p>
  {/if}
 {:else if extraction.print_reference}
  <p>原画像の段組に合わせてOCRの読み順を復元しました。AIによる画像照合済み・未校正です。</p>
 {/if}
 {#if !hasSenses && extraction.definition_status==='not_extracted'}<p>語義はまだ抽出できていません。原文・読み・出典を確認できます。</p>{/if}
 <details><summary>読み・語義・注記の原表記と出典</summary>
  {#if extraction.engine==='editorial-registration'}
   {#if extraction.editorial_receipt.image_note}<p>{extraction.editorial_receipt.image_note}</p>{/if}
   {#each extraction.editorial_receipt.scan_transcription_heading ?? [] as cite}
    <p><a href={cite.source_url} target="_blank" rel="noopener noreferrer">{cite.quote} · {cite.page}コマ ↗</a></p>
   {/each}
   {#each extraction.editorial_receipt.reference_target_heading ?? [] as cite}
    <p>参照先の原本見出し <a href={cite.source_url} target="_blank" rel="noopener noreferrer">{cite.quote} · {cite.page}コマ ↗</a></p>
   {/each}
  {/if}
  <dl>{#each extraction.fields as field}{#if field.values.length}
   <dt>{labels[field.name]}</dt>
   {#each field.values as value}<dd><Highlight text={value.text} positions={value.highlights} />
    <ul>{#each value.citations as cite}<li>
     <a href={cite.source_url} target="_blank" rel="noopener noreferrer">{cite.title} · {cite.edition_label} · {cite.page}コマ ↗</a>
     {#if cite.span_start!==undefined}
      <small>{cite.ocr_ranges ? '復元後の文字位置' : '原文の文字位置'} {cite.span_start}–{cite.span_end}</small>
     {/if}
     {#if cite.ocr_ranges?.length}
      <small>元のOCR {cite.ocr_ranges.map(r => r.char_start + '–' + r.char_end).join('、')}</small>
     {/if}
    </li>{/each}</ul>
   </dd>{/each}
  {/if}{/each}</dl>
 </details>
 <details><summary>{extraction.engine==='editorial-registration'?'登録した原文':extraction.image_reference?.deferred_field?'判読できた部分（AI補正翻刻・未校正）':extraction.image_reference?'項目全体の原文（AI補正翻刻・未校正）':'項目全体の原文（未校正OCR）'}</summary><blockquote><Highlight text={extraction.raw_text} positions={extraction.raw_highlights} /></blockquote></details>
 {#each extraction.citations as cite}<p><a href={cite.source_url} target="_blank" rel="noopener noreferrer">原本画像 · {cite.page}コマ ↗</a> · <a href={cite.rights.url} target="_blank" rel="noopener noreferrer">{cite.rights.label}</a></p>{/each}
</section>
<style>
 .machine-extraction{margin:1rem 0;padding:1rem 0;border-block:1px solid var(--line,#d5ddda)}
 summary{padding:.6rem 0;cursor:pointer}dt{font-weight:600;margin-top:.75rem}dd{margin:.3rem 0;white-space:pre-wrap;overflow-wrap:anywhere}
 dd ul{font-size:.85rem;margin:.3rem 0 .8rem;padding-left:1.2rem}blockquote{margin:1rem 0;white-space:pre-wrap;overflow-wrap:anywhere}
</style>
