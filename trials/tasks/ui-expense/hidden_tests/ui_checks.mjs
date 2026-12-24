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
  const context = await browser.newContext({ viewport: { width: 1120, height: 860 } });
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

async function expectDisabled(page, testid, expected) {
  const locator = page.getByTestId(testid);
  if ((await locator.count()) === 0) throw new Error(`missing element [data-testid="${testid}"]`);
  const disabled = await locator.isDisabled();
  if (disabled !== expected) {
    throw new Error(`[data-testid="${testid}"] disabled expected ${expected} got ${disabled}`);
  }
}

function expectEqual(actual, expected, label) {
  const a = JSON.stringify(actual);
  const b = JSON.stringify(expected);
  if (a !== b) throw new Error(`${label}: expected ${b} got ${a}`);
}

async function rowIds(page) {
  return page
    .getByTestId("expense-row")
    .evaluateAll((rows) => rows.map((row) => row.getAttribute("data-id")));
}

async function addExpense(page, date, amount, category = "food", note = "", useEnter = false) {
  await page.getByTestId("expense-date").fill(date);
  await page.getByTestId("expense-amount").fill(String(amount));
  await page.getByTestId("expense-category").selectOption(category);
  await page.getByTestId("expense-note").fill(note);
  if (useEnter) {
    await page.getByTestId("expense-amount").press("Enter");
  } else {
    await page.getByTestId("add-expense").click();
  }
}

async function scenarioInitial() {
  const { context, page } = await openPage();
  try {
    await expectVisible(page, "empty-state", true);
    await expectText(page, "empty-state", "No expenses yet");
    await expectText(page, "expense-count", "0 expenses");
    await expectText(page, "total-amount", "$0.00");
    await expectDisabled(page, "clear-all", true);
    await expectVisible(page, "form-error", false);
    expectEqual(await rowIds(page), [], "initial rows");
  } finally {
    await context.close();
  }
}

async function scenarioValidationAndAdd() {
  const { context, page } = await openPage();
  try {
    for (const badDate of ["2026-2-3", "2025-02-29", "2026-13-01", "2026-04-31", "2026-00-10"]) {
      await addExpense(page, badDate, "12.50");
      await expectVisible(page, "form-error", true);
      await expectText(page, "form-error", "Invalid date");
    }
    expectEqual(await rowIds(page), [], "after invalid dates");
    const keptDate = await page.getByTestId("expense-date").inputValue();
    if (keptDate !== "2026-00-10") throw new Error("invalid date input not preserved");

    for (const badAmount of ["", "0", "0.00", ".50", "1.", "1.234", "-5", "1,000", "abc", "$ 12.50"]) {
      await addExpense(page, "2024-02-29", badAmount);
      await expectVisible(page, "form-error", true);
      await expectText(page, "form-error", "Invalid amount");
    }
    expectEqual(await rowIds(page), [], "after invalid amounts");

    await addExpense(page, "2024-02-29", "12.50", "food", "x".repeat(31));
    await expectVisible(page, "form-error", true);
    await expectText(page, "form-error", "Note is too long");
    expectEqual(await rowIds(page), [], "after long note");

    await addExpense(page, "2024-02-29", "$12.5", "transport", "  Lunch   with team ");
    await expectVisible(page, "form-error", false);
    expectEqual(await rowIds(page), ["1"], "after valid add");
    await expectText(page, "row-date", "2024-02-29");
    await expectText(page, "row-category", "Transport");
    await expectText(page, "row-note", "Lunch with team");
    await expectText(page, "row-amount", "$12.50");
    await expectText(page, "expense-count", "1 expense");
    await expectText(page, "total-amount", "$12.50");
    if ((await page.getByTestId("expense-amount").inputValue()) !== "") {
      throw new Error("amount input not cleared");
    }
    if ((await page.getByTestId("expense-note").inputValue()) !== "") {
      throw new Error("note input not cleared");
    }
    if ((await page.getByTestId("expense-date").inputValue()) !== "2024-02-29") {
      throw new Error("date input should be kept");
    }
    if ((await page.getByTestId("expense-category").inputValue()) !== "food") {
      throw new Error("category not reset to food");
    }

    await addExpense(page, "2024-02-29", "12.50", "transport", "lunch WITH team");
    await expectVisible(page, "form-error", true);
    await expectText(page, "form-error", "Expense already exists");
    expectEqual(await rowIds(page), ["1"], "after duplicate");
    if ((await page.getByTestId("expense-note").inputValue()) !== "lunch WITH team") {
      throw new Error("duplicate note input not preserved");
    }

    await addExpense(page, "2026-01-05", "01.50", "food", "", true);
    await expectVisible(page, "form-error", false);
    expectEqual(await rowIds(page), ["2", "1"], "after second add");
    await expectText(page, "expense-count", "2 expenses");
    await expectText(page, "total-amount", "$14.00");
  } finally {
    await context.close();
  }
}

