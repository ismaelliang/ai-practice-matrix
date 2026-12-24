const test = require("node:test");
const assert = require("node:assert/strict");

const menu = require("../menu.js");

test("ITEMS order, labels and disabled flag", () => {
  assert.deepEqual(
    menu.ITEMS.map((item) => [item.id, item.label, item.disabled]),
    [
      ["new", "New", false],
      ["open", "Open", false],
      ["save", "Save", false],
      ["archive", "Archive", true],
      ["delete", "Delete", false]
    ]
  );
});

test("actionStatus formats the label", () => {
  assert.equal(menu.actionStatus("New"), "Last action: New");
  assert.equal(menu.actionStatus("Delete"), "Last action: Delete");
});

test("enabledItems skips disabled entries", () => {
  assert.deepEqual(
    menu.enabledItems(menu.ITEMS).map((item) => item.id),
    ["new", "open", "save", "delete"]
  );
});
