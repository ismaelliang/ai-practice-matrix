import fs from "node:fs";
import { pathToFileURL } from "node:url";

const args = process.argv.slice(2);
function arg(name, fallback = null) {
  const index = args.indexOf(name);
  return index >= 0 && index + 1 < args.length ? args[index + 1] : fallback;
}

const baseUrl = arg("--url");
const playwrightModule = arg("--playwright");
const chromePath = arg("--chrome");
const screenshotPath = arg("--screenshot");
const mode = arg("--mode", "checks");

if (!baseUrl || !playwrightModule || !chromePath) {
  console.error("usage: ui_checks.mjs --url URL --playwright MODULE --chrome BIN [--screenshot PNG] [--mode checks|capture]");
  process.exit(2);
}

const { chromium } = await import(pathToFileURL(playwrightModule).href);
const browser = await chromium.launch({
  headless: true,
  executablePath: chromePath,
  args: ["--no-sandbox"]
});

function pngCheck(path) {
  if (!path) return "no screenshot path";
  if (!fs.existsSync(path)) return `screenshot missing: ${path}`;
  const data = fs.readFileSync(path);
  if (data.length < 1000) return `screenshot too small: ${data.length} bytes`;
  if (data.subarray(0, 8).toString("hex") !== "89504e470d0a1a0a") return "not a PNG file";
  return null;
}

async function openPage() {
  const context = await browser.newContext({ viewport: { width: 1160, height: 900 } });
  const page = await context.newPage();
  await page.goto(baseUrl, { waitUntil: "load" });
  return { context, page };
}

async function expectText(page, testid, expected) {
  const locator = page.getByTestId(testid);
  if ((await locator.count()) === 0) {
    throw new Error(`missing element [data-testid="${testid}"]`);
  }
  const actual = (await locator.evaluate((el) => (el.textContent || "").trim()));
  if (actual !== expected) {
    throw new Error(`[data-testid="${testid}"] expected ${JSON.stringify(expected)} got ${JSON.stringify(actual)}`);
  }
}

async function expectVisible(page, testid, expected) {
  const locator = page.getByTestId(testid);
  const count = await locator.count();
  const visible = count > 0 ? await locator.first().isVisible() : false;
  if (visible !== expected) {
    throw new Error(`[data-testid="${testid}"] visible expected ${expected} got ${visible} (count=${count})`);
  }
}

async function expectDisabled(page, testid, expected) {
  const locator = page.getByTestId(testid);
  if ((await locator.count()) === 0) {
    throw new Error(`missing element [data-testid="${testid}"]`);
  }
  const disabled = await locator.isDisabled();
  if (disabled !== expected) {
    throw new Error(`[data-testid="${testid}"] disabled expected ${expected} got ${disabled}`);
  }
}

async function expectAriaSort(page, column, expected) {
  const locator = page.getByTestId(`header-${column}`);
  if ((await locator.count()) === 0) {
    throw new Error(`missing header [data-testid="header-${column}"]`);
  }
  const actual = await locator.getAttribute("aria-sort");
  if (actual !== expected) {
    throw new Error(`header-${column} aria-sort expected ${expected} got ${actual}`);
  }
}

async function rowTestIds(page) {
  return page
    .getByTestId("inventory-body")
    .locator("tr")
    .evaluateAll((rows) => rows.map((row) => row.getAttribute("data-testid")));
}

function expectRows(actual, expected, context) {
  const a = JSON.stringify(actual);
  const b = JSON.stringify(expected);
  if (a !== b) {
    throw new Error(`${context} rows expected ${b} got ${a}`);
  }
}

async function expectLowStockRow(page, sku, expected) {
  const row = page.getByTestId(`row-${sku}`);
  if ((await row.count()) === 0) {
    throw new Error(`row ${sku} missing`);
  }
  const hasClass = await row.evaluate((el) => el.classList.contains("low-stock"));
  if (hasClass !== expected) {
    throw new Error(`row ${sku} low-stock class expected ${expected} got ${hasClass}`);
  }
  const badgeCount = await page.getByTestId(`low-stock-${sku}`).count();
  if (expected) {
    if (badgeCount !== 1) throw new Error(`row ${sku} badge count expected 1 got ${badgeCount}`);
    await expectText(page, `low-stock-${sku}`, "Low stock");
  } else if (badgeCount !== 0) {
    throw new Error(`row ${sku} badge should be absent, found ${badgeCount}`);
  }
}

async function scenarioInitialRender() {
  const { context, page } = await openPage();
  try {
    expectRows(
      await rowTestIds(page),
      ["row-ACC-401", "row-ACC-402", "row-ACC-403", "row-AUD-101", "row-AUD-102"],
      "initial"
    );
    await expectText(page, "page-info", "Page 1 of 3");
    await expectText(page, "summary", "12 matching items, 5 low stock");
    await expectAriaSort(page, "sku", "ascending");
    for (const column of ["name", "price", "qty"]) {
      await expectAriaSort(page, column, "none");
    }
    await expectDisabled(page, "page-prev", true);
    await expectDisabled(page, "page-next", false);
    await expectVisible(page, "empty-state", false);
    await expectLowStockRow(page, "ACC-403", true);
    await expectLowStockRow(page, "AUD-102", true);
    await expectLowStockRow(page, "ACC-401", false);
    const rowText = await page.getByTestId("row-ACC-401").evaluate((el) => (el.textContent || "").trim());
    for (const part of ["USB-C Hub", "ACC-401", "$59.99", "4"]) {
      if (!rowText.includes(part)) throw new Error(`row ACC-401 missing ${JSON.stringify(part)} in ${JSON.stringify(rowText)}`);
    }
  } finally {
    await context.close();
  }
}

