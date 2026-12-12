// Offline UI contract. Source spans below are deliberately arbitrary draft selections.
import {chromium} from 'playwright';
import assert from 'node:assert/strict';
import {readFile, mkdtemp, writeFile, unlink, rmdir} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';

const url = pathToFileURL(resolve('../data/reviews/independent/index.html')).href;
const browser=await chromium.launch();
try {
 const page=await browser.newPage();
 const errors=[];
 page.on('pageerror',error=>errors.push(error.message));
 page.on('request',r=>{if(!r.url().startsWith('file:'))errors.push('Unexpected request')});
 await page.goto(url);
 const links=await page.locator('a').evaluateAll(nodes=>nodes.map(n=>n.href));
 assert.equal(links.length,6);
 for(const href of links){
  await page.goto(href);
  assert.equal(await page.locator('.original').count(),2);
  assert.equal(await page.locator('a[href^="https://dl.ndl.go.jp/pid/"]').count(),2);
  assert.equal(await page.locator('#finish').isDisabled(),true);
 }
 const select=async(a,b,i=0,j=i)=>page.evaluate(({a,b,i,j})=>{
   const boxes=document.querySelectorAll('.original');
   const choice=window.getSelection();
   choice.setBaseAndExtent(boxes[i].firstChild,a,boxes[j].firstChild,b);
   document.dispatchEvent(new Event('selectionchange'));
 },{a,b,i,j});
 const click=id=>page.locator('#'+id).click({timeout:3000});
 const save=async()=>{
  const pending=page.waitForEvent('download',{timeout:5000});
  await click('save');
  const download=await pending;
  return JSON.parse(await readFile(await download.path(),'utf8'));
 };
 const originals=await page.locator('.original').allTextContents();
 const n=originals[0].length;
 await select(n-4,4,0,1);await click('add');
 await select(n-3,n);await click('headword');
 await select(n-1,2,0,1);await click('definition');
 await select(2,4,1);await click('definition');
 await select(0,1);await click('reading');
 assert.match(await page.locator('#status').innerText(),/範囲/);
 await select(n-2,n);await click('add');
 assert.match(await page.locator('#status').innerText(),/重な/);
 const draft=await save();
 assert.equal(draft.review.status,'draft');
 assert.equal(draft.entries.length,1);
 const entry=draft.entries[0];
 assert.equal(entry.source_segments.length,2);
 assert.equal(entry.fields.headword[0].text,originals[0].slice(-3));
 assert.equal(entry.fields.definition.length,2);
 assert.equal(entry.fields.definition[0].text,originals[0].slice(-1)+'\n'+originals[1].slice(0,2));
 assert(!entry.fields.reading?.length);
 const load=async data=>page.setInputFiles('#resume',{name:'draft.json',mimeType:'application/json',
    buffer:Buffer.from(JSON.stringify(data))});
 await page.reload();
 await load(draft);
 await page.waitForFunction(()=>document.querySelector('#items').options.length===1);
 const corrupt=structuredClone(draft);
 corrupt.entries[0].fields.headword[0].text='別の原文';
 await load(corrupt);
 await page.waitForFunction(()=>document.querySelector('#status').textContent.includes('原文'));
 assert.deepEqual((await save()).entries,draft.entries);
 await page.setViewportSize({width:390,height:844});
 assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
 // UTF-16 offsets received from the browser must round-trip as codepoints.
 const temp=await mkdtemp(resolve(tmpdir(),'review-test-'));
 const file=resolve(temp,'synthetic.html');
 const source=await readFile(new URL(links[0]),'utf8');
 const fixture=source.replace(/<script id="data" type="application\/json">(.*?)<\/script>/s,(_,s)=>{
  const d=JSON.parse(s);
  d.originals[0].raw_text='例𠮷名終';
  d.source_id='synthetic';
  return '<script id="data" type="application/json">'+JSON.stringify(d)+'</script>';
 });
 await writeFile(file,fixture);
 try{
  await page.goto(pathToFileURL(file).href);
  await select(1,4);await click('add');
  await select(1,3);await click('headword');
  const test=await save();
  assert.equal(test.entries[0].source_segments[0].char_end,3);
  assert.equal(test.entries[0].fields.headword[0].text,'𠮷');
  assert.equal(test.entries[0].fields.headword[0].source_segments[0].char_end,2);
  assert.equal(await page.locator('#finish').isDisabled(),true);
 }finally{await unlink(file);await rmdir(temp)}
 assert.deepEqual(errors,[]);
 console.log('Six offline review sets, cross-page spans, draft replay, overlap and tamper rejection passed. No confirmed annotations generated.');
} finally {await browser.close()}
