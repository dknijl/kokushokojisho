/** Public v1 client. Text is kept in memory only; no telemetry or persistence. */
export interface Citation { title: string; edition_label?: string; page: number; source_url: string; rights: {label:string;url:string}; quote?:string; attribution?:{credit:string;changes:string;url:string} }
export interface HeadwordIndex {entry_id:string;version:string;definition_status:'linked_ocr'|'unlinked';credit:string;changes:string;url:string;license:{label:string;url:string};citations:Citation[]}
export interface SourceTranscription {entry_id:string;dataset:'jiruisho'|'bunmei'|'kwrs'|'wlsp';classification_code?:string;derived_headword?:boolean;title:string;version:string;note_status:'present'|'not_in_dataset';credit:string;changes:string;url:string;entry_url:string;license:{label:string;url:string};citations:Citation[]}
export interface MachineExtraction {definition_status:'extracted'|'not_extracted';review_status:'provisional';citations:Citation[]}
export interface SearchRow {
 id:string; headword:string; summary:string; ndl_page_url?:string|null;
}
export interface Candidate {
 ndl_page_url?:string|null;
 machine_extraction?:MachineExtraction|null;
 source_transcription?:SourceTranscription|null;
 headword_index?:HeadwordIndex|null;
 entry_id:string; surface:string; start:number; end:number; headword:string; reading:string|null;
 part_of_speech:string|null;form_type:string;conjugation:string|null;match_type:string;
 senses:{sense_id:string;definition:string;definition_kind?:"original"|"modern";review_status:string;citations:Citation[]}[];
 has_more_senses:boolean;entry_url:string;
}
export interface Lookup {api_version:"1";dataset_version:string;query:string;offset_unit:"unicode_codepoint";candidates:Candidate[];truncated:boolean}
export interface TextMatch {start:number;end:number;surface:string;candidates:Candidate[];truncated:boolean}
export interface TextLookup extends Omit<Lookup,"candidates"> {matches:TextMatch[]}
export interface BatchItem {key:string;q:string;position?:number}
export interface BatchLookup {api_version:"1";dataset_version:string;results:{key:string;candidates:Candidate[];truncated:boolean}[]}
export interface Options {signal?:AbortSignal;maxCandidates?:number}
export class DictionaryError extends Error {
 constructor(public kind:"network"|"timeout"|"rate_limit"|"input"|"server"|"contract",message:string,public retryAfter:number|null=null){super(message)}
}
export function codePointOffset(text:string,utf16:number):number {
 if(!Number.isInteger(utf16)||utf16<0||utf16>text.length) throw new RangeError("Offset outside text");
 if(utf16>0&&utf16<text.length&&/[\uD800-\uDBFF]/.test(text[utf16-1])&&/[\uDC00-\uDFFF]/.test(text[utf16])) throw new RangeError("Offset splits surrogate pair");
 return Array.from(text.slice(0,utf16)).length;
}
export function utf16Offset(text:string,position:number):number {
 const chars=Array.from(text);
 if(!Number.isInteger(position)||position<0||position>chars.length) throw new RangeError("Offset outside text");
 return chars.slice(0,position).join("").length;
}
export function lookupWindow(text:string,position:number){
 const chars=Array.from(text);
 if(!Number.isInteger(position)||position<0||position>=chars.length) throw new RangeError("Position outside text");
 const start=Math.max(0,position-31);
 return {q:chars.slice(start,position+32).join(""),position:position-start,start};
}
export function safeLink(value:string,base:string):string {
 const url=new URL(value,base);
 if(!["http:","https:"].includes(url.protocol)||url.username||url.password) throw new DictionaryError("contract","Invalid link");
 return url.href;
}
function object(value:unknown):value is Record<string,unknown>{return !!value&&typeof value==="object"&&!Array.isArray(value)}
function validIndex(value:unknown):value is HeadwordIndex {
 return object(value)&&typeof value.entry_id==='string'&&typeof value.credit==='string'&&typeof value.changes==='string'&&typeof value.url==='string'&&/^https:\/\//.test(value.url)&&['linked_ocr','unlinked'].includes(value.definition_status as string)&&object(value.license)&&typeof value.license.label==='string'&&typeof value.license.url==='string'&&Array.isArray(value.citations)&&value.citations.length>0&&value.citations.every(c=>object(c)&&typeof c.source_url==='string'&&typeof c.title==='string'&&Number.isInteger(c.page));
}
function validTranscription(value:unknown):value is SourceTranscription {
 return object(value)&&typeof value.entry_id==='string'&&typeof value.title==='string'&&typeof value.credit==='string'&&typeof value.changes==='string'&&typeof value.url==='string'&&typeof value.entry_url==='string'&&['jiruisho','bunmei','kwrs','wlsp'].includes(value.dataset as string)&&['present','not_in_dataset'].includes(value.note_status as string)&&object(value.license)&&typeof value.license.label==='string'&&typeof value.license.url==='string'&&Array.isArray(value.citations)&&value.citations.length>0&&value.citations.every(c=>object(c)&&typeof c.title==='string'&&typeof c.edition_label==='string'&&typeof c.source_url==='string'&&Number.isInteger(c.page));
}
function validNdlPage(value:unknown):boolean {
 return value==null || (typeof value==='string' && /^https:\/\/dl\.ndl\.go\.jp\/pid\/[1-9]\d*\/1\/[1-9]\d*$/.test(value));
}
function validCandidate(value:unknown):value is Candidate{
 if(!object(value)||typeof value.entry_id!=="string"||typeof value.surface!=="string"||typeof value.headword!=="string"||!Number.isInteger(value.start)||!Number.isInteger(value.end)||typeof value.entry_url!=="string"||!Array.isArray(value.senses)) return false;
 if(!/^\/entries\/[0-9]+$/.test(value.entry_url as string)) return false;
 if(!validNdlPage(value.ndl_page_url))return false;
 if(value.headword_index!=null&&!validIndex(value.headword_index))return false;
 if(value.source_transcription!=null&&!validTranscription(value.source_transcription))return false;
 if(value.machine_extraction!=null&&!validMachineExtraction(value.machine_extraction))return false;
 if(!value.senses.length&&!(validIndex(value.headword_index)&&value.headword_index.definition_status==='unlinked')&&!(validTranscription(value.source_transcription)&&value.source_transcription.note_status==='not_in_dataset')&&!(validMachineExtraction(value.machine_extraction)&&value.machine_extraction.definition_status==='not_extracted'))return false;
 return value.senses.every(s=>object(s)&&typeof s.definition==="string"&&typeof s.review_status==="string"&&Array.isArray(s.citations)&&s.citations.length>0&&s.citations.every(c=>object(c)&&typeof c.title==="string"&&typeof c.source_url==="string"&&/^https:\/\//.test(c.source_url)&&object(c.rights)&&typeof c.rights.label==="string"));
}
function validMachineExtraction(value:unknown):value is MachineExtraction{
 return object(value)&&['extracted','not_extracted'].includes(value.definition_status as string)&&value.review_status==='provisional'&&Array.isArray(value.citations)&&value.citations.length>0&&value.citations.every(c=>object(c)&&typeof c.title==='string'&&typeof c.source_url==='string'&&/^https:\/\//.test(c.source_url)&&Number.isInteger(c.page)&&object(c.rights)&&typeof c.rights.label==='string'&&typeof c.rights.url==='string');
}
function validate(value:unknown,kind:string):void{
 if(!object(value)) throw new DictionaryError("contract","Invalid API response");
 if(kind==="get_entry"&&(typeof value.id!=="string"||typeof value.headword!=="string"||!Array.isArray(value.senses)||!value.senses.every(s=>object(s)&&typeof s.definition_original==="string"&&typeof s.definition_modern==="string"&&Array.isArray(s.citations)))) throw new DictionaryError("contract","Invalid entry");
 if(kind==="get_release_info"&&(typeof value.version!=="string"||typeof value.entry_count!=="number")) throw new DictionaryError("contract","Invalid release");
 if(kind.startsWith("lookup_")){
  if(value.api_version!=="1"||typeof value.dataset_version!=="string") throw new DictionaryError("contract","Invalid API version");
  const groups=kind==="lookup_text"?value.matches:kind==="lookup_batch"?value.results:[value];
  if(!Array.isArray(groups)||!groups.every(g=>object(g)&&typeof g.truncated==="boolean"&&Array.isArray(g.candidates)&&g.candidates.every(validCandidate))) throw new DictionaryError("contract","Invalid candidates");
  if(kind!=="lookup_batch"){
   if(typeof value.query!=="string"||value.offset_unit!=="unicode_codepoint") throw new DictionaryError("contract","Invalid source offsets");
   const chars=Array.from(value.query);
   const spans=kind==="lookup_text"?groups:groups.flatMap(g=>g.candidates);
   for(const span of spans){if(!Number.isInteger(span.start)||!Number.isInteger(span.end)||span.start<0||span.end<=span.start||span.end>chars.length||chars.slice(span.start,span.end).join("")!==span.surface)throw new DictionaryError("contract","Source span mismatch");}
  }
 }
}
export function createDictionaryClient(config:{baseUrl:string;timeoutMs?:number;fetch?:typeof fetch}){
 const base=new URL(config.baseUrl,typeof location==="undefined"?undefined:location.href);
 safeLink(base.href,base.href);
 const transport=config.fetch??fetch;
 const cache=new Map<string,{time:number;value:unknown}>();let version="";
 async function call<T>(name:string,body:object,options:Options={},cacheable=false):Promise<T>{
  if(options.signal?.aborted) throw options.signal.reason;
  const key=JSON.stringify([name,body,version]);const prior=cache.get(key);
  if(cacheable&&prior&&Date.now()-prior.time<15000) return structuredClone(prior.value) as T;
  const timeout=AbortSignal.timeout(config.timeoutMs??8000);let response:Response;
  try{response=await transport(`${base.href.replace(/\/$/,"")}/rpc/${name}`,{method:"POST",credentials:"omit",headers:{"Content-Type":"application/json"},body:JSON.stringify(body),signal:options.signal?AbortSignal.any([options.signal,timeout]):timeout});}
  catch(error){if(options.signal?.aborted)throw error;throw new DictionaryError(timeout.aborted?"timeout":"network",timeout.aborted?"検索が時間切れになりました。":"接続できません。再試行してください。");}
  if(!response.ok){const retry=response.headers.get("Retry-After");throw new DictionaryError(response.status===429?"rate_limit":response.status===400?"input":"server",response.status===429?"アクセスが集中しています。少し待って再試行してください。":response.status===400?"入力の長さ・文字位置を確認してください。":"辞書を読み込めませんでした。",retry?Number(retry)||Math.max(0,(Date.parse(retry)-Date.now())/1000):null);}
  let value:unknown;try{value=await response.json();}catch{throw new DictionaryError("contract","Invalid JSON");}
  if(name==="search_entries"){if(!Array.isArray(value)||!value.every(row=>object(row)&&typeof row.id==="string"&&typeof row.headword==="string"&&typeof row.summary==="string"&&validNdlPage(row.ndl_page_url)))throw new DictionaryError("contract","Invalid results");}
  else if(value===null){if(name!=="get_entry")throw new DictionaryError("contract","Unexpected null response");}
  else validate(value,name);
  if(object(value)){
   const next=typeof value.dataset_version==="string"?value.dataset_version:name==="get_release_info"&&typeof value.version==="string"?value.version:"";
   if(next&&next!==version){cache.clear();version=next;}
  }
  if(cacheable){if(cache.size>=64)cache.delete(cache.keys().next().value!);cache.set(JSON.stringify([name,body,version]),{time:Date.now(),value:structuredClone(value)});}
  return value as T;
 }
 return {
  lookupWord:(q:string,o:Options={})=>call<Lookup>("lookup_word",{q,max_candidates:o.maxCandidates??10},o,true),
  lookupAt:(q:string,position:number,o:Options={})=>call<Lookup>("lookup_at",{q,position,max_candidates:o.maxCandidates??10},o,true),
  lookupText:(q:string,o:Options={})=>call<TextLookup>("lookup_text",{q,max_candidates:o.maxCandidates??3},o),
  lookupBatch:(items:BatchItem[],o:Options={})=>call<BatchLookup>("lookup_batch",{items,max_candidates:o.maxCandidates??5},o),
  searchEntries:(q:string,o:Options&{queryMode?:"literal"|"query";pageSize?:number;pageOffset?:number;sourceIds?:string[]}={})=>call<SearchRow[]>("search_entries",{q,query_mode:o.queryMode??"literal",page_size:o.pageSize??50,page_offset:o.pageOffset??0,source_ids:o.sourceIds},o),
  getEntry:<T=unknown>(id:string,o:Options={})=>call<T|null>("get_entry",{entry_id:id},o),
  getReleaseInfo:(o:Options={})=>call<Record<string,unknown>>("get_release_info",{},o),
  clearCache:()=>cache.clear(),
 };
}
