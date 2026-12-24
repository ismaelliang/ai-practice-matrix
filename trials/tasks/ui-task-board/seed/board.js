(function (root, factory) {
  if (typeof module === "object" && module.exports) {
    module.exports = factory();
  } else {
    root.TaskBoard = factory();
  }
})(typeof self !== "undefined" ? self : this, function () {
  const PRIORITIES = ["low", "medium", "high"];

  function normalizeTitle(text) {
    return String(text == null ? "" : text).trim().replace(/\s+/g, " ");
  }

  function priorityRank(priority) {
    if (priority === "high") return 2;
    if (priority === "medium") return 1;
    if (priority === "low") return 0;
    return -1;
  }

  function visibleTasks(tasks, filter, sort) {
    return tasks.slice();
  }

  return {
    PRIORITIES: PRIORITIES,
    normalizeTitle: normalizeTitle,
    priorityRank: priorityRank,
    visibleTasks: visibleTasks
  };
});
