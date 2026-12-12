import {test,expect} from '../browser/support';

test('early dictionary extraction keeps edition-specific links and absent meanings',async({page})=>{
 for (const [word,pid,koma] of [['鷄冠菜','3438233','51'],['圖書寮','3438234','31'],
     ['御息所','3438235','68'],['少納言','3439535','103']]) {
  await page.goto('/search?q='+encodeURIComponent(word)+'&mode=literal');
  await page.locator('.result-list a').first().click();
  await expect(page.getByRole('heading',{name:word,exact:true})).toBeVisible();
  const evidence=page.getByRole('region',{name:'原文から抽出した情報'});
  await expect(evidence.getByRole('link',{name:'原本画像 · '+koma+'コマ ↗'}))
   .toHaveAttribute('href','https://dl.ndl.go.jp/pid/'+pid+'/1/'+koma);
  await expect(page.locator('.dictionary-senses')).toHaveCount(0);
 }
});

test('Genkai meanings extend the existing index identity in search and reader',async({page})=>{
 await page.goto('/search?q=GENKAI%3A001979&mode=literal');
 await page.locator('.result-list a').first().click();
 await expect(page.getByRole('heading',{name:'異見',exact:true})).toBeVisible();
 await expect(page.locator('.dictionary-senses')).toHaveCount(2);
 await expect(page.locator('.dictionary-senses').first()).toContainText('人ニ異ナル意見。異存。');
 const index=page.getByRole('region',{name:'国語研の見出し索引'});
 await expect(index).toContainText('GENKAI:001979');
 await expect(index).not.toContainText('語義未照合');
 await expect(index.getByRole('link',{name:'CC BY 4.0 ↗',exact:true})).toHaveAttribute('href','https://creativecommons.org/licenses/by/4.0/');
 await expect(index.getByRole('link',{name:/97コマ/})).toHaveAttribute('href','https://dl.ndl.go.jp/pid/992954/1/97');
 await expect(page.getByRole('region',{name:'原文から抽出した情報'})).toBeVisible();
 await page.goto('/read');
 const input=page.getByLabel('翻刻テキスト（文章抽出は1,024文字まで）');
 await input.fill('いさな');await input.evaluate((n:HTMLTextAreaElement)=>n.setSelectionRange(0,3));
 await page.getByRole('button',{name:'選択語・カーソル位置を引く',exact:true}).click();
 await expect(page.getByRole('dialog')).toContainText('鯨ヲ美メテイヘル古言。');
 await expect(page.getByRole('dialog')).toContainText('GENKAI:002015');
 await page.keyboard.press('Escape');
 await page.goto('/search?q=GENKAI%3A001984&mode=literal');
 await page.locator('.result-list a').first().click();
 await expect(page.getByRole('region',{name:'国語研の見出し索引'})).toContainText('語義未照合');
});

test('grounded extraction flows through real search, detail and reader',async({page})=>{
 await page.goto('/search?q=いでゆ&mode=literal');
 await page.locator('.result-list a').first().click();
 await expect(page.getByRole('heading',{name:'溫泉',exact:true})).toBeVisible();
 const evidence=page.getByRole('region',{name:'原文から抽出した情報'});
 await expect(evidence).toContainText('語義はまだ抽出できていません');
 await evidence.getByText('読み・語義・注記の原表記と出典',{exact:true}).focus();
 await page.keyboard.press('Enter');
 await expect(evidence.locator('dd').filter({hasText:'いでゆ'}).first()).toBeVisible();
 await expect(evidence.getByRole('link',{name:'原本画像 · 50コマ ↗'})).toHaveAttribute('href','https://dl.ndl.go.jp/pid/863016/1/50');
 await page.setViewportSize({width:390,height:844});
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
 await page.screenshot({path:'test-results-lx/extraction-empty-definition.png',fullPage:true});
 await page.goto('/read');
 const input=page.getByLabel('翻刻テキスト（文章抽出は1,024文字まで）');
 await input.fill('いでゆ');await input.evaluate((n:HTMLTextAreaElement)=>n.setSelectionRange(0,3));
 await page.getByRole('button',{name:'選択語・カーソル位置を引く',exact:true}).click();
 const dialog=page.getByRole('dialog');
 await expect(dialog).toContainText('語義はまだ抽出できていません');
 await page.keyboard.press('Escape');await expect(dialog).not.toBeVisible();
 await expect(input).toHaveValue('いでゆ');
});

test('individual meanings highlight and existing explanations survive publication',async({page})=>{
 await page.goto('/search?q=甚しく&mode=literal');
 await page.locator('.result-list a').first().click();
 await expect(page.getByRole('heading',{name:'最',exact:true})).toBeVisible();
 await expect(page.locator('.dictionary-senses')).toHaveCount(3);
 const evidence=page.getByRole('region',{name:'原文から抽出した情報'});
 await evidence.getByText('読み・語義・注記の原表記と出典',{exact:true}).click();
 await expect(evidence.locator('mark').first()).toHaveText('甚しく');
 await page.goto('/entries/80000001');
 await expect(page.locator('.dictionary-senses')).toContainText('既存説明の保存確認用フィクスチャ');
 await expect(page.getByRole('region',{name:'原文から抽出した情報'})).toBeVisible();
});
