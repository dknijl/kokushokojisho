import {createDictionaryClient,codePointOffset,lookupWindow,safeLink,type Candidate} from '../../dictionary-client/src/index';
function element<K extends keyof HTMLElementTagNameMap>(tag:K,text=''){const node=document.createElement(tag);node.textContent=text;return node;}
/** Count offsets in the same ordered text nodes used to form the request. */
function domOffset(root:Element,node:Node,offset:number){
 if(node.nodeType!==Node.TEXT_NODE){const range=document.createRange();range.setStart(root,0);range.setEnd(node,offset);return codePointOffset(root.textContent??'',range.toString().length);}
 const walker=document.createTreeWalker(root,NodeFilter.SHOW_TEXT);let prefix='';let current:Node|null;
 while((current=walker.nextNode())){if(current===node)return codePointOffset(prefix+(current.textContent??''),prefix.length+offset);prefix+=current.textContent??'';}
 throw new RangeError('Selection outside target');
}
export class KokushoDictionary extends HTMLElement {
 static observedAttributes=['target','api-base','mode'];
 private dispose?:()=>void;private pending?:AbortController;private generation=0;
 private root=this.attachShadow({mode:'open'});private dialog=element('dialog');private content=element('div');private status=element('p');private trigger=element('button','選択語・カーソル位置を辞書で引く');
 private returnFocus:HTMLElement|null=null;
 constructor(){
  super();const style=element('style',`:host{display:block;font:16px/1.7 system-ui;color:#223c3f}button,a{font:inherit}button{cursor:pointer;padding:.4em .8em;margin:.25em;border:1px solid #9a978a;border-radius:.3em;background:#fffdf7;color:inherit}button:focus-visible,a:focus-visible{outline:3px solid #886245}dialog{color:inherit;background:#fffdf7;box-sizing:border-box;border:1px solid #8f8979;border-radius:.7em;max-width:min(38rem,calc(100vw - 2rem));max-height:80vh;overflow:auto;padding:1.2em;writing-mode:horizontal-tb}dialog::backdrop{background:#18272988}h2{font-size:1.3em}a{color:#526539}p{overflow-wrap:anywhere}.close{float:right}`);
  this.dialog.setAttribute('aria-label','辞書の語義');this.status.setAttribute('role','status');
  const close=element('button','閉じる');close.className='close';close.onclick=()=>this.close();this.dialog.addEventListener('cancel',(event)=>{event.preventDefault();this.close()});
  this.dialog.append(close,this.content);this.root.append(style,this.trigger,this.status,this.dialog);
 }
 connectedCallback(){this.connectTarget();}
 attributeChangedCallback(){if(this.isConnected)this.connectTarget();}
 disconnectedCallback(){this.dispose?.();this.pending?.abort();this.generation++;this.dialog.close();}
 private close(){this.dialog.close();this.returnFocus?.focus();}
 private connectTarget(){
  this.dispose?.();this.pending?.abort();this.generation++;
  const selector=this.getAttribute('target');const base=this.getAttribute('api-base');let target:Element|null=null;
  try{target=selector?document.querySelector(selector):null;}catch{this.status.textContent='対象の指定を確認してください。';return;}
  if(!target||!base){this.status.textContent='辞書の対象とAPIのURLを指定してください。';return;}
  const selectedTarget=target;const client=createDictionaryClient({baseUrl:base});
  const mode=(this.getAttribute('mode')??'selection click').split(/\s+/);
  this.status.textContent='選択した語、またはクリック位置の前後最大63文字を辞書サーバーへ送ります。Alt+Enterでも検索できます。';
  const cancel=()=>{this.pending?.abort();this.generation++;};
  const lookup=async(event?:MouseEvent)=>{
   cancel();const current=this.generation;this.pending=new AbortController();const signal=this.pending.signal;
   try{
    let q='',position:number|undefined;
    if(selectedTarget instanceof HTMLTextAreaElement||selectedTarget instanceof HTMLInputElement){
     const start=selectedTarget.selectionStart,end=selectedTarget.selectionEnd;if(start===null||end===null)return;
     if(start!==end)q=selectedTarget.value.slice(start,end);
     else{const window=lookupWindow(selectedTarget.value,codePointOffset(selectedTarget.value,start));q=window.q;position=window.position;}
    }else{
     const selection=window.getSelection();
     if(selection&&!selection.isCollapsed&&selection.anchorNode&&selection.focusNode&&selectedTarget.contains(selection.anchorNode)&&selectedTarget.contains(selection.focusNode)){q=selection.toString();}
     else{
      let node:Node|null=null,offset=0;
      if(event&&mode.includes('click')){
       const doc=document as Document&{caretPositionFromPoint?:(x:number,y:number)=>{offsetNode:Node;offset:number}|null;caretRangeFromPoint?:(x:number,y:number)=>Range|null};
       const caret=doc.caretPositionFromPoint?.(event.clientX,event.clientY);const range=caret?null:doc.caretRangeFromPoint?.(event.clientX,event.clientY);
       node=caret?.offsetNode??range?.startContainer??null;offset=caret?.offset??range?.startOffset??0;
      }else if(selection?.focusNode){node=selection.focusNode;offset=selection.focusOffset;}
      if(!node||!selectedTarget.contains(node)){this.status.textContent='対象の文章で語を選択してください。';return;}
      const text=selectedTarget.textContent??'';const at=domOffset(selectedTarget,node,offset);const window=lookupWindow(text,Math.min(at,Array.from(text).length-1));q=window.q;position=window.position;
     }
    }
    if(!q)return;this.status.textContent='辞書を引いています…';
    const response=position===undefined?await client.lookupWord(q,{signal}):await client.lookupAt(q,position,{signal});
    if(current!==this.generation||!this.isConnected)return;
    this.render(response.candidates,base,response.truncated);this.status.textContent=response.candidates.length?'候補を表示しました。':'該当語がありません。';
   }catch(error){if(!signal.aborted&&current===this.generation)this.status.textContent=error instanceof Error?error.message:'辞書を読み込めませんでした。';}
  };
  const pointer=(e:Event)=>{if(selectedTarget instanceof HTMLTextAreaElement||selectedTarget instanceof HTMLInputElement)return;if(mode.includes('click')||(mode.includes('selection')&&!window.getSelection()?.isCollapsed))void lookup(e as MouseEvent);};
  const key=(e:Event)=>{const event=e as KeyboardEvent;if(event.altKey&&event.key==='Enter'){event.preventDefault();void lookup();}};
  this.trigger.onclick=()=>void lookup();
  selectedTarget.addEventListener('pointerup',pointer);selectedTarget.addEventListener('keydown',key);selectedTarget.addEventListener('input',cancel);
  this.dispose=()=>{selectedTarget.removeEventListener('pointerup',pointer);selectedTarget.removeEventListener('keydown',key);selectedTarget.removeEventListener('input',cancel);};
 }
 private render(candidates:Candidate[],base:string,truncated:boolean){
  this.returnFocus=(this.root.activeElement??document.activeElement) as HTMLElement;this.content.replaceChildren(element('h2','辞書の候補'));
  if(!candidates.length){this.content.append(element('p','該当語がありません。表記を直すか、選択範囲を変更してください。'));}
  const body=element('section');const list=element('div');
  const choose=(candidate:Candidate)=>{
   body.replaceChildren(element('h3',candidate.headword),element('p',`${candidate.reading??''} · ${candidate.part_of_speech??''} ${candidate.conjugation??''}`));
   if(candidate.machine_extraction){
    body.append(element('p','機械抽出・未校正・未審査'));
    if(!candidate.senses.length&&candidate.machine_extraction.definition_status==='not_extracted')body.append(element('p','語義はまだ抽出できていません。原文・読み・出典を確認できます。'));
    for(const citation of candidate.machine_extraction.citations){
     const link=element('a',`${citation.title} · ${citation.page}コマ · 原本画像`);link.href=safeLink(citation.source_url,base);link.target='_blank';link.rel='noopener noreferrer';
     const license=element('a',citation.rights.label);license.href=safeLink(citation.rights.url,base);license.target='_blank';license.rel='noopener noreferrer';body.append(element('p'),link,element('span',' · '),license);
    }
   }
   if(candidate.source_transcription){
    const source=candidate.source_transcription;
    body.append(element('p',source.dataset==='wlsp'?'意味分類':source.dataset==='kwrs'?'国語研翻字本文':source.note_status==='not_in_dataset'?'公開翻刻。この項目の注文は公開データにありません。':'原辞書の公開翻刻'),element('p',`${source.title} · ${source.entry_id}`));
    for(const citation of source.citations){const link=element('a',source.dataset==='wlsp'?`${citation.edition_label} · 配布ファイル`:source.dataset==='kwrs'?`${citation.edition_label} · 翻字本文`:`${citation.edition_label} · ${citation.page}コマ · 原本画像`);link.href=safeLink(citation.source_url,base);link.target='_blank';link.rel='noopener noreferrer';body.append(element('p'),link);}
    const credit=element('a',source.credit);credit.href=safeLink(source.url,base);credit.target='_blank';credit.rel='noopener noreferrer';
    const license=element('a',source.license.label);license.href=safeLink(source.license.url,base);license.target='_blank';license.rel='noopener noreferrer';
    body.append(element('p',source.changes),credit,element('p'),license);
   }
   if(candidate.headword_index){
    const index=candidate.headword_index;
    body.append(element('p',index.definition_status==='unlinked'?'見出し索引・語義未照合。原典の記述を確認してください。':'国語研の見出し索引と未校正OCRを照合'),element('p',index.entry_id));
    for(const citation of index.citations){const link=element('a',`${citation.title} · ${citation.page}コマ · 原本画像`);link.href=safeLink(citation.source_url,base);link.target='_blank';link.rel='noopener noreferrer';body.append(link);}
    const credit=element('a',index.credit);credit.href=safeLink(index.url,base);credit.target='_blank';credit.rel='noopener noreferrer';
    const license=element('a',index.license.label);license.href=safeLink(index.license.url,base);license.target='_blank';license.rel='noopener noreferrer';
    body.append(element('p',index.changes),credit,element('p'),license);
   }
   for(const sense of candidate.senses){
    const transcribed=sense.review_status==='source_transcription';
    body.append(element('p',transcribed?'原辞書の注文（公開翻刻）':sense.definition_kind==='original'?'原辞書の語義（現代語説明は未作成）':'現代語の説明（AI説明案・未校正・未審査）'),element('p',sense.definition||'現代語の説明は未作成です。詳細の原辞書をご覧ください。'),element('p',transcribed?'出典の翻刻データを収録':sense.review_status==='human_verified'?'確認済み':'未審査・暫定公開'));
    for(const citation of sense.citations){
     const link=element('a',`${citation.title} ${citation.edition_label??''} ${candidate.source_transcription?.dataset==='kwrs'?'翻字本文':citation.page+'コマ'} · ${citation.rights.label}`);link.href=safeLink(citation.source_url,base);link.target='_blank';link.rel='noopener noreferrer';body.append(link);
     if(citation.attribution){
      const credit=element('a',citation.attribution.credit);credit.href=safeLink(citation.attribution.url,base);credit.target='_blank';credit.rel='noopener noreferrer';
      const license=element('a',citation.rights.label);license.href=safeLink(citation.rights.url,base);license.target='_blank';license.rel='noopener noreferrer';
      body.append(element('p',citation.attribution.changes),credit,element('p'),license);
     }
    }
   }
   const link=element('a','全語義・原文・出典を見る');link.href=safeLink(candidate.entry_url,base);link.target='_blank';link.rel='noopener noreferrer';body.append(element('p'),link);
  };
  for(const candidate of candidates){const button=element('button',`${candidate.headword} · ${candidate.reading??''}`);button.onclick=()=>choose(candidate);list.append(button);}
  this.content.append(list,body);if(candidates.length)choose(candidates[0]);if(truncated)this.content.append(element('p','候補の一部を表示しています。選択範囲を絞ってください。'));
  if(!this.dialog.open)this.dialog.showModal();
 }
}
if(!customElements.get('kokusho-dictionary'))customElements.define('kokusho-dictionary',KokushoDictionary);
