<script lang="ts">
 import UniDic from './UniDic.svelte';
 import PublicTranscription from './PublicTranscription.svelte';
 import MachineExtraction from './MachineExtraction.svelte';
 import HeadwordIndex from './HeadwordIndex.svelte';
 import Transcription from './Transcription.svelte';
 import {onDestroy,tick} from 'svelte';
 import {createDictionaryClient,codePointOffset,lookupWindow,type Candidate,type TextMatch,type TextLookup} from '../../packages/dictionary-client/src/index';
 import {segmentReading,spacedReading} from './lib/segmentation';
 import {entrySchema,type Entry} from './lib/api';
 const client=createDictionaryClient({baseUrl:'/api/v1'});
 let text=$state('');let input:HTMLTextAreaElement;let dialog:HTMLDialogElement;
 let matches=$state<TextLookup|null>(null);let candidates=$state<Candidate[]>([]);
 const tooLong=$derived(Array.from(text).length>1024);
 const parts=$derived(segmentReading(text,matches?.matches));
 let selected=$state<Candidate|null>(null);let query=$state('');let error=$state('');let busy=$state(false);let truncated=$state(false);
 let controller:AbortController|undefined;let epoch=0;let previousFocus:HTMLElement|null=null;
 let entry=$state<Entry|null>(null);let entryBusy=$state(false);let entryError=$state('');
 let entryController:AbortController|undefined;let entryEpoch=0;
 function cancelEntry(){entryController?.abort();entryEpoch++;entryBusy=false;}
 function cancel(){controller?.abort();epoch++;busy=false;}
 onDestroy(()=>{cancel();cancelEntry()});
 function edited(){cancel();cancelEntry();matches=null;error='';candidates=[];dialog?.close();}
 function distinguish(candidate:Candidate){
  if(candidate.source_transcription?.dataset==='wlsp')
   return '分類語彙表 · '+candidate.source_transcription.citations[0].edition_label;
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
 function openWord(surface:string,match?:TextMatch){
  if(match && !match.truncated)return show(match.candidates,surface);
  return lookup('word',surface,match);
 }
 async function lookup(mode:'text'|'selection'|'word',word='',fallback?:TextMatch){
  const origin=document.activeElement as HTMLElement;
  cancel();const current=epoch;controller=new AbortController();const signal=controller.signal;error='';busy=true;
  try{
   if(mode==='text'){
    const value=await client.lookupText(text,{signal,maxCandidates:5});
    if(current===epoch)matches=value;
    return;
   }
   const start=input.selectionStart,end=input.selectionEnd;
   if(mode==='selection' && start===end){
    const chars=Array.from(text);
    let position=codePointOffset(text,start);
    if(position===chars.length){
     do { position--; } while(position>0 && /[\s\p{P}]/u.test(chars[position]));
    }
    const window=lookupWindow(text,position);
    const value=await client.lookupAt(window.q,window.position,{signal});
    if(current!==epoch)return;
    const part=parts.find(p=>p.start<=position && position<p.end);
    const sameRange=(c:Candidate)=>part?.start===c.start+window.start && part.end===c.end+window.start;
    const ranked=value.candidates.slice().sort((a,b)=>Number(sameRange(b))-Number(sameRange(a)));
    await show(ranked,ranked[0]?.surface??chars[position],value.truncated,origin);
   }else{
    const q=mode==='word'?word:text.slice(start,end);
    const value=await client.lookupWord(q,{signal,maxCandidates:20});
    if(current===epoch)await show(value.candidates,q,value.truncated,origin);
   }
  }catch(cause){
   if(signal.aborted||current!==epoch)return;
   if(fallback)await show(fallback.candidates,word,true,origin);
   else error=cause instanceof Error?cause.message:'辞書引きに失敗しました。';
  }
  finally{if(current===epoch)busy=false;}
 }
 async function show(values:Candidate[],surface:string,cut=false,origin=document.activeElement as HTMLElement){
  cancelEntry();entry=null;entryError='';previousFocus=origin;candidates=values;selected=values[0]??null;query=surface;truncated=cut;
  await tick();dialog.showModal();
  if(selected)void choose(selected);
 }
 function close(){cancelEntry();dialog.close();previousFocus?.focus();}
</script>
<section class="reader">
 <h1 class="small-title">翻刻を読む</h1>
 <p>貼り付けた文を語ごとに区切ります。語を押すと辞書を引けます。</p>
 <label for="transcription">翻刻テキスト（文章抽出は1,024文字まで）</label>
 <textarea id="transcription" bind:this={input} bind:value={text} oninput={edited} rows="5" placeholder="ここに翻刻テキストを貼り付けてください"></textarea>
 <div class="reader-actions" aria-busy={busy}>
  <button disabled={busy||!text.trim()||tooLong} onclick={()=>lookup('text')}>文章から辞書候補を抽出</button>
  <button class="secondary" disabled={busy||!text.trim()} onclick={()=>lookup('selection')}>選択語・カーソル位置を引く</button>
 </div>
 {#if tooLong}<p role="status">1,024文字を超えています。全文を辞書と照合するには、文章を短くしてください。語ごとの検索は使えます。</p>{/if}
 <p class="processing">貼り付けだけでは本文を送信しません。辞書には選択語かカーソル周辺の最大63文字を、文章抽出時は全文を送ります。<a href="/docs/privacy.html" target="_blank" rel="noopener noreferrer">送信と保存について</a></p>
 {#if busy}<p role="status">辞書を引いています…</p>{/if}
 {#if error}<p class="error" role="alert">{error} 入力内容はそのまま残っています。</p>{/if}
 <UniDic {text} {busy} {tooLong} lookup={word=>openWord(word)} />
 {#if text.trim()}
  <h2>分かち書き（推定）</h2>
  <div class="reader-text" aria-busy={busy}>{#each parts as part}{#if part.word}<button
    class="word" class:matched={!!part.match} disabled={busy}
    onclick={()=>openWord(part.text,part.match)}
   >{part.text}</button>{:else}<span>{part.text}</span>{/if}{/each}</div>
  <p class="reading-guide">
   {#if matches}実線の語は辞書に一致しました。点線の語も個別に引けます。{:else if !tooLong}文章から辞書候補を抽出すると、辞書の語形も使って区切りを見直します。{/if}
   区切りを変えて引くには、入力欄で範囲を選びます。
  </p>
  <details>
   <summary>空白区切りの本文を表示</summary>
   <textarea aria-label="空白区切りの本文" readonly rows="3" value={spacedReading(parts)} onfocus={event=>event.currentTarget.select()}></textarea>
  </details>
 {/if}
 {#if matches}
  {#if !matches.matches.length}<p>該当語がありません。表記を修正するか、<a href="/search">通常の辞書検索</a>をお試しください。</p>{/if}
  {#if matches.truncated}<p>候補が多いため一部を省略しました。語を押すと、その語の候補を追加で調べます。</p>{/if}
  <details><summary>重なりを含むすべての候補（{matches.matches.length}箇所）</summary><ul>{#each matches.matches as match}<li><button class="secondary" disabled={busy} onclick={()=>openWord(match.surface,match)}>{match.surface}（{match.start}–{match.end}）</button></li>{/each}</ul></details>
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
     {#if candidate.surface!==query}「{candidate.surface}」{/if}{candidate.headword} · {candidate.reading} · {candidate.part_of_speech??'品詞不明'}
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
      {#each sense.citations.filter((c,i,cs)=>cs.findIndex(v=>v.source_url===c.source_url)===i) as citation}<p><a href={citation.source_url} target="_blank" rel="noopener noreferrer">{citation.title} · {citation.edition_label}{#if entry.source_transcription?.dataset!=='kwrs'} · {citation.page}コマ{/if} ↗</a> · {citation.rights.label}</p>{/each}
    </li>{/each}</ol>
   {:else}
    {#if selected.source_transcription?.dataset==='wlsp'}
    <p>分類語彙表 · {selected.source_transcription.citations[0].edition_label}</p>
    <p>{selected.source_transcription.credit} · <a href={selected.source_transcription.license.url}>{selected.source_transcription.license.label}</a></p>
   {:else if selected.source_transcription}<p>公開翻刻。{selected.source_transcription.dataset==='kwrs'?selected.source_transcription.citations[0].edition_label:selected.source_transcription.note_status==='not_in_dataset'?'この項目の注文は公開データにありません。':''} <a href={selected.entry_url}>読み・出典を確認する</a></p>{/if}
   {#if selected.machine_extraction}<p>機械抽出・未校正・未審査。{!selected.senses.length && selected.machine_extraction.definition_status==='not_extracted'?'語義はまだ抽出できていません。':''} <a href={selected.entry_url}>原文・読み・出典を確認する</a></p>{/if}
   {#if selected.headword_index}<p>見出し索引。<a href={selected.entry_url}>原典・出典を確認する</a></p>{/if}
   {#each selected.senses as sense}<p>{sense.review_status==='source_transcription'?'原辞書の注文（公開翻刻）':sense.definition_kind==='original'?'原辞書の語義（現代語説明は未作成）':'現代語の説明（AI説明案・未校正・未審査）'}</p><p class="modern-definition">{sense.definition}</p><p class="processing">{sense.review_status==='source_transcription'?'出典の公開翻刻を収録':sense.review_status==='human_verified'?'確認済み':'未審査・暫定公開'}</p>{#each sense.citations as citation}<p><a href={citation.source_url} target="_blank" rel="noopener noreferrer">{citation.title} · {citation.edition_label??''}{#if selected.source_transcription?.dataset!=='kwrs'} · {citation.page}コマ{/if} ↗</a> · {citation.rights.label}</p>{/each}{/each}
   {/if}
   {#if entryBusy}<p role="status">全語義を読み込んでいます…</p>{/if}
   {#if entryError}<p role="alert">{entryError}</p><button class="secondary" onclick={()=>selected&&choose(selected)}>再試行</button>{/if}
   <a href={selected.entry_url} onclick={close}>全語義・原文・出典を見る →</a>
  {/if}
  {#if truncated}<p>候補の一部を表示しています。</p>{/if}
 {/if}
</dialog>
