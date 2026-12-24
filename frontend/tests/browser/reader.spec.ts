import {test,expect} from './support';
import {createServer,type Server} from 'node:http';
import {readFile} from 'node:fs/promises';
test('long transcription keeps Iroha readings alongside Genkai inflections',async({page})=>{
 test.skip(process.env.LIVE_OCR!=='1','Requires acquired dictionary corpus');
 await page.goto('/read');
 const text='いまめかしき。いましむる。いらふる。いりたち。いりつくる。いろふる。いろざめ。たみそ。たけ。うかうか。うかれ。';
 await page.locator('#transcription').fill(text);
 await page.getByRole('button',{name:'文章から辞書候補を抽出'}).click();
 const reader=page.locator('.reader-text');
 await expect(reader).toHaveText(text);
 for(const [surface,meaning] of [['たけ','山大曰一山高也'],['たみそ','田中溝也'],['うかれ','自然に浮く。']]){
  await reader.getByRole('button',{name:surface,exact:true}).click();
  if(surface==='たけ')await page.getByRole('dialog').getByRole('button',{name:/^嵩 ·/}).click();
  await expect(page.getByRole('dialog')).toContainText(meaning);
  await page.keyboard.press('Escape');
 }
 await expect(page.locator('#transcription')).toHaveValue(text);
});

