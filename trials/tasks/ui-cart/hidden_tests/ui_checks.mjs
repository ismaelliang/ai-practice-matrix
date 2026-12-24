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
  const header = data.subarray(0, 8);
  if (header.toString("hex") !== "89504e470d0a1a0a") return "not a PNG file";
  return null;
}

async function openPage() {
  const context = await browser.newContext({ viewport: { width: 1120, height: 900 } });
  const page = await context.newPage();
  await page.goto(baseUrl, { waitUntil: "load" });
  return { context, page };
}

function textOf(page, testid) {
  return page.getByTestId(testid).evaluate((el) => (el.textContent || "").trim());
}

async function expectText(page, testid, expected) {
  const locator = page.getByTestId(testid);
  const count = await locator.count();
  if (count === 0) throw new Error(`missing element [data-testid="${testid}"]`);
  const actual = await textOf(page, testid);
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

async function expectTotals(page, expected) {
  for (const key of ["subtotal", "discount", "tax", "shipping", "total"]) {
    await expectText(page, key, expected[key]);
  }
}

async function scenarioInitialEmpty() {
  const { context, page } = await openPage();
  try {
    await expectVisible(page, "empty-cart", true);
    await expectVisible(page, "cart-items", false);
    await expectText(page, "empty-cart", "Your cart is empty");
    await expectVisible(page, "promo-applied", false);
    await expectVisible(page, "promo-error", false);
    await expectTotals(page, {
      subtotal: "$0.00",
      discount: "$0.00",
      tax: "$0.00",
      shipping: "$0.00",
      total: "$0.00"
    });
  } finally {
    await context.close();
  }
}

async function scenarioAddAndTotals() {
  const { context, page } = await openPage();
  try {
    await page.getByTestId("add-LAMP-01").click();
    await page.getByTestId("add-CABLE-02").click();
    await expectVisible(page, "empty-cart", false);
    await expectVisible(page, "cart-items", true);
    await expectText(page, "qty-LAMP-01", "1");
    await expectText(page, "qty-CABLE-02", "1");
    await expectText(page, "line-total-LAMP-01", "$39.99");
    await expectText(page, "line-total-CABLE-02", "$12.50");
    await expectTotals(page, {
      subtotal: "$52.49",
      discount: "$0.00",
      tax: "$4.33",
      shipping: "$0.00",
      total: "$56.82"
    });
  } finally {
    await context.close();
  }
}

async function scenarioSave10Edge() {
  const { context, page } = await openPage();
  try {
    await page.getByTestId("add-LAMP-01").click();
    await page.getByTestId("add-CABLE-02").click();
    await page.getByTestId("promo-input").fill("SAVE10");
    await page.getByTestId("apply-promo").click();
    await expectVisible(page, "promo-applied", true);
    await expectText(page, "promo-applied", "Promo: SAVE10");
    await expectVisible(page, "promo-error", false);
    await expectTotals(page, {
      subtotal: "$52.49",
      discount: "$5.25",
      tax: "$3.90",
      shipping: "$6.99",
      total: "$58.13"
    });
  } finally {
    await context.close();
  }
}

async function scenarioQuantityControls() {
  const { context, page } = await openPage();
  try {
    await page.getByTestId("add-CABLE-02").click();
    await page.getByTestId("add-CABLE-02").click();
    await expectText(page, "qty-CABLE-02", "2");
    await expectText(page, "line-total-CABLE-02", "$25.00");
    await page.getByTestId("inc-CABLE-02").click();
    await expectText(page, "qty-CABLE-02", "3");
    await expectText(page, "line-total-CABLE-02", "$37.50");
    const removeName = await page.getByTestId("remove-CABLE-02").evaluate((el) =>
      (el.getAttribute("aria-label") || el.textContent || "").trim()
    );
    if (removeName !== "Remove USB-C Cable") {
      throw new Error(`remove accessible name expected "Remove USB-C Cable" got ${JSON.stringify(removeName)}`);
    }
    await page.getByTestId("dec-CABLE-02").click();
    await expectText(page, "qty-CABLE-02", "2");
    await page.getByTestId("remove-CABLE-02").click();
    await expectVisible(page, "cart-row-CABLE-02", false);
    await expectVisible(page, "empty-cart", true);
    await expectTotals(page, {
      subtotal: "$0.00",
      discount: "$0.00",
      tax: "$0.00",
      shipping: "$0.00",
      total: "$0.00"
    });
    await page.getByTestId("add-STAND-04").click();
    await expectText(page, "qty-STAND-04", "1");
    await page.getByTestId("dec-STAND-04").click();
    await expectVisible(page, "cart-row-STAND-04", false);
    await expectVisible(page, "empty-cart", true);
  } finally {
    await context.close();
  }
}

async function scenarioPromoValidation() {
  const { context, page } = await openPage();
  try {
    await page.getByTestId("add-CABLE-02").click();
    await page.getByTestId("add-CABLE-02").click();
    await expectTotals(page, {
      subtotal: "$25.00",
      discount: "$0.00",
      tax: "$2.06",
      shipping: "$6.99",
      total: "$34.05"
    });
    await page.getByTestId("promo-input").fill("  freeship ");
    await page.getByTestId("apply-promo").click();
    await expectText(page, "promo-applied", "Promo: FREESHIP");
    await expectVisible(page, "promo-error", false);
    await expectTotals(page, {
      subtotal: "$25.00",
      discount: "$0.00",
      tax: "$2.06",
      shipping: "$0.00",
      total: "$27.06"
    });
    await page.getByTestId("promo-input").fill("NOPE");
    await page.getByTestId("apply-promo").click();
    await expectVisible(page, "promo-error", true);
    await expectText(page, "promo-error", "Unknown promo code");
    await expectText(page, "promo-applied", "Promo: FREESHIP");
    await expectTotals(page, {
      subtotal: "$25.00",
      discount: "$0.00",
      tax: "$2.06",
      shipping: "$0.00",
      total: "$27.06"
    });
    await page.getByTestId("promo-input").fill("save10");
    await page.getByTestId("apply-promo").click();
    await expectVisible(page, "promo-error", false);
    await expectText(page, "promo-applied", "Promo: SAVE10");
    await expectTotals(page, {
      subtotal: "$25.00",
      discount: "$2.50",
      tax: "$1.86",
      shipping: "$6.99",
      total: "$31.35"
    });
    await page.getByTestId("promo-input").fill("   ");
    await page.getByTestId("apply-promo").click();
    await expectVisible(page, "promo-error", true);
    await expectText(page, "promo-error", "Unknown promo code");
    await expectText(page, "promo-applied", "Promo: SAVE10");
    await expectTotals(page, {
      subtotal: "$25.00",
      discount: "$2.50",
      tax: "$1.86",
      shipping: "$6.99",
      total: "$31.35"
    });
  } finally {
    await context.close();
  }
}

async function scenarioPersistence() {
  const { context, page } = await openPage();
  try {
    await page.getByTestId("add-LAMP-01").click();
    await page.getByTestId("add-CABLE-02").click();
    await page.getByTestId("promo-input").fill("SAVE10");
    await page.getByTestId("apply-promo").click();
    await expectText(page, "total", "$58.13");
    await page.reload({ waitUntil: "load" });
    await expectText(page, "qty-LAMP-01", "1");
    await expectText(page, "qty-CABLE-02", "1");
    await expectText(page, "promo-applied", "Promo: SAVE10");
    await expectText(page, "total", "$58.13");
    await page.evaluate(() => window.localStorage.setItem("shop-ui-cart-v1", "{not json"));
    await page.reload({ waitUntil: "load" });
    await expectVisible(page, "empty-cart", true);
    await expectVisible(page, "cart-items", false);
    await expectText(page, "total", "$0.00");
    await page.evaluate(() =>
      window.localStorage.setItem(
        "shop-ui-cart-v1",
        JSON.stringify({
          quantities: { "CABLE-02": 2, "NOPE-99": 5, "LAMP-01": 0, "NOTE-03": 1.5 },
          promo: "freeship"
        })
      )
    );
    await page.reload({ waitUntil: "load" });
    await expectText(page, "qty-CABLE-02", "2");
    await expectVisible(page, "cart-row-LAMP-01", false);
    await expectVisible(page, "cart-row-NOTE-03", false);
    await expectVisible(page, "cart-row-NOPE-99", false);
    await expectText(page, "promo-applied", "Promo: FREESHIP");
    await expectTotals(page, {
      subtotal: "$25.00",
      discount: "$0.00",
      tax: "$2.06",
      shipping: "$0.00",
      total: "$27.06"
    });
  } finally {
    await context.close();
  }
}

async function scenarioScreenshot() {
  const { context, page } = await openPage();
  try {
    await page.getByTestId("add-LAMP-01").click();
    await page.getByTestId("add-CABLE-02").click();
    await page.getByTestId("promo-input").fill("SAVE10");
    await page.getByTestId("apply-promo").click();
    await expectText(page, "total", "$58.13");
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
  const context = await browser.newContext({ viewport: { width: 1120, height: 900 } });
  const page = await context.newPage();
  const errors = [];
  await page.goto(baseUrl, { waitUntil: "load" });
  for (const action of [
    () => page.getByTestId("add-LAMP-01").click(),
    () => page.getByTestId("add-CABLE-02").click(),
    () => page.getByTestId("promo-input").fill("SAVE10"),
    () => page.getByTestId("apply-promo").click()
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
      cartText: (document.querySelector('[data-testid="cart-items"]') || {}).textContent || "",
      totals: ["subtotal", "discount", "tax", "shipping", "total"].map((id) => {
        const el = document.querySelector(`[data-testid="${id}"]`);
        return [id, el ? (el.textContent || "").trim() : null];
      })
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
      ["initial_empty_state", scenarioInitialEmpty],
      ["add_and_totals", scenarioAddAndTotals],
      ["promo_save10_edge", scenarioSave10Edge],
      ["quantity_controls", scenarioQuantityControls],
      ["promo_validation", scenarioPromoValidation],
      ["persistence", scenarioPersistence],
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
