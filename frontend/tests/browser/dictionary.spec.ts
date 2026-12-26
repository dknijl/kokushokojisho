import { test, expect } from "./support";

test("Genkai retains repeated wording in two distinct numbered senses", async ({ page }) => {
  test.skip(process.env.LIVE_OCR !== "1", "Requires the Genkai image import.");
  await page.goto("/entries/827582064006221897?q=童&mode=literal");
  const senses = page.locator(".dictionary-senses");
  await expect(senses).toHaveCount(3);
  await expect(senses.locator(".original blockquote")).toHaveText([
    "うなゐニ髮ヲ結ヒタル童。", "童。", "おきなぐさ。(花戶ノ語)",
  ]);
  for (const index of [0, 1]) {
    await expect(senses.nth(index).locator(".original blockquote mark")).toHaveText("童");
    await expect(senses.nth(index).locator('a[href="https://dl.ndl.go.jp/pid/992954/1/126"]')).toBeVisible();
  }
  await expect(senses.last().locator("mark")).toHaveCount(0);
});

test("Genkai retains unrelated meanings at the two old homograph URLs", async ({ page }) => {
  test.skip(process.env.LIVE_OCR !== "1", "Requires the Genkai image import.");
  for (const [id, meaning, other] of [
    ["68900507155412129", "つらつらと。つくづくと。", "眠気を催すさま。"],
    ["217863805018722095", "眠気を催すさま。うとうと。", "つらつらと。"],
  ] as const) {
    await page.goto(`/entries/${id}`);
    const senses = page.locator(".dictionary-senses");
    await expect(senses).toContainText(meaning);
    await expect(senses).not.toContainText(other);
    await expect(senses.locator('a[href="https://dl.ndl.go.jp/pid/992954/1/125"]').first()).toBeVisible();
  }
});

test("Genkai retains a keyword spanning scans in the second sense only", async ({ page }) => {
  test.skip(process.env.LIVE_OCR !== "1", "Requires the Genkai image import.");
  await page.goto("/entries/455227809914590284?q=ウトンズ&mode=literal");
  const senses = page.locator(".dictionary-senses");
  await expect(senses).toHaveCount(2);
  await expect(senses.first().locator(".original blockquote")).toHaveText("親シマズ。オロソカニナス。");
  await expect(senses.first().locator("mark")).toHaveCount(0);
  await expect(senses.nth(1).locator(".original blockquote mark")).toHaveText("ウトンズ");
  for (const frame of [125, 126]) {
    await expect(senses.nth(1).locator(`a[href="https://dl.ndl.go.jp/pid/992954/1/${frame}"]`)).toBeVisible();
  }
});

test("Genkai retains both citations and omits the margin in a continued definition", async ({ page }) => {
  test.skip(process.env.LIVE_OCR !== "1", "Requires the Genkai image import.");
  await page.goto("/entries/589398818898051129?q=うづもる&mode=literal");
  const senses = page.locator(".dictionary-senses");
  await expect(senses.locator("blockquote").first()).toHaveText("うづもるニ同ジ。");
  await expect(senses.locator("blockquote mark").first()).toHaveText("うづもる");
  for (const frame of [124, 125]) {
    await expect(senses.locator(`a[href="https://dl.ndl.go.jp/pid/992954/1/${frame}"]`).first()).toBeVisible();
  }
  await expect(page.locator(".machine-extraction")).toContainText("機械抽出・未校正");
});

test("recovered braced headwords are searchable in all five volumes", async ({request,page}) => {
  test.skip(process.env.LIVE_OCR !== "1", "Requires the acquired NDL dictionary corpus.");
  const cases=[['愛錢家','1870620',20],['杞憂','1870644',8],['自由行動','1870670',8],['圖案家','1870700',6],['風候','1870727',9]] as const;
  for(const [q,pid,koma] of cases){
    const response=await request.post('/api/v1/rpc/lookup_word',{data:{q,max_candidates:20}});
    expect(response.ok()).toBe(true);
    const result=await response.json();
    expect(result.candidates.some((c:any)=>c.headword===q&&c.senses.some((s:any)=>s.citations.some((citation:any)=>citation.source_url===`https://dl.ndl.go.jp/pid/${pid}/1/${koma}`)))).toBe(true);
  }
  await page.goto('/sources');
  const response = await request.post('/api/v1/rpc/get_sources', {data:{}});
  expect(response.ok()).toBe(true);
  const sources = await response.json() as {id:string; entry_count?:number}[];
  for (const [,pid] of cases) expect(sources.some(s=>s.id===pid)).toBe(true);
  const cards = page.locator('.source-card').filter({hasText:/辞書項目 [0-9,]+件 · 現代語説明/});
  await expect(cards).toHaveCount(sources.filter(s=>s.entry_count!==undefined).length);
});