test('shifted Genkai and Jirin headings and source-attested inflections are usable',async({page,request})=>{
 test.skip(process.env.LIVE_OCR!=='1','Requires acquired dictionary corpus');
 for(const [q,pid,koma] of [['おもひなし','992954',150],['きんざん','992954',200],['いでまし','863016',50]]){
  const response=await request.post('/api/v1/rpc/lookup_word',{data:{q,max_candidates:20}});
  expect(response.ok()).toBe(true);
  const result=await response.json();
  expect(result.candidates.some((c:any)=>c.senses.some((s:any)=>s.citations.some((citation:any)=>
   citation.source_url===`https://dl.ndl.go.jp/pid/${pid}/1/${koma}`)))).toBe(true);
 }
 await page.goto('/read');
 const input=page.getByLabel('翻刻テキスト（文章抽出は1,024文字まで）');
 await input.fill('うちとくる');
 await input.evaluate((node:HTMLTextAreaElement)=>node.setSelectionRange(0,5));
 await page.getByRole('button',{name:'選択語・カーソル位置を引く',exact:true}).click();
 const dialog=page.getByRole('dialog');
 await expect(dialog).toContainText('心を開いて親しみ合う');
 await expect(dialog).toContainText('AI説明案・未校正・未審査');
 await dialog.getByText('原辞書の根拠',{exact:true}).first().click();
 await expect(dialog).toContainText('心ヲ打明カシテ睦ム');
 await expect(dialog.getByRole('link',{name:/言海/}).first()).toHaveAttribute('href','https://dl.ndl.go.jp/pid/992954/1/123');
 await page.screenshot({path:'test-results/genkai-reader.png',fullPage:true});
});
test('spaced headings from all volumes and additional attested forms reach the reader',async({page,request})=>{
 test.skip(process.env.LIVE_OCR!=='1','Requires acquired dictionary corpus');
 const examples=[['いのちをかく','1870620',164,'命をかけて'],['さくじつ','1870644',463,'昨日'],
  ['じゅくどく','1870670',134,'意味を十分に'],['てんしゃ','1870700',103,'写し取る'],['をりゅう','1870727',535,'盛衰']];
 for(const [q,pid,koma,meaning] of examples){
  const response=await request.post('/api/v1/rpc/lookup_word',{data:{q,max_candidates:20}});
  expect(response.ok()).toBe(true);
  const result=await response.json();
  expect(result.candidates.some((c:any)=>c.senses.some((s:any)=>s.definition_kind==='modern' && s.definition.includes(meaning) &&
   s.citations.some((citation:any)=>citation.source_url===`https://dl.ndl.go.jp/pid/${pid}/1/${koma}`)))).toBe(true);
 }
 await page.goto('/read');
 const input=page.getByLabel('翻刻テキスト（文章抽出は1,024文字まで）');
 await input.fill('いとめやすき人なり。');
 await page.getByRole('button',{name:'文章から辞書候補を抽出'}).click();
 await expect(page.locator('.reader-text .word')).toHaveText(['いと','めやすき','人','なり']);
 await page.locator('.reader-text .matched').filter({hasText:'めやすき'}).click();
 const dialog=page.getByRole('dialog');
 await expect(dialog).toContainText('見苦しくない。見た目や様子がよい。');
 await expect(dialog).toContainText('AI説明案・未校正・未審査');
 await dialog.getByText('原辞書の根拠',{exact:true}).first().click();
 await expect(dialog).toContainText('見苦しからず。');
 await expect(dialog.getByRole('link',{name:/大日本国語辞典/}).first()).toHaveAttribute('href','https://dl.ndl.go.jp/pid/1870727/1/277');
 await page.screenshot({path:'test-results/expanded-reader.png',fullPage:true});
});
test('recovered source pages and newly explained verb forms are available to readers',async({page,request})=>{
 test.skip(process.env.LIVE_OCR!=='1','Requires acquired dictionary corpus');
 const response=await request.post('/api/v1/rpc/lookup_word',{data:{q:'あかがゆ',max_candidates:20}});
 expect(response.ok()).toBe(true);
 const result=await response.json();
 const recovered=result.candidates.find((c:any)=>c.senses.some((s:any)=>s.citations.some((citation:any)=>citation.source_url==='https://dl.ndl.go.jp/pid/1870620/1/23')));
 expect(recovered).toBeDefined();
 await page.goto('/read');
 const input=page.getByLabel('翻刻テキスト（文章抽出は1,024文字まで）');
 await input.fill('つかうまつらじ。');
 await input.evaluate((node:HTMLTextAreaElement)=>node.setSelectionRange(0,6));
 await page.getByRole('button',{name:'選択語・カーソル位置を引く',exact:true}).click();
 const dialog=page.getByRole('dialog');
 await dialog.getByRole('button',{name:/^仕 · つかうまつる · 他動$/}).click();
 await expect(dialog).toContainText('する・行うことをへりくだっていう。「いたす」。');
 await expect(dialog).toContainText('AI説明案・未校正・未審査');
 await expect(dialog.getByRole('link',{name:/大日本国語辞典/}).first()).toHaveAttribute('href','https://dl.ndl.go.jp/pid/1870700/1/11');
});
test('source-bound modern explanations are practical from an inflected transcription',async({page,request})=>{
 test.skip(process.env.LIVE_OCR!=='1','Requires acquired dictionary corpus');
 const examples=[['やんごとなき','身分が高く'],['おぼつかなき','はっきりしない'],['いみじう','並外れて'],['をかしき','喜ばしい'],['つれなし','冷淡'],['おどろく','びっくり'],['あやしき','不思議']];
 for(const [q,meaning] of examples){
  const response=await request.post('/api/v1/rpc/lookup_word',{data:{q}});expect(response.ok()).toBe(true);
  const value=await response.json();
  const first=value.candidates[0].senses[0];
  expect(first.definition_kind).toBe('modern');
  if(q==='つれなし'){
   // The newly linked Genkai entry precedes the older gloss.
   expect(first.definition).toContain('そ知らぬ顔');
   expect(value.candidates.some((c:any)=>c.senses.some((s:any)=>s.definition_kind==='modern' && s.definition.includes(meaning)))).toBe(true);
  }else expect(first.definition).toContain(meaning);
 }
 await page.goto('/read');const input=page.getByLabel('翻刻テキスト（文章抽出は1,024文字まで）');
 await input.fill('いとやんごとなき人なり。');
 await page.getByRole('button',{name:'文章から辞書候補を抽出'}).click();
 await page.locator('.reader-text').getByRole('button',{name:'やんごとなき',exact:true}).click();
 const dialog=page.getByRole('dialog');await expect(dialog.locator('.reader-senses > li')).toHaveCount(3);
 await expect(dialog).toContainText('AI説明案・未校正・未審査');
 await expect(dialog).toContainText('かけがえがない');
 await dialog.getByText('原辞書の根拠',{exact:true}).first().click();
 await expect(dialog).toContainText('いみじく貴し。高貴なり。おそれ多し。');
 await expect(dialog.getByRole('link',{name:/大日本国語辞典/}).first()).toHaveAttribute('href','https://dl.ndl.go.jp/pid/1870727/1/355');
 await page.setViewportSize({width:390,height:844});
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
 await page.screenshot({path:'test-results/modern-reader-mobile.png',fullPage:true});
 await page.keyboard.press('Escape');await expect(input).toHaveValue('いとやんごとなき人なり。');
});
test('real transcription distinguishes word lookup and whole-text suggestions',async({page})=>{
 test.skip(process.env.LIVE_OCR!=='1','Requires acquired dictionary corpus');
 await page.goto('/read');
 const input=page.getByLabel('翻刻テキスト（文章抽出は1,024文字まで）');
 await input.fill('いとあはれなり。\nげにをかしきことなり。');
 await input.evaluate((node:HTMLTextAreaElement)=>node.setSelectionRange(13,17));
 await page.getByRole('button',{name:'選択語・カーソル位置を引く',exact:true}).click();
 await expect(page.getByRole('dialog')).toBeVisible();
 await page.getByRole('button',{name:'閉じる',exact:true}).click();
 await input.fill('いとをかしきものなり');
 await input.evaluate((node:HTMLTextAreaElement)=>node.setSelectionRange(3,3));
 await page.getByRole('button',{name:'選択語・カーソル位置を引く',exact:true}).click();
 await expect(page.getByRole('dialog')).toContainText('喜ばしい');
 await page.keyboard.press('Escape');
 await expect(page.getByRole('dialog')).not.toBeVisible();
 await page.getByRole('button',{name:'文章から辞書候補を抽出'}).click();
 await expect(page.locator('.reader-text')).toHaveText('いとをかしきものなり');
 await expect(page.locator('.reader-text .matched')).toHaveText(['いと','をかしき','もの','なり']);
 await page.getByText(/重なりを含むすべての候補/).click();
 await expect(page.getByRole('button',{name:'いとを（0–3）',exact:true})).toBeVisible();
 await page.locator('.reader-text').getByRole('button',{name:'をかしき',exact:true}).click();
 await expect(page.getByRole('dialog')).toContainText('大日本国語辞典');
 await expect(page.getByRole('dialog')).toContainText('未審査');
 await page.keyboard.press('Escape');
 await expect(input).toHaveValue('いとをかしきものなり');
 await page.setViewportSize({width:390,height:844});
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
 await page.screenshot({path:'test-results/reader-mobile.png',fullPage:true});
});
test('full meanings can be retried without losing the transcription',async({page})=>{
 test.skip(process.env.LIVE_OCR!=='1','Requires acquired dictionary corpus');
 let failed=false;
 await page.route('**/api/v1/rpc/get_entry',async route=>{
  if(!failed){failed=true;await route.abort('failed');}else await route.continue();
 });
 await page.goto('/read');const input=page.getByLabel('翻刻テキスト（文章抽出は1,024文字まで）');
 await input.fill('あやし');await input.evaluate((node:HTMLTextAreaElement)=>node.setSelectionRange(0,3));
 await page.getByRole('button',{name:'選択語・カーソル位置を引く',exact:true}).click();
 const dialog=page.getByRole('dialog');await expect(dialog.getByRole('alert')).toContainText('全語義を読み込めませんでした');
 await dialog.getByRole('button',{name:'再試行',exact:true}).click();
 await expect(dialog.locator('.reader-senses > li')).toHaveCount(4);
 await expect(dialog).toContainText('疑わしい');
 await page.keyboard.press('Escape');await expect(input).toHaveValue('あやし');
});
test('independent origin consumes public API and textarea/vertical widget',async({page})=>{
 test.skip(process.env.LIVE_OCR!=='1','Requires acquired dictionary corpus');
 const base=process.env.BASE_URL??'http://web:8080';
 const html=(await readFile('../examples/vanilla/index.html','utf8')).replaceAll('http://192.168.0.200:9090',base);
 const server:Server=createServer((_request,response)=>{response.setHeader('Content-Type','text/html; charset=utf-8');response.end(html)});
 await new Promise<void>(resolve=>server.listen(0,'127.0.0.1',resolve));
 try{
  const address=server.address() as {port:number};await page.goto(`http://127.0.0.1:${address.port}`);
  const result=await page.evaluate(async(api)=>{
   const response=await fetch(`${api}/api/v1/rpc/lookup_at`,{method:'POST',credentials:'omit',headers:{'Content-Type':'application/json'},body:JSON.stringify({q:'いとをかしきものなり',position:3})});return {status:response.status,value:await response.json()};
  },base);
  expect(result.status).toBe(200);expect(result.value.candidates[0].surface).toBe('をかしき');
  const editor=page.getByLabel('編集用の翻刻テキスト');await editor.evaluate((node:HTMLTextAreaElement)=>{node.focus();node.setSelectionRange(2,6)});
  await page.locator('kokusho-dictionary').nth(1).getByRole('button',{name:'選択語・カーソル位置を辞書で引く'}).click();
  await expect(page.locator('kokusho-dictionary').nth(1).getByRole('dialog')).toContainText('喜ばしい');
  await page.keyboard.press('Escape');await expect(editor).toHaveValue('いとをかしきものなり');
  await page.locator('#vertical').evaluate(node=>{const range=document.createRange();range.setStart(node.firstChild!,2);range.setEnd(node.firstChild!,6);const selection=getSelection()!;selection.removeAllRanges();selection.addRange(range)});
  await page.locator('kokusho-dictionary').first().getByRole('button',{name:'選択語・カーソル位置を辞書で引く'}).click();
  await expect(page.locator('kokusho-dictionary').first().getByRole('dialog')).toContainText('大日本国語辞典');
  await page.screenshot({path:'test-results/external-widget.png',fullPage:true});
  await page.keyboard.press('Escape');
  await editor.fill('F00001');await editor.evaluate((node:HTMLTextAreaElement)=>node.setSelectionRange(0,6));
  await page.locator('kokusho-dictionary').nth(1).getByRole('button',{name:'選択語・カーソル位置を辞書で引く'}).click();
  const transcription=page.locator('kokusho-dictionary').nth(1).getByRole('dialog');
  await expect(transcription).toContainText('原辞書の注文（公開翻刻）');
  await expect(transcription).toContainText('CC BY-SA 4.0');
  await expect(transcription).toContainText('Ikeda, Shoju');
  await expect(transcription.getByRole('link',{name:'CC BY-SA 4.0',exact:true})).toHaveAttribute('href','https://creativecommons.org/licenses/by-sa/4.0/');
  await expect(transcription).not.toContainText('未審査・暫定公開');
  await expect(transcription.getByRole('link').first()).toHaveAttribute('href','https://dl.ndl.go.jp/pid/2586891/1/6');
  await page.keyboard.press('Escape');
  await editor.fill('GENKAI:000868');await editor.evaluate((node:HTMLTextAreaElement)=>node.setSelectionRange(0,13));
  await page.locator('kokusho-dictionary').nth(1).getByRole('button',{name:'選択語・カーソル位置を辞書で引く'}).click();
  await expect(transcription).toContainText('見出し索引・語義未照合');
  await expect(transcription).toContainText('国立国語研究所');
  await expect(transcription.getByRole('link',{name:'CC BY 4.0',exact:true})).toHaveAttribute('href','https://creativecommons.org/licenses/by/4.0/');
  await expect(transcription.getByRole('link',{name:/原本画像/})).toHaveAttribute('href','https://dl.ndl.go.jp/pid/992954/1/82');
  await page.keyboard.press('Escape');
  await editor.fill('WLSP:030548');
  await editor.selectText();
  await page.locator('kokusho-dictionary').nth(1).getByRole('button',{name:'選択語・カーソル位置を辞書で引く'}).click();
  await expect(transcription).toContainText('意味分類');
  await expect(transcription).toContainText('1.3101');
  await expect(transcription.getByRole('link',{name:'CC BY-NC-SA 3.0'})).toHaveAttribute('href','https://creativecommons.org/licenses/by-nc-sa/3.0/');
  await expect(transcription).not.toContainText('原本画像');
  await page.keyboard.press('Escape');
  await editor.fill('JIRUISHO:2');await editor.evaluate((node:HTMLTextAreaElement)=>node.setSelectionRange(0,node.value.length));
  await page.locator('kokusho-dictionary').nth(1).getByRole('button',{name:'選択語・カーソル位置を辞書で引く'}).click();
  await expect(transcription).toContainText('この項目の注文は公開データにありません');
  await expect(transcription.getByRole('link',{name:/黒川本.*原本画像/})).toHaveAttribute('href','https://dl.ndl.go.jp/pid/3438233/1/21');
  await expect(transcription.getByRole('link',{name:'CC BY 4.0',exact:true})).toHaveAttribute('href','https://creativecommons.org/licenses/by/4.0/');
 }finally{server.close();}
});

