<script lang="ts">
 import PublicTranscription from './PublicTranscription.svelte';
 import MachineExtraction from './MachineExtraction.svelte';
 import HeadwordIndex from './HeadwordIndex.svelte';
 import Transcription from './Transcription.svelte';
 import {onDestroy,tick} from 'svelte';
 import {createDictionaryClient,codePointOffset,lookupWindow,type Candidate,type TextLookup} from '../../packages/dictionary-client/src/index';
 import {entrySchema,type Entry} from './lib/api';
 const client=createDictionaryClient({baseUrl:'/api/v1'});
 let text=$state('');let input:HTMLTextAreaElement;let dialog:HTMLDialogElement;
 let matches=$state<TextLookup|null>(null);let candidates=$state<Candidate[]>([]);
 let selected=$state<Candidate|null>(null);let query=$state('');let error=$state('');let busy=$state(false);let truncated=$state(false);
 let controller:AbortController|undefined;let epoch=0;let previousFocus:HTMLElement|null=null;
 let entry=$state<Entry|null>(null);let entryBusy=$state(false);let entryError=$state('');
 let entryController:AbortController|undefined;let entryEpoch=0;
 function cancelEntry(){entryController?.abort();entryEpoch++;entryBusy=false;}
 function cancel(){controller?.abort();epoch++;busy=false;}
 onDestroy(()=>{cancel();cancelEntry()});
 function edited(){cancel();cancelEntry();matches=null;error='';candidates=[];dialog?.close();}
 function distinguish(candidate:Candidate){
  const duplicate=candidates.some(other=>other.entry_id!==candidate.entry_id &&
   other.headword===candidate.headword && other.reading===candidate.reading &&
   other.part_of_speech===candidate.part_of_speech);
  if(!duplicate)return '';
  const sense=candidate.senses[0];
  if(!sense)return candidate.headword_index?.entry_id??candidate.source_transcription?.title??'語義未収録';
  const label=sense.definition_kind==='modern'?'AI案・未校正':'原文';
  const chars=Array.from(sense.definition);
  return label+'　'+chars.slice(0,24).join('')+(chars.length>24?'…':'');
 }
 async function choose(candidate:Candidate){
  cancelEntry();selected=candidate;entry=null;entryError='';entryBusy=true;
  const current=entryEpoch;entryController=new AbortController();const signal=entryController.signal;
  try{
   const value=entrySchema.parse(await client.getEntry(candidate.entry_id,{signal}));
   if(value.id!==candidate.entry_id)throw new Error('語義の識別情報が一致しません。');
   if(current===entryEpoch)entry=value;
  }catch(cause){if(!signal.aborted&&current===entryEpoch)entryError='全語義を読み込めませんでした。再試行できます。';}
  finally{if(current===entryEpoch)entryBusy=false;}
 }
 async function lookup(whole=false){
  const origin=document.activeElement as HTMLElement;
  cancel();const current=epoch;controller=new AbortController();const signal=controller.signal;error='';busy=true;
  try{
   if(whole){const value=await client.lookupText(text,{signal,maxCandidates:5});if(current===epoch)matches=value;}
   else {
    const start=input.selectionStart,end=input.selectionEnd;
    if(start===end){const position=codePointOffset(text,start);const window=lookupWindow(text,position);const value=await client.lookupAt(window.q,window.position,{signal});if(current===epoch)await show(value.candidates,value.query,value.truncated,origin);}
    else{const q=text.slice(start,end);const value=await client.lookupWord(q,{signal});if(current===epoch)await show(value.candidates,q,value.truncated,origin);}
   }
  }catch(cause){if(!signal.aborted)error=cause instanceof Error?cause.message:'辞書引きに失敗しました。';}
  finally{if(current===epoch)busy=false;}
 }
 async function show(values:Candidate[],surface:string,cut=false,origin=document.activeElement as HTMLElement){
  cancelEntry();entry=null;entryError='';previousFocus=origin;candidates=values;selected=values[0]??null;query=surface;truncated=cut;
  await tick();dialog.showModal();
  if(selected)void choose(selected);
 }
 function close(){cancelEntry();dialog.close();previousFocus?.focus();}
 function visibleSpans(){
  if(!matches)return [];
  const chars=Array.from(text);const parts:{text:string;match?:TextLookup['matches'][number]}[]=[];let cursor=0;
  for(const match of matches.matches){if(match.start<cursor)continue;if(match.start>cursor)parts.push({text:chars.slice(cursor,match.start).join('')});parts.push({text:match.surface,match});cursor=match.end;}
  if(cursor<chars.length)parts.push({text:chars.slice(cursor).join('')});return parts;
 }