async function scenarioSortFilterSummary() {
  const { context, page } = await openPage();
  try {
    await addExpense(page, "2026-01-05", "12.50", "food", "Lunch");
    await addExpense(page, "2026-01-07", "100", "transport", "Train");
    await addExpense(page, "2026-01-05", "7.25", "books", "Book");
    await addExpense(page, "2026-01-06", "12.50", "food", "Snack");
    await addExpense(page, "2026-01-07", "3", "food", "Coffee");
    expectEqual(await rowIds(page), ["2", "5", "4", "1", "3"], "date-desc default");
    await expectText(page, "expense-count", "5 expenses");
    await expectText(page, "total-amount", "$135.25");
    await page.getByTestId("sort-select").selectOption("amount-desc");
    expectEqual(await rowIds(page), ["2", "1", "4", "3", "5"], "amount-desc");
    await page.getByTestId("sort-select").selectOption("amount-asc");
    expectEqual(await rowIds(page), ["5", "3", "1", "4", "2"], "amount-asc");
    await page.getByTestId("sort-select").selectOption("date-asc");
    expectEqual(await rowIds(page), ["1", "3", "4", "2", "5"], "date-asc");
    await page.getByTestId("sort-select").selectOption("date-desc");

    await page.getByTestId("category-filter").selectOption("food");
    expectEqual(await rowIds(page), ["5", "4", "1"], "food filter");
    await expectText(page, "expense-count", "3 expenses");
    await expectText(page, "total-amount", "$28.00");
    await page.getByTestId("category-filter").selectOption("transport");
    expectEqual(await rowIds(page), ["2"], "transport filter");
    await expectText(page, "expense-count", "1 expense");
    await expectText(page, "total-amount", "$100.00");
    await page.getByTestId("category-filter").selectOption("books");
    expectEqual(await rowIds(page), ["3"], "books filter");
    await expectText(page, "expense-count", "1 expense");
    await expectText(page, "total-amount", "$7.25");
    await page.getByTestId("category-filter").selectOption("other");
    expectEqual(await rowIds(page), [], "other filter");
    await expectVisible(page, "empty-state", true);
    await expectText(page, "empty-state", "No matching expenses");
    await expectText(page, "expense-count", "0 expenses");
    await expectText(page, "total-amount", "$0.00");
    await expectDisabled(page, "clear-all", false);
    await page.getByTestId("category-filter").selectOption("all");
    expectEqual(await rowIds(page), ["2", "5", "4", "1", "3"], "all filter");
  } finally {
    await context.close();
  }
}

async function scenarioDeleteAndClear() {
  const { context, page } = await openPage();
  try {
    await addExpense(page, "2026-01-05", "10", "food", "A");
    await addExpense(page, "2026-01-06", "20", "transport", "B");
    await addExpense(page, "2026-01-07", "30", "books", "C");
    expectEqual(await rowIds(page), ["3", "2", "1"], "before delete");
    const aria = await page
      .locator('[data-testid="expense-row"][data-id="2"]')
      .getByTestId("delete-expense")
      .getAttribute("aria-label");
    if (aria !== "Delete expense on 2026-01-06 for $20.00") {
      throw new Error(`delete aria-label mismatch: ${JSON.stringify(aria)}`);
    }
    await page
      .locator('[data-testid="expense-row"][data-id="2"]')
      .getByTestId("delete-expense")
      .click();
    expectEqual(await rowIds(page), ["3", "1"], "after delete");
    await expectText(page, "expense-count", "2 expenses");
    await expectText(page, "total-amount", "$40.00");
    const stored = await page.evaluate(() => JSON.parse(window.localStorage.getItem("expense-log-v1")));
    if (stored.length !== 2) throw new Error("storage not updated after delete");
    await page.getByTestId("clear-all").click();
    expectEqual(await rowIds(page), [], "after clear all");
    await expectVisible(page, "empty-state", true);
    await expectText(page, "empty-state", "No expenses yet");
    await expectText(page, "expense-count", "0 expenses");
    await expectText(page, "total-amount", "$0.00");
    await expectDisabled(page, "clear-all", true);
    const afterClear = await page.evaluate(() => JSON.parse(window.localStorage.getItem("expense-log-v1")));
    if (afterClear.length !== 0) throw new Error("storage not empty after clear");
  } finally {
    await context.close();
  }
}

async function scenarioEmptyStates() {
  const { context, page } = await openPage();
  try {
    await expectVisible(page, "empty-state", true);
    await expectText(page, "empty-state", "No expenses yet");
    await addExpense(page, "2026-01-05", "12.50", "food", "Lunch");
    await page.getByTestId("category-filter").selectOption("other");
    await expectVisible(page, "empty-state", true);
    await expectText(page, "empty-state", "No matching expenses");
    await page.getByTestId("category-filter").selectOption("all");
    await expectVisible(page, "empty-state", false);
    await page.getByTestId("delete-expense").click();
    await expectVisible(page, "empty-state", true);
    await expectText(page, "empty-state", "No expenses yet");
    await expectDisabled(page, "clear-all", true);
  } finally {
    await context.close();
  }
}

