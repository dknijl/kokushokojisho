import { test, expect } from './support';

test('分類語彙表を横断検索し、分類番号から関連語を引く', async ({page}) => {
  test.skip(process.env.LIVE_OCR !== '1', 'Requires the pinned WLSP release');
  await page.goto('/search?q=国語&mode=literal');
  const result = page.locator('.result-link').filter({hasText:'分類語彙表'}).filter({has:page.getByRole('heading',{name:'国語',exact:true})});
  await result.click();
  const source = page.getByLabel('分類語彙表の意味分類');
  await expect(source).toContainText('体の類 › 活動 › 言語 › 言語（1.3101）');
  await expect(source).toContainText('WLSP:030548');
  await expect(source).toContainText('CC BY-NC-SA 3.0');
  await source.locator('summary').click();
  await expect(source.locator('pre')).toContainText('030548,29140,A');
  await source.getByRole('link',{name:/同じ分類番号/}).click();
  await expect(page.locator('select:has(option[value="wlsp"])')).toHaveValue('wlsp');
  await expect(page.locator('.result-link')).toHaveCount(50);
  await expect(page.locator('.result-link').first()).toContainText('1.3101');
  await page.goto('/sources');
  const card = page.locator('.source-card').filter({hasText:'分類語彙表'});
  await expect(card).toContainText('95,811');
  await expect(card).toContainText('CC BY-NC-SA 3.0');
});

test('読解候補から分類と出典を確認できる', async ({page}) => {
  test.skip(process.env.LIVE_OCR !== '1', 'Requires the pinned WLSP release');
  await page.goto('/read');
  const input = page.locator('#transcription');
  await input.fill('国語');
  await input.selectText();
  await page.getByRole('button',{name:'選択語・カーソル位置を引く',exact:true}).click();
  const dialog = page.getByRole('dialog');
  await dialog.getByRole('button',{name:/分類語彙表/}).first().click();
  await expect(dialog.getByLabel('分類語彙表の意味分類')).toContainText('1.3101');
  await expect(dialog).not.toContainText('この項目の注文は公開データにありません');
});
