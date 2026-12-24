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
  const context = await browser.newContext({ viewport: { width: 900, height: 700 } });
  const page = await context.newPage();
  await page.goto(baseUrl, { waitUntil: "load" });
  return { context, page };
}

async function expectText(page, testid, expected) {
  const locator = page.getByTestId(testid);
  if ((await locator.count()) === 0) throw new Error(`missing element [data-testid="${testid}"]`);
  const actual = await locator.evaluate((el) => (el.textContent || "").trim());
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

async function expectAttr(page, testid, name, expected) {
  const locator = page.getByTestId(testid);
  if ((await locator.count()) === 0) throw new Error(`missing element [data-testid="${testid}"]`);
  const actual = await locator.getAttribute(name);
  if (actual !== expected) {
    throw new Error(`[data-testid="${testid}"] ${name} expected ${JSON.stringify(expected)} got ${JSON.stringify(actual)}`);
  }
}

async function activeTestId(page) {
  return page.evaluate(() => {
    const el = document.activeElement;
    return el ? el.getAttribute("data-testid") : null;
  });
}

async function expectActive(page, expected) {
  const actual = await activeTestId(page);
  if (actual !== expected) {
    throw new Error(`active element expected ${JSON.stringify(expected)} got ${JSON.stringify(actual)}`);
  }
}

async function expectEqual(actual, expected, label) {
  const a = JSON.stringify(actual);
  const b = JSON.stringify(expected);
  if (a !== b) throw new Error(`${label}: expected ${b} got ${a}`);
}

async function scenarioInitialAria() {
  const { context, page } = await openPage();
  try {
    await expectText(page, "menu-button", "Actions");
    await expectAttr(page, "menu-button", "aria-haspopup", "menu");
    await expectAttr(page, "menu-button", "aria-expanded", "false");
    await expectText(page, "status", "No action yet");
    await expectVisible(page, "menu", false);
    await expectAttr(page, "menu", "role", "menu");
    const items = await page.locator('[data-testid^="menu-item-"]').evaluateAll((els) =>
      els.map((el) => ({
        testid: el.getAttribute("data-testid"),
        role: el.getAttribute("role"),
        label: (el.textContent || "").trim(),
        disabled: el.hasAttribute("disabled"),
        ariaDisabled: el.getAttribute("aria-disabled")
      }))
    );
    expectEqual(
      items.map((item) => [item.testid, item.label, item.role]),
      [
        ["menu-item-new", "New", "menuitem"],
        ["menu-item-open", "Open", "menuitem"],
        ["menu-item-save", "Save", "menuitem"],
        ["menu-item-archive", "Archive", "menuitem"],
        ["menu-item-delete", "Delete", "menuitem"]
      ],
      "menu items"
    );
    const archive = items.find((item) => item.testid === "menu-item-archive");
    if (!archive.disabled || archive.ariaDisabled !== "true") {
      throw new Error("Archive item is not disabled with aria-disabled=true");
    }
    for (const item of items) {
      if (item.testid === "menu-item-archive") continue;
      if (item.disabled || item.ariaDisabled === "true") {
        throw new Error(`${item.testid} should not be disabled`);
      }
    }
  } finally {
    await context.close();
  }
}

async function scenarioClickOpenClose() {
  const { context, page } = await openPage();
  try {
    await page.getByTestId("menu-button").click();
    await expectVisible(page, "menu", true);
    await expectAttr(page, "menu-button", "aria-expanded", "true");
    await expectActive(page, "menu-item-new");
    await page.getByTestId("menu-button").click();
    await expectVisible(page, "menu", false);
    await expectAttr(page, "menu-button", "aria-expanded", "false");
    await expectActive(page, "menu-button");
  } finally {
    await context.close();
  }
}

async function scenarioKeyboardNavigation() {
  const { context, page } = await openPage();
  try {
    await page.getByTestId("menu-button").focus();
    await page.keyboard.press("ArrowDown");
    await expectVisible(page, "menu", true);
    await expectAttr(page, "menu-button", "aria-expanded", "true");
    await expectActive(page, "menu-item-new");
    const steps = [
      ["ArrowDown", "menu-item-open"],
      ["ArrowDown", "menu-item-save"],
      ["ArrowDown", "menu-item-delete"],
      ["ArrowDown", "menu-item-new"],
      ["ArrowUp", "menu-item-delete"],
      ["Home", "menu-item-new"],
      ["End", "menu-item-delete"]
    ];
    for (const [key, expected] of steps) {
      await page.keyboard.press(key);
      await expectActive(page, expected);
    }
    await page.keyboard.press("Escape");
    await expectVisible(page, "menu", false);
    await expectAttr(page, "menu-button", "aria-expanded", "false");
    await expectActive(page, "menu-button");
    await expectText(page, "status", "No action yet");

    await page.getByTestId("menu-button").focus();
    await page.keyboard.press("ArrowUp");
    await expectVisible(page, "menu", true);
    await expectActive(page, "menu-item-delete");
    await page.keyboard.press("Escape");
    await expectActive(page, "menu-button");
  } finally {
    await context.close();
  }
}

async function scenarioActivation() {
  const { context, page } = await openPage();
  try {
    await page.getByTestId("menu-button").focus();
    await page.keyboard.press("ArrowDown");
    await page.keyboard.press("ArrowDown");
    await expectActive(page, "menu-item-open");
    await page.keyboard.press("Enter");
    await expectVisible(page, "menu", false);
    await expectAttr(page, "menu-button", "aria-expanded", "false");
    await expectText(page, "status", "Last action: Open");
    await expectActive(page, "menu-button");

    await page.getByTestId("menu-button").click();
    await expectActive(page, "menu-item-new");
    await page.keyboard.press("ArrowDown");
    await page.keyboard.press("ArrowDown");
    await expectActive(page, "menu-item-save");
    await page.keyboard.press("Space");
    await expectVisible(page, "menu", false);
    await expectText(page, "status", "Last action: Save");
    await expectActive(page, "menu-button");

    await page.getByTestId("menu-button").click();
    await page.getByTestId("menu-item-delete").click();
    await expectVisible(page, "menu", false);
    await expectText(page, "status", "Last action: Delete");
    await expectActive(page, "menu-button");
  } finally {
    await context.close();
  }
}

async function scenarioDisabledTypeaheadAndOutside() {
  const { context, page } = await openPage();
  try {
    await page.getByTestId("menu-button").click();
    await page.getByTestId("menu-item-archive").dispatchEvent("click");
    await expectVisible(page, "menu", true);
    await expectAttr(page, "menu-button", "aria-expanded", "true");
    await expectText(page, "status", "No action yet");

    const sequence = [
      ["o", "menu-item-open"],
      ["s", "menu-item-save"],
      ["d", "menu-item-delete"],
      ["n", "menu-item-new"],
      ["a", "menu-item-new"],
      ["O", "menu-item-open"],
      ["S", "menu-item-save"]
    ];
    for (const [key, expected] of sequence) {
      await page.keyboard.press(key);
      await expectActive(page, expected);
    }
    await page.getByTestId("menu-item-archive").dispatchEvent("click");
    await expectVisible(page, "menu", true);
    await expectText(page, "status", "No action yet");

    await page.getByTestId("menu").click({ position: { x: 2, y: 2 } });
    await expectVisible(page, "menu", true);

    await page.getByTestId("status").click();
    await expectVisible(page, "menu", false);
    await expectAttr(page, "menu-button", "aria-expanded", "false");
    await expectText(page, "status", "No action yet");
  } finally {
    await context.close();
  }
}

async function scenarioScreenshot() {
  const { context, page } = await openPage();
  try {
    await page.getByTestId("menu-button").click();
    await page.keyboard.press("ArrowDown");
    await page.keyboard.press("ArrowDown");
    await expectActive(page, "menu-item-save");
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
  const context = await browser.newContext({ viewport: { width: 900, height: 700 } });
  const page = await context.newPage();
  const errors = [];
  await page.goto(baseUrl, { waitUntil: "load" });
  try {
    await page.getByTestId("menu-button").click();
    await page.keyboard.press("ArrowDown");
  } catch (error) {
    errors.push(String(error.message || error));
  }
  await page.waitForTimeout(150);
  let dom = {};
  try {
    dom = await page.evaluate(() => ({
      title: document.title,
      expanded: document.querySelector('[data-testid="menu-button"]').getAttribute("aria-expanded"),
      active: document.activeElement ? document.activeElement.getAttribute("data-testid") : null,
      status: (document.querySelector('[data-testid="status"]') || {}).textContent || ""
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
      ["initial_aria", scenarioInitialAria],
      ["click_open_close", scenarioClickOpenClose],
      ["keyboard_navigation", scenarioKeyboardNavigation],
      ["activation", scenarioActivation],
      ["disabled_typeahead_and_outside", scenarioDisabledTypeaheadAndOutside],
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