test('Genkai homonyms remain distinct in the transcription reader',async({page})=>{
 test.skip(process.env.LIVE_OCR!=='1','Requires image-aligned Genkai 106');
 await page.goto('/read');
 await page.locator('#transcription').fill('いとあはれなり。');
 await page.getByRole('button',{name:'文章から辞書候補を抽出'}).click();
 await page.locator('.reader-text').getByRole('button',{name:'いと',exact:true}).click();
 const dialog=page.getByRole('dialog');
 await expect(dialog).toContainText('きわめて。非常に。');
 await dialog.getByRole('button',{name:/^最 · いと · 副/}).click();
 const senses=dialog.locator('.reader-senses');
 await expect(senses).toContainText('〔痛ノ意〕至リテ。甚ク。最モ。極メテ。');
 await expect(senses).not.toContainText('小兒ノ稱');
 await expect(senses.getByRole('link',{name:/言海/}).first()).toHaveAttribute('href','https://dl.ndl.go.jp/pid/992954/1/106');
 await dialog.getByRole('button',{name:/^いと · いと · 名.*小兒ノ稱/}).click();
 await expect(senses).toContainText('〔愛シノ義〕小兒ノ稱。(京畿)');
 await expect(senses).not.toContainText('至リテ。甚ク。');
});

