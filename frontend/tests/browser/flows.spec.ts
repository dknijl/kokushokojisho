import { test, expect } from "./support";

test("real release, search, back, sources and narrow layout", async ({
  page,
}) => {
  await page.goto("/");
  await expect(
    page.getByRole("heading", {
      name: "ことばを探す",
    }),
  ).toBeAttached();
  await expect(page.getByText("OCR収録資料", { exact: false }).first()).toBeVisible();
  await page.getByLabel("検索対象").selectOption("entries");
  await page.getByLabel("見出し語・読み・意味").fill("UNREGISTERED-TEST-943851");
  await page.getByRole("button", { name: "検索" }).click();
  await expect(page).toHaveURL(/q=.*&mode=literal/);
  await expect(
    page.getByRole("heading", { name: "該当することばは見つかりませんでした" }),
  ).toBeVisible();
  await page.getByRole("link", { name: "収録資料を確認する" }).click();
  await expect(
    page.getByRole("heading", { name: "構造化した辞書の典拠" }),
  ).toBeVisible();
  await page.goBack();
  await expect(page.getByLabel("見出し語・読み・意味")).toHaveValue("UNREGISTERED-TEST-943851");
  await page.goto("/");
  await page.setViewportSize({ width: 390, height: 844 });
  await expect(page.getByRole("button", { name: "検索" })).toBeVisible();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBe(true);
  await page.screenshot({
    path: "test-results/home-mobile.png",
    fullPage: true,
  });
  await page.setViewportSize({ width: 1440, height: 1050 });
  await page.screenshot({
    path: "test-results/home-desktop.png",
    fullPage: true,
  });
});

test("IME composition does not submit an intermediate query", async ({
  page,
}) => {
  await page.goto("/");
  await expect(page.getByRole("button", { name: "検索" })).toBeEnabled();
  await page.getByLabel("検索対象").selectOption("entries");
  const input = page.getByLabel("見出し語・読み・意味");
  await input.fill("あ");
  await input.dispatchEvent("compositionstart");
  await input.press("Enter");
  await expect(page).toHaveURL(/\/$/);
  await input.dispatchEvent("compositionend");
  await input.fill("あはれ");
  await input.press("Enter");
  await expect(page).toHaveURL(/\/search\?/);
});

test("51 result sentinel, evidence detail, text escaping and recovery", async ({
  page,
}) => {
  // UI-specific fixtures do not claim live dictionary coverage. The database
  // integration suite separately proves these contracts against PostgREST.
  let fail = false;
  await page.route("**/api/rpc/search_entries", async (route) => {
    if (fail) {
      await route.fulfill({ status: 429, body: "rate limit" });
      return;
    }
    await route.fulfill({
      json: Array.from({ length: 51 }, (_, i) => ({
        id: String(i + 1),
        headword: `試験${i + 1}`,
        reading: "しけん",
        part_of_speech: "名詞",
        summary: "<script>alert(1)</script> 試験用",
        source_count: 1,
        exact_rank: 0,
        score: 1,
      })),
    });
  });
  await page.route("**/api/rpc/get_entry", async (route) =>
    route.fulfill({
      json: {
        id: "1",
        headword: "試験1",
        reading: "しけん",
        part_of_speech: "名詞",
        forms: [{ text: "試験1", type: "headword" }],
        examples: [],
        senses: [
          {
            id: "1",
            definition_modern: "試験用の説明",
            definition_original: "試験用ノ原文",
            source_label: null,
            ocr_status: "human_verified",
            review_status: "human_verified",
            modernization_status: "reviewed",
            extraction_status: "machine_extracted",
            citations: [
              {
                id: "1",
                source_id: "1",
                title: "試験用資料",
                edition_label: "試験版",
                page: 74,
                quote: "試験用ノ原文",
                source_url: "https://dl.ndl.go.jp/pid/992954/74",
                canvas_id: null,
                rights: {
                  label: "PDM",
                  url: "https://lab.ndl.go.jp/service/tsugidigi/",
                },
              },
            ],
          },
        ],
      },
    }),
  );
  await page.goto("/search?q=試験&mode=literal");
  await expect(page.locator(".result-list li")).toHaveCount(50);
  await expect(page.getByRole("link", { name: "次の50件" })).toBeVisible();
  await expect(page.locator(".result-description p").first()).toHaveText(
    "<script>alert(1)</script> 試験用",
  );
  await page.locator(".result-link").first().click();
  await expect(
    page.getByRole("heading", { name: "現代語の説明" }),
  ).toBeVisible();
  await expect(
    page.getByRole("link", { name: "原本画像を開く" }),
  ).toHaveAttribute("href", "https://dl.ndl.go.jp/pid/992954/74");
  await page.goBack();
  await expect(page.getByLabel("見出し語・読み・意味")).toHaveValue("試験");
  fail = true;
  await page.getByRole("button", { name: "検索" }).click();
  await expect(page.getByRole("alert")).toContainText("アクセスが集中");
  await expect(page.getByLabel("見出し語・読み・意味")).toHaveValue("試験");
  fail = false;
  await page.getByRole("button", { name: "再試行" }).click();
  await expect(page.locator(".result-list li")).toHaveCount(50);
});

test("late search completion cannot replace the page reached by navigation", async ({
  page,
}) => {
  await page.route("**/api/rpc/search_entries", async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 300));
    await route.fulfill({ json: [] }).catch(() => {});
  });
  await page.goto("/search?q=old&mode=literal");
  await page
    .getByRole("link", { name: "この辞書について", exact: true })
    .click();
  await expect(page).toHaveURL(/\/about$/);
  await expect(
    page.getByRole("heading", {
      name: "ことばと根拠を、 切り離さないために。",
    }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "該当することばは見つかりませんでした" }),
  ).toHaveCount(0);
});

test("search starts while release metadata is still pending", async ({ page }) => {
  let releaseMetadata!: () => void;
  const metadataGate = new Promise<void>((resolve) => {
    releaseMetadata = resolve;
  });
  await page.route("**/api/rpc/get_release_info", async (route) => {
    await metadataGate;
    await route.fulfill({
      json: {
        version: "test",
        entry_count: 0,
        sense_count: 0,
        example_count: 0,
        published_at: null,
        schema_version: 1,
        sources: [],
      },
    });
  });
  await page.route("**/api/rpc/search_entries", (route) => route.fulfill({ json: [] }));

  try {
    await Promise.all([
      page.waitForRequest("**/api/rpc/search_entries", { timeout: 5000 }),
      page.goto("/search?q=parallel-search&mode=literal", { waitUntil: "domcontentloaded" }),
    ]);
  } finally {
    releaseMetadata();
  }
  await expect(
    page.getByRole("heading", { name: "該当することばは見つかりませんでした" }),
  ).toBeVisible();
});
