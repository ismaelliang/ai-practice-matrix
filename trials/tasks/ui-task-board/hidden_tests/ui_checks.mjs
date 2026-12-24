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
  const context = await browser.newContext({ viewport: { width: 980, height: 860 } });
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

function cssAttr(value) {
  return String(value).replace(/\\/g, "\\\\").replace(/"/g, '\\"');
}

function rowByTitle(page, title) {
  return page.locator(`[data-testid="task-row"][data-title="${cssAttr(title)}"]`);
}

async function rowTitles(page) {
  return page
    .getByTestId("task-row")
    .evaluateAll((rows) => rows.map((row) => row.getAttribute("data-title")));
}

function expectEqual(actual, expected, label) {
  const a = JSON.stringify(actual);
  const b = JSON.stringify(expected);
  if (a !== b) throw new Error(`${label}: expected ${b} got ${a}`);
}

async function addTask(page, title, priority = "medium") {
  await page.getByTestId("task-title").fill(title);
  await page.getByTestId("priority-select").selectOption(priority);
  await page.getByTestId("add-task").click();
}

async function scenarioInitial() {
  const { context, page } = await openPage();
  try {
    await expectVisible(page, "empty-state", true);
    await expectText(page, "empty-state", "No tasks yet");
    await expectText(page, "active-count", "0 active");
    await expectText(page, "completed-count", "0 completed");
    await expectDisabled(page, "clear-completed", true);
    await expectVisible(page, "form-error", false);
    expectEqual(await rowTitles(page), [], "initial rows");
  } finally {
    await context.close();
  }
}

async function scenarioValidationAndAdd() {
  const { context, page } = await openPage();
  try {
    await page.getByTestId("add-task").click();
    await expectVisible(page, "form-error", true);
    await expectText(page, "form-error", "Title is required");
    expectEqual(await rowTitles(page), [], "after empty submit");

    await page.getByTestId("task-title").fill("   ");
    await page.getByTestId("add-task").click();
    await expectText(page, "form-error", "Title is required");

    const longTitle = "a".repeat(41);
    await page.getByTestId("task-title").fill(longTitle);
    await page.getByTestId("add-task").click();
    await expectText(page, "form-error", "Title is too long");
    expectEqual(await rowTitles(page), [], "after long title");
    const retained = await page.getByTestId("task-title").inputValue();
    if (retained !== longTitle) throw new Error("invalid title input was not preserved");

    const forty = "b".repeat(40);
    await page.getByTestId("task-title").fill(forty);
    await page.getByTestId("add-task").click();
    await expectVisible(page, "form-error", false);
    expectEqual(await rowTitles(page), [forty], "after valid add");
    const fortyRow = rowByTitle(page, forty);
    await expectText(page, "task-priority", "Medium");
    await expectText(page, "toggle-task", "Complete");
    const hasDone = await fortyRow.evaluate((el) => el.classList.contains("done"));
    if (hasDone) throw new Error("new task should not be done");
    if ((await page.getByTestId("task-title").inputValue()) !== "") {
      throw new Error("title input not cleared after add");
    }

    await addTask(page, "  Pay   rent  ", "high");
    expectEqual(await rowTitles(page), ["Pay rent", forty], "after second add");
    const payRow = rowByTitle(page, "Pay rent");
    const priorityText = await payRow.getByTestId("task-priority").textContent();
    if ((priorityText || "").trim() !== "High") throw new Error("priority label not High");

    await page.getByTestId("task-title").fill("pay   RENT");
    await page.getByTestId("add-task").click();
    await expectVisible(page, "form-error", true);
    await expectText(page, "form-error", "Task already exists");
    expectEqual(await rowTitles(page), ["Pay rent", forty], "after duplicate");
    if ((await page.getByTestId("task-title").inputValue()) !== "pay   RENT") {
      throw new Error("duplicate input not preserved");
    }

    await page.getByTestId("task-title").fill("Walk dog");
    await page.getByTestId("priority-select").selectOption("low");
    await page.getByTestId("task-title").press("Enter");
    await expectVisible(page, "form-error", false);
    expectEqual(await rowTitles(page), ["Pay rent", forty, "Walk dog"], "after enter add");
    if ((await page.getByTestId("priority-select").inputValue()) !== "medium") {
      throw new Error("priority select not reset to medium");
    }
    await expectText(page, "active-count", "3 active");
  } finally {
    await context.close();
  }
}

async function scenarioSortAndFilter() {
  const { context, page } = await openPage();
  try {
    await addTask(page, "Alpha", "high");
    await addTask(page, "beta", "medium");
    await addTask(page, "Gamma", "high");
    await addTask(page, "delta", "low");
    await addTask(page, "Epsilon", "medium");
    expectEqual(
      await rowTitles(page),
      ["Alpha", "Gamma", "beta", "Epsilon", "delta"],
      "default priority order"
    );
    await page.getByTestId("sort-select").selectOption("title");
    expectEqual(
      await rowTitles(page),
      ["Alpha", "beta", "delta", "Epsilon", "Gamma"],
      "title order"
    );
    await page.getByTestId("sort-select").selectOption("created");
    expectEqual(
      await rowTitles(page),
      ["Alpha", "beta", "Gamma", "delta", "Epsilon"],
      "created order"
    );
    await page.getByTestId("sort-select").selectOption("priority");

    await rowByTitle(page, "beta").getByTestId("toggle-task").click();
    await expectText(page, "active-count", "4 active");
    await expectText(page, "completed-count", "1 completed");
    await expectDisabled(page, "clear-completed", false);
    const betaRow = rowByTitle(page, "beta");
    const doneClass = await betaRow.evaluate((el) => el.classList.contains("done"));
    if (!doneClass) throw new Error("toggled row missing done class");
    const doneToggleText = (await betaRow.getByTestId("toggle-task").textContent() || "").trim();
    if (doneToggleText !== "Undo") {
      throw new Error(`done toggle text expected "Undo" got ${JSON.stringify(doneToggleText)}`);
    }

    await page.getByTestId("filter-select").selectOption("active");
    expectEqual(
      await rowTitles(page),
      ["Alpha", "Gamma", "Epsilon", "delta"],
      "active filter"
    );
    await page.getByTestId("filter-select").selectOption("completed");
    expectEqual(await rowTitles(page), ["beta"], "completed filter");
    await expectVisible(page, "empty-state", false);
    await page.getByTestId("filter-select").selectOption("all");
    expectEqual(
      await rowTitles(page),
      ["Alpha", "Gamma", "beta", "Epsilon", "delta"],
      "all filter"
    );
  } finally {
    await context.close();
  }
}

async function scenarioDeleteAndClear() {
  const { context, page } = await openPage();
  try {
    await addTask(page, "A", "high");
    await addTask(page, "B", "medium");
    await addTask(page, "C", "low");
    await rowByTitle(page, "A").getByTestId("toggle-task").click();
    await rowByTitle(page, "C").getByTestId("toggle-task").click();
    await expectText(page, "active-count", "1 active");
    await expectText(page, "completed-count", "2 completed");
    const deleteButton = rowByTitle(page, "B").getByTestId("delete-task");
    const aria = await deleteButton.getAttribute("aria-label");
    if (aria !== "Delete B") throw new Error(`delete aria-label expected "Delete B" got ${JSON.stringify(aria)}`);
    await deleteButton.click();
    expectEqual(await rowTitles(page), ["A", "C"], "after delete");
    await page.getByTestId("clear-completed").click();
    expectEqual(await rowTitles(page), [], "after clear completed");
    await expectVisible(page, "empty-state", true);
    await expectText(page, "empty-state", "No tasks yet");
    await expectText(page, "active-count", "0 active");
    await expectText(page, "completed-count", "0 completed");
    await expectDisabled(page, "clear-completed", true);
    const stored = await page.evaluate(() => window.localStorage.getItem("task-board-v1"));
    if (JSON.parse(stored).length !== 0) throw new Error("storage not empty after clear");
  } finally {
    await context.close();
  }
}

async function scenarioEmptyStateVariants() {
  const { context, page } = await openPage();
  try {
    await addTask(page, "Solo", "medium");
    await page.getByTestId("filter-select").selectOption("completed");
    await expectVisible(page, "empty-state", true);
    await expectText(page, "empty-state", "No completed tasks");
    expectEqual(await rowTitles(page), [], "completed empty rows");
    await page.getByTestId("filter-select").selectOption("active");
    expectEqual(await rowTitles(page), ["Solo"], "active rows");
    await rowByTitle(page, "Solo").getByTestId("toggle-task").click();
    await expectVisible(page, "empty-state", true);
    await expectText(page, "empty-state", "No active tasks");
    expectEqual(await rowTitles(page), [], "active empty rows");
    await page.getByTestId("filter-select").selectOption("all");
    expectEqual(await rowTitles(page), ["Solo"], "all after toggle");
    await rowByTitle(page, "Solo").getByTestId("toggle-task").click();
    await page.getByTestId("filter-select").selectOption("completed");
    await expectVisible(page, "empty-state", true);
    await expectText(page, "empty-state", "No completed tasks");
  } finally {
    await context.close();
  }
}

async function scenarioPersistence() {
  const { context, page } = await openPage();
  try {
    await addTask(page, "Buy milk", "high");
    await addTask(page, "Stretch", "low");
    await rowByTitle(page, "Buy milk").getByTestId("toggle-task").click();
    await page.reload({ waitUntil: "load" });
    expectEqual(await rowTitles(page), ["Buy milk", "Stretch"], "reloaded rows");
    await expectText(page, "active-count", "1 active");
    await expectText(page, "completed-count", "1 completed");
    const doneClass = await rowByTitle(page, "Buy milk").evaluate((el) => el.classList.contains("done"));
    if (!doneClass) throw new Error("reloaded done task lost done class");
    const ids = await page
      .getByTestId("task-row")
      .evaluateAll((rows) => rows.map((row) => row.getAttribute("data-id")));
    expectEqual(ids, ["1", "2"], "reloaded ids");

    await page.evaluate(() => window.localStorage.setItem("task-board-v1", "{not json"));
    await page.reload({ waitUntil: "load" });
    expectEqual(await rowTitles(page), [], "corrupt storage rows");
    await expectText(page, "empty-state", "No tasks yet");

    const mixed = [
      { id: 2, title: "  Buy   milk ", priority: "high", done: false },
      { id: 2, title: "Duplicate", priority: "low", done: false },
      { id: 0, title: "Bad id", priority: "low", done: false },
      { id: 3, title: "   ", priority: "low", done: false },
      { id: 4, title: "Bad priority", priority: "urgent", done: false },
      { id: 5, title: "Bad done", priority: "low", done: "yes" },
      { id: 6, title: "Valid low", priority: "low", done: true },
      { id: 7, title: "x".repeat(41), priority: "low", done: false },
      "junk",
      null
    ];
    await page.evaluate((data) => {
      window.localStorage.setItem("task-board-v1", JSON.stringify(data));
    }, mixed);
    await page.reload({ waitUntil: "load" });
    expectEqual(await rowTitles(page), ["Buy milk", "Valid low"], "mixed storage rows");
    await expectText(page, "active-count", "1 active");
    await expectText(page, "completed-count", "1 completed");
    const loaded = await page
      .getByTestId("task-row")
      .evaluateAll((rows) => rows.map((row) => row.getAttribute("data-id")));
    expectEqual(loaded, ["2", "6"], "mixed storage ids");

    await page.getByTestId("task-title").fill("buy MILK");
    await page.getByTestId("add-task").click();
    await expectText(page, "form-error", "Task already exists");
    await addTask(page, "Fresh", "medium");
    const freshIds = await page
      .getByTestId("task-row")
      .evaluateAll((rows) =>
        rows.map((row) => [row.getAttribute("data-title"), row.getAttribute("data-id")])
      );
    const fresh = freshIds.find((entry) => entry[0] === "Fresh");
    if (!fresh || fresh[1] !== "7") throw new Error(`new id expected 7 got ${JSON.stringify(fresh)}`);
  } finally {
    await context.close();
  }
}

async function scenarioIdReuseAfterDelete() {
  const { context, page } = await openPage();
  try {
    await addTask(page, "A", "high");
    await addTask(page, "B", "medium");
    await addTask(page, "C", "low");
    const ids = await page
      .getByTestId("task-row")
      .evaluateAll((rows) => rows.map((row) => row.getAttribute("data-id")));
    expectEqual(ids, ["1", "2", "3"], "initial ids");
    await page
      .locator('[data-testid="task-row"][data-id="3"]')
      .getByTestId("delete-task")
      .click();
    expectEqual(await rowTitles(page), ["A", "B"], "after deleting highest id");
    await addTask(page, "D", "low");
    const after = await page
      .getByTestId("task-row")
      .evaluateAll((rows) =>
        rows.map((row) => [row.getAttribute("data-title"), row.getAttribute("data-id")])
      );
    const dRow = after.find((entry) => entry[0] === "D");
    if (!dRow || dRow[1] !== "3") {
      throw new Error(`new id after deleting highest should be 3, got ${JSON.stringify(dRow)}`);
    }
  } finally {
    await context.close();
  }
}

async function scenarioScreenshot() {
  const { context, page } = await openPage();
  try {
    await addTask(page, "Write report", "high");
    await addTask(page, "Review PR", "medium");
    await addTask(page, "Water plants", "low");
    await rowByTitle(page, "Review PR").getByTestId("toggle-task").click();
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
  const context = await browser.newContext({ viewport: { width: 980, height: 860 } });
  const page = await context.newPage();
  const errors = [];
  await page.goto(baseUrl, { waitUntil: "load" });
  for (const action of [
    async () => {
      await page.getByTestId("task-title").fill("Write report");
      await page.getByTestId("priority-select").selectOption("high");
      await page.getByTestId("add-task").click();
    },
    async () => {
      await page.getByTestId("task-title").fill("Review PR");
      await page.getByTestId("add-task").click();
    },
    async () => page.getByTestId("toggle-task").first().click()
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
      rows: Array.from(document.querySelectorAll('[data-testid="task-row"]')).map((row) => row.getAttribute("data-title")),
      active: (document.querySelector('[data-testid="active-count"]') || {}).textContent || "",
      completed: (document.querySelector('[data-testid="completed-count"]') || {}).textContent || ""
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
      ["sort_and_filter", scenarioSortAndFilter],
      ["delete_and_clear", scenarioDeleteAndClear],
      ["empty_state_variants", scenarioEmptyStateVariants],
      ["persistence", scenarioPersistence],
      ["id_reuse_after_delete", scenarioIdReuseAfterDelete],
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