test('いふ in a transcription exposes both verbs and 異父',async({page})=>{
 test.skip(process.env.LIVE_OCR!=='1','Requires the published Genkai spread 111');
 await page.goto('/read');
 await page.locator('#transcription').fill('いふ。');
 await page.getByRole('button',{name:'文章から辞書候補を抽出'}).click();
 await page.locator('.reader-text button.word').filter({hasText:'いふ'}).first().click();
 const dialog=page.getByRole('dialog');
 for(const [pos,quote] of [['他動・規・一','言ニ出ス。'],['自動・規・一','モノイフ。クチヲキク。'],['異父','タネガハリ。']]){
  await dialog.locator('.candidate-list button').filter({hasText:pos}).first().click();
  const definitions=dialog.locator('.modern-definition');
  await expect(definitions.filter({hasText:quote})).toBeVisible();
  if(pos==='他動・規・一')await expect(definitions.nth(1)).toContainText('名ヅク。稱フ。');
  await expect(dialog.locator('a[href="https://dl.ndl.go.jp/pid/992954/1/111"]').first()).toBeAttached();
 }
});

test('いらふ distinguishes two identical transitive labels and the inflected 應',async({page})=>{
 test.skip(process.env.LIVE_OCR!=='1','Requires the published Genkai spread 114');
 await page.goto('/read');
 await page.locator('#transcription').fill('いらふ。いらふる。');
 await page.getByRole('button',{name:'文章から辞書候補を抽出'}).click();
 const words=page.locator('.reader-text button.word');
 await words.filter({hasText:/^いらふ$/}).first().click();
 const dialog=page.getByRole('dialog');
 for(const meaning of ['貸して利息を取る。','「弄ふ」のなまった言い方。']){
  const choice=dialog.locator('.candidate-list button').filter({hasText:meaning});
  await expect(choice).toContainText('AI案・未校正');
  await choice.click();
  await expect(dialog.locator('.modern-definition').filter({hasText:meaning})).toBeVisible();
  await expect(dialog.locator('a[href="https://dl.ndl.go.jp/pid/992954/1/114"]').first()).toBeAttached();
 }
 await page.keyboard.press('Escape');
 await words.filter({hasText:'いらふる'}).first().click();
 await expect(dialog.locator('.modern-definition').filter({hasText:'返事をする。'})).toBeVisible();
});