test("real dictionary entries expose headword, reading, senses and provenance", async ({ page }) => {
  test.skip(process.env.LIVE_OCR !== "1", "Requires the acquired NDL dictionary corpus.");
  await page.goto("/");
  await page.getByLabel("検索対象").selectOption("entries");
  await page.getByLabel("見出し語・読み・意味").fill("悪意");
  await page.getByRole("button", { name: "検索", exact: true }).click();
  await expect(page).toHaveURL(/\/search\?/);
  await expect(page.locator(".result-list li").first()).toBeVisible();
  await page.locator(".result-list li a").first().click();
  await expect(page.getByRole("heading", { name: "原辞書の語義" }).first()).toBeVisible();
  await expect(page.locator(".dictionary-reading")).not.toBeEmpty();
  await expect(page.locator(".dictionary-senses")).toContainText("心");
  await expect(page.getByText("機械抽出・未校正", { exact: true }).first()).toBeVisible();
  await expect(page.getByRole("link", { name: /出典のOCR本文/ }).first()).toHaveAttribute("href", /\/ocr-page\/\d+_\d+/);
  await page.reload();
  await expect(page.locator(".dictionary-senses")).toContainText("心");
});

test("real OCR query is highlighted in results and every body occurrence", async ({ page }) => {
  test.skip(process.env.LIVE_OCR !== "1", "Requires the acquired NDL OCR corpus.");
  await page.goto("/ocr?q=やんごとなき&mode=literal");
  await expect(page.locator(".ocr-result mark").first()).toHaveText("やんごとなき");
  await page.locator(".ocr-result a").first().click();
  await expect(page.locator(".ocr-text mark").first()).toHaveText("やんごとなき");
  const text = await page.locator(".ocr-text").innerText();
  await expect(page.locator(".ocr-text mark")).toHaveCount(text.split("やんごとなき").length - 1);
  await page.reload();
  await expect(page.locator(".ocr-text mark").first()).toBeVisible();
});

test("new RPCs validate literal inputs over both gateway routes", async ({ request }) => {
  for (const path of ["/api/rpc", "/api/v1/rpc"]) {
    const ok = await request.post(path + "/search_senses", { data: { q: "別れ 心 残る", page_size: 1 } });
    expect(ok.status()).toBe(200);
    expect((await ok.json()).length).toBeLessThanOrEqual(2);
    const invalid = await request.post(path + "/search_fuzzy", { data: { q: "あ い" } });
    expect(invalid.status()).toBe(400);
  }
});

test("fuzzy spelling, sense navigation and emotion categories on the published dictionary", async ({ page }) => {
  test.skip(process.env.LIVE_OCR !== "1", "Requires Genkai modern glosses and WLSP.");
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  const target = page.getByLabel("検索対象");
  const results = page.locator(".result-link");
  await expect(page.getByRole("button", {name: "検索", exact: true})).toBeEnabled();
  await target.selectOption("fuzzy");
  await page.locator(".search-target select").nth(1).selectOption("genkai");
  await page.locator("#query").fill("うらざびし");
  await page.locator("#query").press("Enter");
  await expect(results.first()).toContainText("うらさびし");
  await expect(results.first()).toContainText("濁点");
  await page.locator("#query").fill("なごぬ");
  await page.locator("#query").press("Enter");
  await expect(results.filter({hasText:"なごり"}).first()).toContainText("近い表記・読み");
  await target.selectOption("senses");
  await page.getByRole("link", { name: "別れ 心 残る" }).click();
  await expect(results.first()).toContainText("別れたあとも相手に心が残る");
  await expect(results.first().locator("mark")).toHaveCount(3);
  await results.first().click();
  await expect(page.locator(".matched-sense")).toContainText("別れたあとも相手に心が残る");
  await page.getByRole("link", { name: "← ことばを探す" }).click();
  await expect(target).toHaveValue("senses");
  await expect(results.first()).toContainText("別れたあとも相手に心が残る");
  await expect(page.locator(".search-target select").nth(1)).toHaveValue("genkai");
  await target.selectOption("emotion");
  await page.locator("#query").fill("もう会えない人を思い出すと、寂しいけれど、少し心が温まる");
  await page.locator("#query").press("Enter");
  await expect(results.filter({hasText:"思い出して自分を慰める"}).first()).toBeVisible();
  await expect(results.filter({hasText:"別れたあとも相手に心が残る"}).first()).toBeVisible();
  await page.locator(".search-target select").nth(1).selectOption("wlsp");
  await page.getByRole("link", { name: "苦悩・悲哀", exact: true }).click();
  await expect(results.first()).toContainText("同じ感情分類");
  await page.getByRole("link",{name:/次の50件/}).click();
  await expect(page).toHaveURL(/target=emotion/);
  await expect(results.first()).toContainText("苦悩・悲哀");
  await expect(page.locator(".pagination")).toContainText("2ページ");
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(390);
});
