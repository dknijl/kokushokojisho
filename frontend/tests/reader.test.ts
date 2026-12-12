import {describe,it,expect} from 'vitest';
import {codePointOffset,utf16Offset,lookupWindow,createDictionaryClient,DictionaryError} from '../../packages/dictionary-client/src/index';
import {highlightParts} from '../src/lib/highlight';
describe('source offsets',()=>{
 it('preserves supplementary kanji, IVS and combining dakuten',()=>{
  const text='𠮷葛󠄀か\u3099をかしき';
  for(let n=0;n<=Array.from(text).length;n++) expect(codePointOffset(text,utf16Offset(text,n))).toBe(n);
  expect(()=>codePointOffset(text,1)).toThrow(RangeError);
 });
 it('sends only a bounded click window',()=>{const w=lookupWindow('あ'.repeat(100),50);expect(w.q.length).toBe(63);expect(w.position).toBe(31);expect(w.start).toBe(19)});
 it('renders matched source text without HTML and merges overlaps',()=>{
  expect(highlightParts('𠮷<script>筆道',[[1,8],[2,3],[9,2],[-1,1],[999,1]])).toEqual([{text:'𠮷',match:false},{text:'<script>筆道',match:true}]);
 });
});
describe('public client',()=>{
 it('accepts an explicitly unextracted meaning only with grounded source metadata',async()=>{
  const machine={definition_status:'not_extracted',review_status:'provisional',citations:[{title:'辞林',page:50,source_url:'https://dl.ndl.go.jp/pid/863016/1/50',rights:{label:'PDM',url:'https://creativecommons.org/publicdomain/mark/1.0/'}}]};
  const response={api_version:'1',dataset_version:'fixture',query:'いでゆ',offset_unit:'unicode_codepoint',candidates:[{entry_id:'1',surface:'いでゆ',start:0,end:3,headword:'溫泉',entry_url:'/entries/1',senses:[],machine_extraction:machine}],truncated:false};
  const client=createDictionaryClient({baseUrl:'https://example.org',fetch:(async()=>Response.json(response)) as typeof fetch});
  expect((await client.lookupWord('いでゆ')).candidates[0].machine_extraction?.definition_status).toBe('not_extracted');
  response.candidates[0].machine_extraction={...machine,citations:[]};client.clearCache();
  await expect(client.lookupWord('いでゆ')).rejects.toBeInstanceOf(DictionaryError);
 });
 it('distinguishes rate limits and omits credentials',async()=>{
  const fetcher=async(_url:unknown,init?:RequestInit)=>{expect(init?.credentials).toBe('omit');return new Response('',{status:429,headers:{'Retry-After':'3'}})};
  const client=createDictionaryClient({baseUrl:'https://example.org/api/v1',fetch:fetcher as typeof fetch});
  await expect(client.lookupWord('あはれ')).rejects.toMatchObject({kind:'rate_limit',retryAfter:3});
 });
 it('rejects malformed candidates and caches validated empty results',async()=>{
  let calls=0;const fetcher=async()=>{calls++;return Response.json({api_version:'1',dataset_version:'fixture',query:'x',offset_unit:'unicode_codepoint',candidates:[],truncated:false})};
  const client=createDictionaryClient({baseUrl:'https://example.org/api/v1',fetch:fetcher as typeof fetch});
  await client.lookupWord('x');await client.lookupWord('x');expect(calls).toBe(1);
  const bad=createDictionaryClient({baseUrl:'https://example.org',fetch:(async()=>Response.json({api_version:'1',dataset_version:'x',candidates:[{}],truncated:false})) as typeof fetch});
  await expect(bad.lookupWord('x')).rejects.toBeInstanceOf(DictionaryError);
 });
});