async function scenarioSortTogglesAndTies() {
  const { context, page } = await openPage();
  try {
    await page.getByTestId("sort-price").click();
    await expectAriaSort(page, "price", "ascending");
    await expectAriaSort(page, "sku", "none");
    await expectText(page, "page-info", "Page 1 of 3");
    expectRows(
      await rowTestIds(page),
      ["row-ACC-402", "row-STO-301", "row-STO-303", "row-STO-302", "row-DESK-203"],
      "price asc"
    );
    await page.getByTestId("sort-price").click();
    await expectAriaSort(page, "price", "descending");
    expectRows(
      await rowTestIds(page),
      ["row-AUD-102", "row-AUD-103", "row-ACC-401", "row-AUD-101", "row-DESK-202"],
      "price desc"
    );
    await page.getByTestId("sort-qty").click();
    await expectAriaSort(page, "qty", "ascending");
    await expectAriaSort(page, "price", "none");
    expectRows(
      await rowTestIds(page),
      ["row-STO-302", "row-ACC-403", "row-DESK-201", "row-AUD-102", "row-DESK-203"],
      "qty asc"
    );
    await page.getByTestId("sort-name").click();
    await expectAriaSort(page, "name", "ascending");
    expectRows(
      await rowTestIds(page),
      ["row-DESK-203", "row-DESK-201", "row-AUD-102", "row-STO-303", "row-STO-302"],
      "name asc"
    );
  } finally {
    await context.close();
  }
}

async function scenarioPagination() {
  const { context, page } = await openPage();
  try {
    await expectText(page, "page-info", "Page 1 of 3");
    await page.getByTestId("page-next").click();
    await expectText(page, "page-info", "Page 2 of 3");
    await expectDisabled(page, "page-prev", false);
    await expectDisabled(page, "page-next", false);
    expectRows(
      await rowTestIds(page),
      ["row-AUD-103", "row-DESK-201", "row-DESK-202", "row-DESK-203", "row-STO-301"],
      "page 2"
    );
    await page.getByTestId("page-next").click();
    await expectText(page, "page-info", "Page 3 of 3");
    await expectDisabled(page, "page-next", true);
    await expectDisabled(page, "page-prev", false);
    expectRows(await rowTestIds(page), ["row-STO-302", "row-STO-303"], "page 3");
    await page.getByTestId("page-prev").click();
    await expectText(page, "page-info", "Page 2 of 3");
    expectRows(
      await rowTestIds(page),
      ["row-AUD-103", "row-DESK-201", "row-DESK-202", "row-DESK-203", "row-STO-301"],
      "page 2 again"
    );
  } finally {
    await context.close();
  }
}

async function scenarioSearchAndReset() {
  const { context, page } = await openPage();
  try {
    await page.getByTestId("page-next").click();
    await expectText(page, "page-info", "Page 2 of 3");
    await page.getByTestId("search-input").fill("desk");
    await expectText(page, "page-info", "Page 1 of 1");
    await expectText(page, "summary", "4 matching items, 3 low stock");
    expectRows(
      await rowTestIds(page),
      ["row-AUD-102", "row-DESK-201", "row-DESK-202", "row-DESK-203"],
      "search desk"
    );
    await expectDisabled(page, "page-prev", true);
    await expectDisabled(page, "page-next", true);
    await expectVisible(page, "empty-state", false);
    await page.getByTestId("search-input").fill("  USB  ");
    await expectText(page, "summary", "1 matching item, 0 low stock");
    expectRows(await rowTestIds(page), ["row-ACC-401"], "search USB");
    await expectLowStockRow(page, "ACC-401", false);
    await page.getByTestId("search-input").fill("zzz");
    await expectText(page, "summary", "0 matching items, 0 low stock");
    await expectText(page, "page-info", "Page 1 of 1");
    await expectVisible(page, "empty-state", true);
    await expectText(page, "empty-state", "No items found");
    expectRows(await rowTestIds(page), [], "search zzz");
    await expectDisabled(page, "page-prev", true);
    await expectDisabled(page, "page-next", true);
    await page.getByTestId("search-input").fill("");
    await expectText(page, "summary", "12 matching items, 5 low stock");
    await expectText(page, "page-info", "Page 1 of 3");
    await expectVisible(page, "empty-state", false);
  } finally {
    await context.close();
  }
}