async function scenarioPersistence() {
  const { context, page } = await openPage();
  try {
    await addExpense(page, "2026-01-05", "12.50", "food", "Lunch");
    await addExpense(page, "2026-01-07", "100", "transport", "Train");
    await page.reload({ waitUntil: "load" });
    expectEqual(await rowIds(page), ["2", "1"], "reloaded rows");
    await expectText(page, "expense-count", "2 expenses");
    await expectText(page, "total-amount", "$112.50");
    const firstRow = page.locator('[data-testid="expense-row"][data-id="2"]');
    const firstText = (await firstRow.getByTestId("row-note").textContent() || "").trim();
    if (firstText !== "Train") throw new Error(`reloaded note expected Train got ${JSON.stringify(firstText)}`);

    await page.evaluate(() => window.localStorage.setItem("expense-log-v1", "{bad json"));
    await page.reload({ waitUntil: "load" });
    expectEqual(await rowIds(page), [], "corrupt storage rows");
    await expectText(page, "empty-state", "No expenses yet");

    const mixed = [
      { id: 2, date: "2026-02-01", amount_cents: 500, category: "food", note: "  Valid  note " },
      { id: 2, date: "2026-02-02", amount_cents: 999, category: "food", note: "Dup" },
      { id: 0, date: "2026-02-01", amount_cents: 500, category: "food", note: "bad id" },
      { id: 3, date: "2025-02-29", amount_cents: 500, category: "food", note: "bad date" },
      { id: 4, date: "2026-02-01", amount_cents: -5, category: "food", note: "bad amount" },
      { id: 5, date: "2026-02-01", amount_cents: 1.5, category: "food", note: "float amount" },
      { id: 6, date: "2026-02-01", amount_cents: 500, category: "fun", note: "bad cat" },
      { id: 7, date: "2026-02-01", amount_cents: 500, category: "food", note: "x".repeat(31) },
      { id: 8, date: "2026-02-01", amount_cents: 500, category: "food", note: 12 },
      { id: 9, date: "2024-02-29", amount_cents: 123456, category: "books", note: "" },
      { id: 10, date: " 2026-02-01 ", amount_cents: 500, category: "food", note: "spaced date" },
      "junk",
      null
    ];
    await page.evaluate((data) => {
      window.localStorage.setItem("expense-log-v1", JSON.stringify(data));
    }, mixed);
    await page.reload({ waitUntil: "load" });
    expectEqual(await rowIds(page), ["2", "9"], "mixed storage rows");
    await expectText(page, "expense-count", "2 expenses");
    await expectText(page, "total-amount", "$1,239.56");
    const rowId2 = page.locator('[data-testid="expense-row"][data-id="2"]');
    const noteText = (await rowId2.getByTestId("row-note").textContent() || "").trim();
    if (noteText !== "Valid note") throw new Error(`normalized loaded note expected "Valid note" got ${JSON.stringify(noteText)}`);
    const rowId9 = page.locator('[data-testid="expense-row"][data-id="9"]');
    if (await rowId9.getByTestId("delete-expense").getAttribute("aria-label") !== "Delete expense on 2024-02-29 for $1,234.56") {
      throw new Error("loaded row aria-label mismatch");
    }

    await addExpense(page, "2026-02-01", "5", "food", "valid NOTE");
    await expectText(page, "form-error", "Expense already exists");
    await addExpense(page, "2026-03-01", "1", "other", "New");
    await expectVisible(page, "form-error", false);
    expectEqual(await rowIds(page), ["10", "2", "9"], "after load add");
    await expectText(page, "expense-count", "3 expenses");
    await expectText(page, "total-amount", "$1,240.56");
  } finally {
    await context.close();
  }
}

async function scenarioScreenshot() {
  const { context, page } = await openPage();
  try {
    await addExpense(page, "2026-01-05", "12.50", "food", "Lunch");
    await addExpense(page, "2026-01-07", "100", "transport", "Train");
    await addExpense(page, "2026-01-06", "7.25", "books", "Book");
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
  const context = await browser.newContext({ viewport: { width: 1120, height: 860 } });
  const page = await context.newPage();
  const errors = [];
  await page.goto(baseUrl, { waitUntil: "load" });
  const entries = [
    ["2026-01-05", "12.50", "food", "Lunch"],
    ["2026-01-07", "100", "transport", "Train"],
    ["2026-01-06", "7.25", "books", "Book"]
  ];
  for (const [date, amount, category, note] of entries) {
    try {
      await addExpense(page, date, amount, category, note);
    } catch (error) {
      errors.push(String(error.message || error));
    }
  }
  await page.waitForTimeout(150);
  let dom = {};
  try {
    dom = await page.evaluate(() => ({
      title: document.title,
      rows: Array.from(document.querySelectorAll('[data-testid="expense-row"]')).map((row) => row.getAttribute("data-id")),
      count: (document.querySelector('[data-testid="expense-count"]') || {}).textContent || "",
      total: (document.querySelector('[data-testid="total-amount"]') || {}).textContent || ""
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
      ["validation_and_add", scenarioValidationAndAdd],
      ["sort_filter_summary", scenarioSortFilterSummary],
      ["delete_and_clear", scenarioDeleteAndClear],
      ["empty_states", scenarioEmptyStates],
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
