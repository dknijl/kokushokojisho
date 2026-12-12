import {test,expect} from './support';

test('Iroha preserves supplied reading and both editions without inventing a definition',async({page,request})=>{
 test.skip(process.env.LIVE_OCR!=='1','Requires pinned public transcriptions');
 const r=await request.post('/api/v1/rpc/lookup_word',{data:{q:'JIRUISHO:2'}});expect(r.ok()).toBe(true);
 const c=(await r.json()).candidates[0];expect(c.headword).toBe('宅');expect(c.senses).toEqual([]);
 expect(c.source_transcription.citations).toHaveLength(2);
 await page.goto('/search?q=JIRUISHO%3A2&mode=literal');await page.locator('.result-list li a').first().click();
 await expect(page.getByRole('heading',{name:'宅',exact:true})).toBeVisible();
 const source=page.getByLabel('公開翻刻データ');await expect(source).toContainText('この項目の注文は公開データにありません');
 await expect(source.getByRole('link',{name:/前田本/})).toHaveAttribute('href','https://dl.ndl.go.jp/pid/1182105/1/20');
 await expect(source.getByRole('link',{name:/黒川本/})).toHaveAttribute('href','https://dl.ndl.go.jp/pid/3438233/1/21');
 await expect(source.getByRole('link',{name:'CC BY 4.0 ↗'})).toHaveAttribute('href','https://creativecommons.org/licenses/by/4.0/');
 await source.getByText('翻刻の原表記・注記・作成者',{exact:true}).click();await expect(source).toContainText('同（イヘ）');
 await expect(page.locator('.entry-page')).not.toContainText('KRM翻刻');
 await expect(page.locator('.entry-page')).not.toContainText('未校正OCR');
 await page.screenshot({path:'test-results/iroha-transcription.png',fullPage:true});
});

test('Bunmei notes and supplied reading reach the transcription reader',async({page,request})=>{
 test.skip(process.env.LIVE_OCR!=='1','Requires pinned public transcriptions');
 const r=await request.post('/api/v1/rpc/lookup_word',{data:{q:'BUNMEI:001_3_01'}});expect(r.ok()).toBe(true);
 const c=(await r.json()).candidates[0];expect(c.senses[0].review_status).toBe('source_transcription');
 expect(c.senses[0].definition).toContain('勢州〈セイシウ〉');
 await page.goto('/read');const input=page.getByLabel('翻刻テキスト（文章抽出は1,024文字まで）');
 await input.fill('BUNMEI:001_3_01');await input.evaluate((node:HTMLTextAreaElement)=>node.setSelectionRange(0,node.value.length));
 await page.getByRole('button',{name:'選択語・カーソル位置を引く',exact:true}).click();
 const dialog=page.getByRole('dialog');await expect(dialog.getByLabel('公開翻刻データ')).toContainText('文明本節用集');
 await expect(dialog.locator('.reader-senses')).toContainText('勢州〈セイシウ〉');
 await expect(dialog).not.toContainText('AI説明案');await expect(dialog).not.toContainText('KRM翻刻');
 await expect(dialog.getByLabel('公開翻刻データ').getByRole('link',{name:/原本画像/})).toHaveAttribute('href','https://dl.ndl.go.jp/pid/1286982/1/3');
 await page.screenshot({path:'test-results/bunmei-reader.png',fullPage:true});
 await page.keyboard.press('Escape');
 await page.goto('/sources');const table=page.getByRole('region',{name:'資料別ライセンス一覧'});
 await expect(table).toContainText('文明本節用集');await expect(table).toContainText('CC BY 4.0');
 await expect(table.getByRole('link',{name:'辞書語彙データベース：https://jisho-goi.kojisho.com/bunmei',exact:true})).toHaveAttribute('href','https://jisho-goi.kojisho.com/bunmei');
});
