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
  const context = await browser.newContext({ viewport: { width: 1080, height: 800 } });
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

async function expectValue(page, testid, expected) {
  const actual = await page.getByTestId(testid).inputValue();
  if (actual !== expected) {
    throw new Error(`[data-testid="${testid}"] value expected ${JSON.stringify(expected)} got ${JSON.stringify(actual)}`);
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

async function expectHidden(page, testid, hidden) {
  await expectVisible(page, testid, !hidden);
}

async function scenarioInitial() {
  const { context, page } = await openPage();
  try {
    await expectText(page, "profile-name", "Ada Lovelace");
    await expectText(page, "profile-email", "ada@example.com");
    await expectVisible(page, "open-dialog", true);
    await expectHidden(page, "dialog-backdrop", true);
    await expectHidden(page, "dialog", true);
  } finally {
    await context.close();
  }
}

async function scenarioOpenAndAttributes() {
  const { context, page } = await openPage();
  try {
    await page.getByTestId("open-dialog").click();
    await expectHidden(page, "dialog-backdrop", false);
    await expectHidden(page, "dialog", false);
    const attributes = await page.getByTestId("dialog").evaluate((el) => {
      const label = el.getAttribute("aria-labelledby");
      const title = label ? document.getElementById(label) : null;
      return {
        role: el.getAttribute("role"),
        modal: el.getAttribute("aria-modal"),
        labelPointsToTitle: Boolean(title && title.getAttribute("data-testid") === "dialog-title")
      };
    });
    if (attributes.role !== "dialog") throw new Error(`role expected dialog got ${JSON.stringify(attributes.role)}`);
    if (attributes.modal !== "true") throw new Error(`aria-modal expected true got ${JSON.stringify(attributes.modal)}`);
    if (!attributes.labelPointsToTitle) throw new Error("aria-labelledby does not point to dialog-title");
    await expectText(page, "dialog-title", "Edit profile");
    await expectValue(page, "dialog-name", "Ada Lovelace");
    await expectValue(page, "dialog-email", "ada@example.com");
    await expectHidden(page, "dialog-error", true);
    await expectActive(page, "dialog-name");
  } finally {
    await context.close();
  }
}

async function scenarioFocusTrap() {
  const { context, page } = await openPage();
  try {
    await page.getByTestId("open-dialog").click();
    await expectActive(page, "dialog-name");
    const forward = [
      ["Tab", "dialog-email"],
      ["Tab", "dialog-cancel"],
      ["Tab", "dialog-save"],
      ["Tab", "dialog-name"]
    ];
    for (const [key, expected] of forward) {
      await page.keyboard.press(key);
      await expectActive(page, expected);
    }
    const backward = [
      ["Shift+Tab", "dialog-save"],
      ["Shift+Tab", "dialog-cancel"],
      ["Shift+Tab", "dialog-email"],
      ["Shift+Tab", "dialog-name"]
    ];
    for (const [key, expected] of backward) {
      await page.keyboard.press(key);
      await expectActive(page, expected);
    }
  } finally {
    await context.close();
  }
}

async function scenarioDismissals() {
  const { context, page } = await openPage();
  try {
    await page.getByTestId("open-dialog").click();
    await page.getByTestId("dialog-name").fill("Changed");
    await page.keyboard.press("Escape");
    await expectHidden(page, "dialog", true);
    await expectText(page, "profile-name", "Ada Lovelace");
    await expectActive(page, "open-dialog");
    await page.getByTestId("open-dialog").click();
    await expectValue(page, "dialog-name", "Ada Lovelace");

    await page.getByTestId("dialog-email").fill("new@example.com");
    await page.getByTestId("dialog-cancel").click();
    await expectHidden(page, "dialog", true);
    await expectText(page, "profile-email", "ada@example.com");
    await expectActive(page, "open-dialog");
    await page.getByTestId("open-dialog").click();
    await expectValue(page, "dialog-email", "ada@example.com");

    await page.getByTestId("dialog-name").fill("Backdrop");
    await page.getByTestId("dialog-backdrop").click({ position: { x: 5, y: 5 } });
    await expectHidden(page, "dialog", true);
    await expectText(page, "profile-name", "Ada Lovelace");
    await expectActive(page, "open-dialog");

    await page.getByTestId("open-dialog").click();
    await page.getByTestId("dialog-title").click();
    await expectHidden(page, "dialog", false);
    await page.getByTestId("dialog").click({ position: { x: 10, y: 10 } });
    await expectHidden(page, "dialog", false);
    await page.getByTestId("dialog-cancel").click();
    await expectHidden(page, "dialog", true);
  } finally {
    await context.close();
  }
}

async function scenarioValidationAndSave() {
  const { context, page } = await openPage();
  try {
    await page.getByTestId("open-dialog").click();
    await page.getByTestId("dialog-name").fill("");
    await page.getByTestId("dialog-email").fill("grace@example.com");
    await page.getByTestId("dialog-save").click();
    await expectHidden(page, "dialog-error", false);
    await expectText(page, "dialog-error", "Name is required");
    await expectHidden(page, "dialog", false);
    await expectActive(page, "dialog-name");
    await expectText(page, "profile-name", "Ada Lovelace");

    await page.getByTestId("dialog-name").fill(" A ");
    await page.getByTestId("dialog-save").click();
    await expectText(page, "dialog-error", "Name must be at least 2 characters");
    await expectActive(page, "dialog-name");

    await page.getByTestId("dialog-name").fill("Grace Hopper");
    await page.getByTestId("dialog-email").fill("bad@");
    await page.getByTestId("dialog-save").click();
    await expectText(page, "dialog-error", "Invalid email");
    await expectActive(page, "dialog-email");
    await expectText(page, "profile-name", "Ada Lovelace");
    await expectText(page, "profile-email", "ada@example.com");

    await page.getByTestId("dialog-name").fill("");
    await page.getByTestId("dialog-save").click();
    await expectText(page, "dialog-error", "Name is required");

    await page.getByTestId("dialog-name").fill("  Grace Hopper  ");
    await page.getByTestId("dialog-email").fill("  grace@example.com  ");
    await page.getByTestId("dialog-email").press("Enter");
    await expectHidden(page, "dialog", true);
    await expectHidden(page, "dialog-error", true);
    await expectText(page, "profile-name", "Grace Hopper");
    await expectText(page, "profile-email", "grace@example.com");
    await expectActive(page, "open-dialog");
    const stored = await page.evaluate(() => JSON.parse(window.localStorage.getItem("profile-dialog-v1")));
    if (!stored || stored.name !== "Grace Hopper" || stored.email !== "grace@example.com") {
      throw new Error(`stored profile mismatch: ${JSON.stringify(stored)}`);
    }
    await page.getByTestId("open-dialog").click();
    await expectValue(page, "dialog-name", "Grace Hopper");
    await expectValue(page, "dialog-email", "grace@example.com");
    await expectHidden(page, "dialog-error", true);
  } finally {
    await context.close();
  }
}

async function scenarioPersistence() {
  const { context, page } = await openPage();
  try {
    await page.getByTestId("open-dialog").click();
    await page.getByTestId("dialog-name").fill("Grace Hopper");
    await page.getByTestId("dialog-email").fill("grace@example.com");
    await page.getByTestId("dialog-save").click();
    await expectHidden(page, "dialog", true);
    await page.reload({ waitUntil: "load" });
    await expectText(page, "profile-name", "Grace Hopper");
    await expectText(page, "profile-email", "grace@example.com");
    await page.getByTestId("open-dialog").click();
    await expectValue(page, "dialog-name", "Grace Hopper");
    await expectValue(page, "dialog-email", "grace@example.com");
    await page.keyboard.press("Escape");

    for (const stored of ["{not json", "[]", JSON.stringify({ name: "", email: "x" }), JSON.stringify({ name: "A", email: "a@b.co" }), JSON.stringify({ name: "Valid", email: "bad" })]) {
      await page.evaluate((value) => window.localStorage.setItem("profile-dialog-v1", value), stored);
      await page.reload({ waitUntil: "load" });
      await expectText(page, "profile-name", "Ada Lovelace");
      await expectText(page, "profile-email", "ada@example.com");
    }

    await page.evaluate(() =>
      window.localStorage.setItem(
        "profile-dialog-v1",
        JSON.stringify({ name: "  Lin  ", email: " lin@example.com " })
      )
    );
    await page.reload({ waitUntil: "load" });
    await expectText(page, "profile-name", "Lin");
    await expectText(page, "profile-email", "lin@example.com");
    await page.getByTestId("open-dialog").click();
    await expectValue(page, "dialog-name", "Lin");
    await expectValue(page, "dialog-email", "lin@example.com");
  } finally {
    await context.close();
  }
}

async function scenarioScreenshot() {
  const { context, page } = await openPage();
  try {
    await page.getByTestId("open-dialog").click();
    await page.getByTestId("dialog-name").fill("Grace Hopper");
    await page.getByTestId("dialog-email").fill("grace@example.com");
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
  const context = await browser.newContext({ viewport: { width: 1080, height: 800 } });
  const page = await context.newPage();
  const errors = [];
  await page.goto(baseUrl, { waitUntil: "load" });
  try {
    await page.getByTestId("open-dialog").click();
    await page.getByTestId("dialog-name").fill("Grace Hopper");
    await page.getByTestId("dialog-email").fill("grace@example.com");
  } catch (error) {
    errors.push(String(error.message || error));
  }
  await page.waitForTimeout(150);
  let dom = {};
  try {
    dom = await page.evaluate(() => ({
      title: document.title,
      profileName: (document.querySelector('[data-testid="profile-name"]') || {}).textContent || "",
      dialogVisible: !document.querySelector('[data-testid="dialog-backdrop"]').hidden,
      active: document.activeElement ? document.activeElement.getAttribute("data-testid") : null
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
      ["initial", scenarioInitial],
      ["open_and_attributes", scenarioOpenAndAttributes],
      ["focus_trap", scenarioFocusTrap],
      ["dismissals", scenarioDismissals],
      ["validation_and_save", scenarioValidationAndSave],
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