test('long inflections near the end retain both 煎付 entries and their sources',async({page})=>{
 test.skip(process.env.LIVE_OCR!=='1','Requires the published Genkai spread 115');
 await page.goto('/read');
 await page.locator('#transcription').fill('いまめかしき。いましむる。いらふる。いりたち。いりつき。いりつくる。');
 await page.getByRole('button',{name:'文章から辞書候補を抽出'}).click();
 const words=page.locator('.reader-text button.word');
 await expect(words).toHaveText(['いまめかしき','いましむる','いらふる','いりたち','いりつき','いりつくる']);
 const dialog=page.getByRole('dialog');
 for(const [surface,meaning,quote] of [
  ['いりつき','煮詰まる。','煎ラレテ水氣盡クルニ至ル。'],
  ['いりつくる','煮詰める。','水氣ノ盡クルマデ煎ル。']
 ]){
  await words.filter({hasText:surface}).click();
  const sense=dialog.locator('li').filter({has:page.locator('.modern-definition').filter({hasText:meaning})});
  await sense.getByText('原辞書の根拠').click();
  await expect(sense.locator('blockquote')).toContainText(quote);
  await expect(dialog.locator('a[href="https://dl.ndl.go.jp/pid/992954/1/115"]').first()).toBeAttached();
  await page.keyboard.press('Escape');
 }
});

