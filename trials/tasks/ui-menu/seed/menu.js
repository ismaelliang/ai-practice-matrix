(function (root, factory) {
  if (typeof module === "object" && module.exports) {
    module.exports = factory();
  } else {
    root.ActionMenu = factory();
  }
})(typeof self !== "undefined" ? self : this, function () {
  const ITEMS = [
    { id: "new", label: "New", disabled: false },
    { id: "open", label: "Open", disabled: false },
    { id: "save", label: "Save", disabled: false },
    { id: "archive", label: "Archive", disabled: true },
    { id: "delete", label: "Delete", disabled: false }
  ];

  function actionStatus(label) {
    return "Last action: " + label;
  }

  function enabledItems(items) {
    return items.filter(function (item) {
      return !item.disabled;
    });
  }

  return {
    ITEMS: ITEMS,
    actionStatus: actionStatus,
    enabledItems: enabledItems
  };
});
