import {test,expect} from './support';

test('historical UniDic runs locally and only sends the selected base form',async({page,request})=>{
  const index = await request.get('/unidic/index.json');
  test.skip(!index.ok() || !index.headers()['content-type'].includes('application/json'), 'No UniDic installation');
  const editions = await index.json();
  test.skip(!editions.some(row=>row.name==='chuko'), 'Requires chuko');
  await page.setViewportSize({width:375,height:812});
  await page.goto('/read');
  const panel = page.getByRole('region',{name:'UniDicによる形態素解析'});
  await expect(panel).toContainText('CC BY-NC-SA 4.0');
  await expect(panel.getByRole('option')).toHaveCount(editions.length);
  const requests:string[] = [];
  page.on('request',r=>requests.push(r.url()));
  const input=page.locator('#transcription');
  await input.fill('いとをかしきものなり。');
  expect(requests).toEqual([]);
  await panel.getByRole('button',{name:'UniDicで解析'}).click();
  await expect(panel).toContainText('ヲカシキ',{timeout:15000});
  await expect(panel).toContainText('連体形');
  expect(requests.every(url=>/\/assets\/unidic.worker-|\/unidic\/unidic-chuko-v202612-1.gz$/.test(url))).toBe(true);
  const popup = page.waitForEvent('popup');
  await panel.getByText('出典・加工内容').click();
  const credit = await popup;
  await expect(credit.locator('body')).toContainText('小木曽智信');
  await expect(credit.locator('body')).toContainText('CC BY-NC-SA 4.0');
  await credit.close();
  expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBe(375);
  const pending=page.waitForRequest('**/rpc/lookup_word');
  await panel.getByRole('button',{name:'をかし',exact:true}).click();
  expect((await pending).postDataJSON().q).toBe('をかし');
  await expect(page.getByRole('dialog')).toContainText('をかし');
  await page.keyboard.press('Escape');
  await input.fill('春はあけぼの');
  await expect(panel.getByRole('table')).toHaveCount(0);
  await panel.getByRole('button',{name:'UniDicで解析'}).click();
  await expect(panel).toContainText('アケボノ');
  if(editions.length>1){
    await panel.getByRole('combobox').selectOption({index:1});
    await expect(panel.getByRole('table')).toHaveCount(0);
  }
  await input.fill('春'.repeat(1025));
  await expect(panel.getByRole('button',{name:'UniDicで解析'})).toBeDisabled();
  await page.goto('/sources');
  const table=page.getByRole('region',{name:'資料別ライセンス一覧'});
  await expect(table).toContainText('CC BY-NC-SA 4.0');
  await table.getByText('辞書ごとの出典と著作権表示').click();
  await expect(table.getByRole('link',{name:'中古和文の権利表示'})).toHaveAttribute('href','/unidic/unidic-chuko-v202612.txt');
});

test('通常の横断検索でUniDicの見出し・読み・品詞・活用と出典を確認できる',async({page,request})=>{
  const release=await request.post('/api/v1/rpc/get_release_info',{data:{}});
  expect(release.ok()).toBe(true);
  test.skip(!(await release.json()).sources.includes('9000000002'), 'Requires UniDic search publication');
  await page.setViewportSize({width:375,height:812});
  await page.goto('/');
  await page.locator('#query').fill('をかしき');
  await page.getByRole('button',{name:'検索',exact:true}).click();
  const result=page.locator('.result-link').filter({hasText:'UniDic'}).filter({hasText:'可笑しい'});
  await expect(result.locator('mark').first()).toHaveText('をかしき');
  await expect(page.locator('.result-link').filter({hasText:'喜ばしい。趣があって面白い。'}).first()).toBeVisible();
  await result.click();
  const entry=page.getByLabel('UniDicの語形と活用');
  await expect(entry).toContainText('語彙素ID 4732');
  await expect(entry).toContainText('CC BY-NC-SA 4.0');
  await entry.getByRole('combobox').selectOption('chuko');
  const row=entry.locator('tbody tr').first();
  for(const token of ['をかしき','ヲカシキ','文語形容詞-シク','連体形-一般']) await expect(row).toContainText(token);
  expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBe(375);
  await page.getByRole('link',{name:/ことばを探す/}).first().click();
  await page.locator('select:has(option[value="unidic"])').selectOption('unidic');
  await page.locator('#query').fill('ヲカシキ');
  await page.getByRole('button',{name:'検索',exact:true}).click();
  await expect(page).toHaveURL(/dictionary=unidic/);
  await expect(result).toContainText('ヲカシキ');
  for (const q of ['可笑しい','ヲカシキ','形容詞-一般','連体形','をかしき 連体形']) {
    const res=await request.post('/api/v1/rpc/search_entries',{data:{
      q, query_mode:q.includes(' ')?'query':'literal', page_size:5, source_ids:['9000000002'],
    }});
    expect(res.ok()).toBe(true);
    const hits=await res.json();
    expect(hits.length).toBeGreaterThan(0);
    expect(hits.every(hit=>hit.summary.startsWith('UniDic · '))).toBe(true);
    expect(hits.some(hit=>[hit.headword,hit.reading,hit.part_of_speech,hit.summary].join(' ').includes(q.split(' ')[0]))).toBe(true);
  }
});