test('reader buttons show a wait cursor only during a lookup',async({page})=>{
 let finish!:()=>void;
 const pending=new Promise<void>(resolve=>{finish=resolve;});
 await page.route('**/rpc/lookup_at',async route=>{
  const {q}=route.request().postDataJSON();
  await pending;
  await route.fulfill({json:{api_version:'1',dataset_version:'test',offset_unit:'unicode_codepoint',
   query:q,candidates:[],truncated:false}});
 });
 await page.goto('/read');
 const input=page.locator('#transcription');
 const lookup=page.getByRole('button',{name:'選択語・カーソル位置を引く'});
 const extract=page.getByRole('button',{name:'文章から辞書候補を抽出'});
 await lookup.hover();
 await expect(lookup).toBeDisabled();
 await expect(lookup).toHaveCSS('cursor','default');
 await expect(extract).toHaveCSS('cursor','default');
 await input.fill('いとをかし');
 await expect(lookup).toHaveCSS('cursor','pointer');
 await lookup.click();
 try {
  await expect(lookup).toHaveCSS('cursor','wait');
  await expect(page.getByText('辞書を引いています…')).toBeVisible();
 } finally { finish(); }
 await expect(page.getByRole('dialog')).toBeVisible();
 await page.keyboard.press('Escape');
 await expect(lookup).toHaveCSS('cursor','pointer');
 await input.fill('花'.repeat(1025));
 await expect(extract).toHaveCSS('cursor','default');
 await expect(lookup).toHaveCSS('cursor','pointer');
});

test('paste segments locally, a word sends only itself and the final caret skips punctuation',async({page})=>{
 const lookups:{q:string;position?:number}[]=[];
 await page.route('**/rpc/lookup_*',async route=>{
  const data=route.request().postDataJSON();
  lookups.push(data);
  await route.fulfill({json:{api_version:'1',dataset_version:'test',offset_unit:'unicode_codepoint',
   query:data.q,candidates:[],truncated:false}});
 });
 await page.goto('/read');
 const input=page.locator('#transcription');
 const source='𠮷野。\nいとをかしきものなり。\n';
 await input.fill(source);
 const reader=page.locator('.reader-text');
 await expect(reader).toHaveText(source);
 const word=reader.getByRole('button',{name:'をかしき',exact:true});
 await expect(word).toBeVisible();
 await page.getByText('空白区切りの本文を表示').click();
 await expect(page.getByLabel('空白区切りの本文',{exact:true})).toHaveValue(/いと をかしき もの なり。\n$/);
 expect(lookups).toHaveLength(0);
 await word.click();
 await expect(page.getByRole('dialog')).toContainText('「をかしき」');
 expect(lookups.map(l=>l.q)).toEqual(['をかしき']);
 await page.keyboard.press('Escape');
 await page.getByRole('button',{name:'選択語・カーソル位置を引く'}).click();
 await expect(page.getByRole('dialog')).toContainText('「り」');
 expect(lookups[1]).toMatchObject({q:source,position:Array.from(source).length-3});
 await page.keyboard.press('Escape');
 await expect(input).toHaveValue(source);
 await input.fill('花'.repeat(1025));
 await expect(page.getByRole('button',{name:'文章から辞書候補を抽出'})).toBeDisabled();
 await expect(reader).toHaveText('花'.repeat(1025));
});