</script>
<section class="reader">
 <h1 class="small-title">翻刻を読む</h1>
 <p>翻刻を貼り付け、語を選択して辞書を引けます。選択しない場合はカーソル位置を含む語を探します。</p>
 <label for="transcription">翻刻テキスト（文章抽出は1,024文字まで）</label>
 <textarea id="transcription" bind:this={input} bind:value={text} oninput={edited} rows="8" placeholder="ここに翻刻テキストを貼り付けてください"></textarea>
 <div class="reader-actions"><button disabled={busy||!text} onclick={()=>lookup()}>選択語・カーソル位置を引く</button><button class="secondary" disabled={busy||!text} onclick={()=>lookup(true)}>文章から辞書候補を抽出</button></div>
 <p class="processing">辞書引きでは選択語、またはカーソルの前後最大63文字をこのサーバーへ送ります。文章抽出はボタンを押した時だけ全文を送ります。本文の保存・外部AIへの送信はしません。</p>
 {#if busy}<p role="status">辞書を引いています…</p>{/if}
 {#if error}<p class="error" role="alert">{error} 入力内容はそのまま残っています。</p>{/if}
 {#if matches}
  <h2>辞書に登録された語の候補</h2>
  <p>下線の語を押すと語義候補を表示します。長い語を優先して表示していますが、文脈に合う意味の自動判定ではありません。</p>
  <div class="reader-text">{#each visibleSpans() as part}{#if part.match}<button class="word" onclick={()=>show(part.match!.candidates,part.text,part.match!.truncated)}>{part.text}</button>{:else}{part.text}{/if}{/each}</div>
  {#if !matches.matches.length}<p>該当語がありません。表記を修正するか、<a href="/search">通常の辞書検索</a>をお試しください。</p>{/if}
  {#if matches.truncated}<p>候補の上限に達しました。文章を短くして再度お試しください。</p>{/if}
  <details><summary>重なりを含むすべての候補（{matches.matches.length}箇所）</summary><ul>{#each matches.matches as match}<li><button class="secondary" onclick={()=>show(match.candidates,match.surface,match.truncated)}>{match.surface}（{match.start}–{match.end}）</button></li>{/each}</ul></details>
 {/if}
</section>
<dialog bind:this={dialog} class="dictionary-popup" oncancel={(event)=>{event.preventDefault();close()}} aria-labelledby="lookup-title">
 <button class="close-dialog secondary" onclick={close}>閉じる</button><h2 id="lookup-title">「{query}」の辞書候補</h2>
 {#if !candidates.length}<p>該当語がありません。語を選び直すか、表記を修正してください。</p><a href={`/search?q=${encodeURIComponent(query)}&mode=literal`} onclick={close}>全文から探す</a>
 {:else}
  <div class="candidate-list" aria-label="語義の候補">
   {#each candidates as candidate}
    {@const hint=distinguish(candidate)}
    <button class="secondary" aria-pressed={selected===candidate} onclick={()=>choose(candidate)}>
     {candidate.headword} · {candidate.reading} · {candidate.part_of_speech??'品詞不明'}
     {#if hint}<small>{hint}</small>{/if}
    </button>
   {/each}
  </div>
  {#if selected}<h3>{selected.headword}</h3><p>{selected.reading} · {selected.part_of_speech} {selected.conjugation??''}</p>
   {#if entry}
    {#if entry.source_transcription}<PublicTranscription transcription={entry.source_transcription} />{/if}
    {#if entry.machine_extraction}<MachineExtraction extraction={entry.machine_extraction} hasSenses={entry.senses.length>0} />{/if}
    {#if entry.headword_index}<HeadwordIndex index={entry.headword_index} machine={entry.machine_extraction} />{/if}
    {#if entry.transcription}<Transcription transcription={entry.transcription} compact />{/if}
    {#if entry.senses.some(s=>s.modernization_status==='ai_draft')}<p class="processing">AI説明案・未校正・未審査。原辞書の一部の語義を説明しています。文脈に合う意味を選んでください。</p>{/if}
    <ol class="reader-senses">{#each entry.senses as sense}<li>
     <p>{sense.extraction_status==='structured_import'?(entry.transcription?'原辞書の注文（KRM翻刻）':'原辞書の注文（公開翻刻）'):sense.definition_modern?'現代語の説明':'原辞書の語義（現代語説明は未作成）'}</p>
     <p class="modern-definition">{sense.definition_modern||sense.definition_original}</p>
     {#if !sense.definition_modern && sense.extraction_status !== 'structured_import'}<p class="processing">{sense.review_status==='human_verified'?'確認済み':'未校正・未審査・暫定公開'}</p>{/if}
     <details><summary>原辞書の根拠</summary><blockquote>{sense.definition_original}</blockquote></details>
      {#each sense.citations.filter((c,i,cs)=>cs.findIndex(v=>v.source_url===c.source_url)===i) as citation}<p><a href={citation.source_url} target="_blank" rel="noopener noreferrer">{citation.title} · {citation.edition_label} · {citation.page}コマ ↗</a> · {citation.rights.label}</p>{/each}
    </li>{/each}</ol>
   {:else}
   {#if selected.source_transcription}<p>公開翻刻。{selected.source_transcription.note_status==='not_in_dataset'?'この項目の注文は公開データにありません。':''} <a href={selected.entry_url}>読み・出典を確認する</a></p>{/if}
   {#if selected.machine_extraction}<p>機械抽出・未校正・未審査。{!selected.senses.length && selected.machine_extraction.definition_status==='not_extracted'?'語義はまだ抽出できていません。':''} <a href={selected.entry_url}>原文・読み・出典を確認する</a></p>{/if}
   {#if selected.headword_index}<p>見出し索引。<a href={selected.entry_url}>原典・出典を確認する</a></p>{/if}
   {#each selected.senses as sense}<p>{sense.review_status==='source_transcription'?'原辞書の注文（公開翻刻）':sense.definition_kind==='original'?'原辞書の語義（現代語説明は未作成）':'現代語の説明（AI説明案・未校正・未審査）'}</p><p class="modern-definition">{sense.definition}</p><p class="processing">{sense.review_status==='source_transcription'?'出典の公開翻刻を収録':sense.review_status==='human_verified'?'確認済み':'未審査・暫定公開'}</p>{#each sense.citations as citation}<p><a href={citation.source_url} target="_blank" rel="noopener noreferrer">{citation.title} · {citation.edition_label??''} · {citation.page}コマ ↗</a> · {citation.rights.label}</p>{/each}{/each}
   {/if}
   {#if entryBusy}<p role="status">全語義を読み込んでいます…</p>{/if}
   {#if entryError}<p role="alert">{entryError}</p><button class="secondary" onclick={()=>selected&&choose(selected)}>再試行</button>{/if}
   <a href={selected.entry_url} onclick={close}>全語義・原文・出典を見る →</a>
  {/if}
  {#if truncated}<p>候補の一部を表示しています。範囲を絞って検索してください。</p>{/if}
 {/if}
</dialog>