async function scenarioCategoryAndCombined() {
  const { context, page } = await openPage();
  try {
    await page.getByTestId("category-select").selectOption("Storage");
    await expectText(page, "summary", "3 matching items, 1 low stock");
    await expectText(page, "page-info", "Page 1 of 1");
    expectRows(await rowTestIds(page), ["row-STO-301", "row-STO-302", "row-STO-303"], "storage");
    await expectLowStockRow(page, "STO-302", true);
    await expectLowStockRow(page, "STO-301", false);
    await page.getByTestId("search-input").fill("box");
    await expectText(page, "summary", "1 matching item, 0 low stock");
    expectRows(await rowTestIds(page), ["row-STO-301"], "storage + box");
    await page.getByTestId("category-select").selectOption("Audio");
    await expectText(page, "summary", "0 matching items, 0 low stock");
    await expectVisible(page, "empty-state", true);
    expectRows(await rowTestIds(page), [], "audio + box");
    await page.getByTestId("search-input").fill("");
    await expectText(page, "summary", "3 matching items, 1 low stock");
    expectRows(
      await rowTestIds(page),
      ["row-AUD-101", "row-AUD-102", "row-AUD-103"],
      "audio only"
    );
    await expectLowStockRow(page, "AUD-102", true);
    await expectLowStockRow(page, "AUD-101", false);
  } finally {
    await context.close();
  }
}

async function scenarioSortResetsPage() {
  const { context, page } = await openPage();
  try {
    await page.getByTestId("page-next").click();
    await expectText(page, "page-info", "Page 2 of 3");
    await page.getByTestId("sort-price").click();
    await expectText(page, "page-info", "Page 1 of 3");
    expectRows(
      await rowTestIds(page),
      ["row-ACC-402", "row-STO-301", "row-STO-303", "row-STO-302", "row-DESK-203"],
      "sort resets page"
    );
  } finally {
    await context.close();
  }
}

async function scenarioScreenshot() {
  const { context, page } = await openPage();
  try {
    await page.getByTestId("sort-price").click();
    await page.getByTestId("category-select").selectOption("Audio");
    await expectText(page, "summary", "3 matching items, 1 low stock");
    if (screenshotPath) {
      await page.screenshot({ path: screenshotPath, fullPage: true });
      const problem = pngCheck(screenshotPath);
      if (problem) throw new Error(problem);
    }
  } finally {
    await context.close();
  }
}

async function runCapture() {
  const context = await browser.newContext({ viewport: { width: 1160, height: 900 } });
  const page = await context.newPage();
  const errors = [];
  await page.goto(baseUrl, { waitUntil: "load" });
  for (const action of [
    () => page.getByTestId("sort-price").click(),
    () => page.getByTestId("category-select").selectOption("Audio")
  ]) {
    try {
      await action();
    } catch (error) {
      errors.push(String(error.message || error));
    }
  }
  await page.waitForTimeout(150);
  let dom = {};
  try {
    dom = await page.evaluate(() => ({
      title: document.title,
      testids: Array.from(document.querySelectorAll("[data-testid]")).map((el) => el.getAttribute("data-testid")),
      rows: Array.from(document.querySelectorAll('[data-testid="inventory-body"] tr')).map((row) => row.getAttribute("data-testid")),
      summary: (document.querySelector('[data-testid="summary"]') || {}).textContent || "",
      pageInfo: (document.querySelector('[data-testid="page-info"]') || {}).textContent || ""
    }));
  } catch (error) {
    errors.push(String(error.message || error));
  }
  let screenshot = null;
  if (screenshotPath) {
    await page.screenshot({ path: screenshotPath, fullPage: true });
    screenshot = screenshotPath;
  }
  await context.close();
  const problem = screenshotPath ? pngCheck(screenshotPath) : "no screenshot path";
  return {
    checks: [{ name: "capture_screenshot", ok: problem === null, detail: problem || screenshot }],
    errors,
    dom,
    screenshot
  };
}

const checks = [];
let dom = {};
let errors = [];
try {
  if (mode === "capture") {
    const result = await runCapture();
    checks.push(...result.checks);
    errors = result.errors;
    dom = result.dom;
  } else {
    const scenarios = [
      ["initial_render", scenarioInitialRender],
      ["sort_toggles_and_ties", scenarioSortTogglesAndTies],
      ["pagination", scenarioPagination],
      ["search_and_reset", scenarioSearchAndReset],
      ["category_and_combined_filter", scenarioCategoryAndCombined],
      ["sort_resets_page", scenarioSortResetsPage],
      ["screenshot_artifact", scenarioScreenshot]
    ];
    for (const [name, scenario] of scenarios) {
      try {
        await scenario();
        checks.push({ name, ok: true, detail: "ok" });
      } catch (error) {
        checks.push({ name, ok: false, detail: String((error && error.stack) || error) });
      }
    }
  }
} catch (error) {
  errors.push(String((error && error.stack) || error));
} finally {
  await browser.close();
}

const allOk = errors.length === 0 && checks.length > 0 && checks.every((check) => check.ok);
const payload = { checks, errors, dom, screenshot: screenshotPath || null };
process.stdout.write(JSON.stringify(payload) + "\n");
process.exit(allOk ? 0 : 1);
