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
  const context = await browser.newContext({ viewport: { width: 900, height: 820 } });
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

async function expectChecked(page, testid, expected) {
  const actual = await page.getByTestId(testid).isChecked();
  if (actual !== expected) {
    throw new Error(`[data-testid="${testid}"] checked expected ${expected} got ${actual}`);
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

async function expectDefaults(page) {
  await expectValue(page, "settings-name", "Ada Lovelace");
  await expectValue(page, "settings-email", "ada@example.com");
  await expectValue(page, "settings-theme", "system");
  await expectValue(page, "settings-font-size", "16");
  await expectChecked(page, "settings-notifications", true);
}

async function scenarioInitial() {
  const { context, page } = await openPage();
  try {
    await expectDefaults(page);
    await expectVisible(page, "dirty", false);
    await expectVisible(page, "save-status", false);
    await expectVisible(page, "error-name", false);
    await expectVisible(page, "error-email", false);
    await expectVisible(page, "error-font-size", false);
  } finally {
    await context.close();
  }
}

async function scenarioDirtyAndReset() {
  const { context, page } = await openPage();
  try {
    await expectVisible(page, "dirty", false);
    await page.getByTestId("settings-name").fill("  Ada   Lovelace  ");
    await page.getByTestId("settings-email").fill(" ada@example.com ");
    await page.getByTestId("settings-font-size").fill(" 16 ");
    await expectVisible(page, "dirty", false);

    await page.getByTestId("settings-name").fill("Grace");
    await expectVisible(page, "dirty", true);
    await expectText(page, "dirty", "Unsaved changes");
    await page.getByTestId("settings-name").fill("Ada Lovelace");
    await expectVisible(page, "dirty", false);

    await page.getByTestId("settings-theme").selectOption("dark");
    await expectVisible(page, "dirty", true);
    await page.getByTestId("settings-notifications").uncheck();
    await expectVisible(page, "dirty", true);
    await page.getByTestId("reset-changes").click();
    await expectDefaults(page);
    await expectVisible(page, "dirty", false);
    await expectVisible(page, "save-status", false);
    await expectVisible(page, "error-name", false);

    await page.getByTestId("settings-font-size").fill("17");
    await expectVisible(page, "dirty", true);
    await page.getByTestId("reset-changes").click();
    await expectValue(page, "settings-font-size", "16");
    await expectVisible(page, "dirty", false);
  } finally {
    await context.close();
  }
}

async function scenarioValidationAndSave() {
  const { context, page } = await openPage();
  try {
    await page.getByTestId("settings-name").fill("");
    await page.getByTestId("settings-email").fill("bad");
    await page.getByTestId("settings-font-size").fill("11");
    await page.getByTestId("save-settings").click();
    await expectVisible(page, "error-name", true);
    await expectText(page, "error-name", "Name is required");
    await expectVisible(page, "error-email", true);
    await expectText(page, "error-email", "Email is invalid");
    await expectVisible(page, "error-font-size", true);
    await expectText(page, "error-font-size", "Font size must be an integer from 12 to 24");
    await expectVisible(page, "dirty", true);
    await expectVisible(page, "save-status", false);
    await expectActive(page, "settings-name");
    const storedBefore = await page.evaluate(() => window.localStorage.getItem("settings-v1"));
    if (storedBefore !== null) throw new Error("failed save wrote to storage");

    const longName = "a".repeat(41);
    await page.getByTestId("settings-name").fill(longName);
    await page.getByTestId("settings-email").fill("grace@example.com");
    await page.getByTestId("settings-font-size").fill("16");
    await page.getByTestId("save-settings").click();
    await expectVisible(page, "error-name", true);
    await expectText(page, "error-name", "Name is too long");
    await expectVisible(page, "error-email", false);
    await expectVisible(page, "error-font-size", false);
    await expectActive(page, "settings-name");

    await page.getByTestId("settings-name").fill("Grace");
    await page.getByTestId("settings-email").fill("");
    await page.getByTestId("settings-font-size").fill("abc");
    await page.getByTestId("save-settings").click();
    await expectVisible(page, "error-name", false);
    await expectVisible(page, "error-email", true);
    await expectText(page, "error-email", "Email is invalid");
    await expectVisible(page, "error-font-size", true);
    await expectActive(page, "settings-email");

    await page.getByTestId("settings-email").fill("grace@example.com");
    await page.getByTestId("settings-font-size").fill("25");
    await page.getByTestId("save-settings").click();
    await expectVisible(page, "error-email", false);
    await expectVisible(page, "error-font-size", true);
    await expectActive(page, "settings-font-size");

    for (const badSize of ["16.0", "+16", " 16x "]) {
      await page.getByTestId("settings-font-size").fill(badSize);
      await page.getByTestId("save-settings").click();
      await expectVisible(page, "error-font-size", true);
    }

    await page.getByTestId("settings-name").fill("  Grace   Hopper  ");
    await page.getByTestId("settings-email").fill("  grace@example.com  ");
    await page.getByTestId("settings-theme").selectOption("dark");
    await page.getByTestId("settings-font-size").fill(" 18 ");
    await page.getByTestId("settings-notifications").uncheck();
    await page.getByTestId("save-settings").click();
    await expectVisible(page, "error-name", false);
    await expectVisible(page, "error-email", false);
    await expectVisible(page, "error-font-size", false);
    await expectVisible(page, "dirty", false);
    await expectVisible(page, "save-status", true);
    await expectText(page, "save-status", "Saved");
    await expectValue(page, "settings-name", "Grace Hopper");
    await expectValue(page, "settings-email", "grace@example.com");
    await expectValue(page, "settings-theme", "dark");
    await expectValue(page, "settings-font-size", "18");
    await expectChecked(page, "settings-notifications", false);
    const stored = await page.evaluate(() => JSON.parse(window.localStorage.getItem("settings-v1")));
    if (
      !stored ||
      stored.name !== "Grace Hopper" ||
      stored.email !== "grace@example.com" ||
      stored.theme !== "dark" ||
      stored.fontSize !== 18 ||
      typeof stored.fontSize !== "number" ||
      stored.notifications !== false
    ) {
      throw new Error(`stored settings mismatch: ${JSON.stringify(stored)}`);
    }

    await page.getByTestId("settings-font-size").fill("19");
    await expectVisible(page, "dirty", true);
    await expectVisible(page, "save-status", false);
    await page.getByTestId("settings-email").fill("bad");
    await page.getByTestId("save-settings").click();
    await expectVisible(page, "save-status", false);
    await expectVisible(page, "dirty", true);
    await expectText(page, "error-email", "Email is invalid");
    await page.getByTestId("settings-email").fill("grace@example.com");
    await page.getByTestId("save-settings").click();
    await expectVisible(page, "save-status", true);
    await expectVisible(page, "dirty", false);
    await expectVisible(page, "error-email", false);
  } finally {
    await context.close();
  }
}

async function scenarioPersistence() {
  const { context, page } = await openPage();
  try {
    await page.getByTestId("settings-name").fill("  Lin  ");
    await page.getByTestId("settings-email").fill(" lin@example.com ");
    await page.getByTestId("settings-theme").selectOption("light");
    await page.getByTestId("settings-font-size").fill("14");
    await page.getByTestId("settings-notifications").uncheck();
    await page.getByTestId("save-settings").click();
    await expectVisible(page, "save-status", true);
    await page.reload({ waitUntil: "load" });
    await expectValue(page, "settings-name", "Lin");
    await expectValue(page, "settings-email", "lin@example.com");
    await expectValue(page, "settings-theme", "light");
    await expectValue(page, "settings-font-size", "14");
    await expectChecked(page, "settings-notifications", false);
    await expectVisible(page, "dirty", false);
    await expectVisible(page, "save-status", false);
    await expectVisible(page, "error-name", false);
    await page.getByTestId("settings-name").fill("Temp");
    await expectVisible(page, "dirty", true);
    await page.getByTestId("reset-changes").click();
    await expectValue(page, "settings-name", "Lin");
    await expectVisible(page, "dirty", false);

    for (const bad of [
      "{bad",
      "[]",
      JSON.stringify({ name: 5, email: " x ", theme: "neon", fontSize: 99, notifications: 0 })
    ]) {
      await page.evaluate((value) => window.localStorage.setItem("settings-v1", value), bad);
      await page.reload({ waitUntil: "load" });
      await expectDefaults(page);
      await expectVisible(page, "dirty", false);
      await expectVisible(page, "save-status", false);
    }

    await page.evaluate(() =>
      window.localStorage.setItem(
        "settings-v1",
        JSON.stringify({
          name: "  Ada   Lovelace ",
          email: "bad",
          theme: " DARK ",
          fontSize: "20",
          notifications: "yes"
        })
      )
    );
    await page.reload({ waitUntil: "load" });
    await expectValue(page, "settings-name", "Ada Lovelace");
    await expectValue(page, "settings-email", "ada@example.com");
    await expectValue(page, "settings-theme", "dark");
    await expectValue(page, "settings-font-size", "20");
    await expectChecked(page, "settings-notifications", true);
    await expectVisible(page, "dirty", false);

    await page.evaluate(() =>
      window.localStorage.setItem(
        "settings-v1",
        JSON.stringify({
          name: "   ",
          email: "ok@example.com",
          theme: "System",
          fontSize: "12",
          notifications: false
        })
      )
    );
    await page.reload({ waitUntil: "load" });
    await expectValue(page, "settings-name", "Ada Lovelace");
    await expectValue(page, "settings-email", "ok@example.com");
    await expectValue(page, "settings-theme", "system");
    await expectValue(page, "settings-font-size", "12");
    await expectChecked(page, "settings-notifications", false);
    await expectVisible(page, "dirty", false);

    await page.evaluate(() =>
      window.localStorage.setItem(
        "settings-v1",
        JSON.stringify({ name: "x".repeat(41), email: "ok2@example.com" })
      )
    );
    await page.reload({ waitUntil: "load" });
    await expectValue(page, "settings-name", "Ada Lovelace");
    await expectValue(page, "settings-email", "ok2@example.com");
    await expectValue(page, "settings-theme", "system");
    await expectValue(page, "settings-font-size", "16");
    await expectChecked(page, "settings-notifications", true);
  } finally {
    await context.close();
  }
}

async function scenarioScreenshot() {
  const { context, page } = await openPage();
  try {
    await page.getByTestId("settings-name").fill("Grace Hopper");
    await page.getByTestId("settings-email").fill("grace@example.com");
    await page.getByTestId("settings-theme").selectOption("dark");
    await page.getByTestId("settings-font-size").fill("18");
    await page.getByTestId("save-settings").click();
    await expectVisible(page, "save-status", true);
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
  const context = await browser.newContext({ viewport: { width: 900, height: 820 } });
  const page = await context.newPage();
  const errors = [];
  await page.goto(baseUrl, { waitUntil: "load" });
  for (const action of [
    () => page.getByTestId("settings-name").fill("Grace Hopper"),
    () => page.getByTestId("settings-email").fill("grace@example.com"),
    () => page.getByTestId("settings-theme").selectOption("dark"),
    () => page.getByTestId("settings-font-size").fill("18"),
    () => page.getByTestId("save-settings").click()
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
      name: (document.querySelector('[data-testid="settings-name"]') || {}).value || "",
      theme: (document.querySelector('[data-testid="settings-theme"]') || {}).value || "",
      fontSize: (document.querySelector('[data-testid="settings-font-size"]') || {}).value || "",
      savedVisible: !document.querySelector('[data-testid="save-status"]').hidden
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
      ["dirty_and_reset", scenarioDirtyAndReset],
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
