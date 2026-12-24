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

  function isValidTask(task) {
    if (!task || typeof task !== "object" || Array.isArray(task)) return false;
    if (!Number.isInteger(task.id) || task.id <= 0) return false;
    if (typeof task.title !== "string") return false;
    const title = normalizeTitle(task.title);
    if (!title || title.length > 40) return false;
    if (PRIORITIES.indexOf(task.priority) === -1) return false;
    if (typeof task.done !== "boolean") return false;
    return true;
  }

  function loadTasks(data) {
    if (!Array.isArray(data)) return [];
    const seen = new Set();
    const tasks = [];
    data.forEach(function (raw) {
      if (!isValidTask(raw)) return;
      if (seen.has(raw.id)) return;
      seen.add(raw.id);
      tasks.push({
        id: raw.id,
        title: normalizeTitle(raw.title),
        priority: raw.priority,
        done: raw.done
      });
    });
    return tasks;
  }

  function filterTasks(tasks, filter) {
    if (filter === "active") return tasks.filter((task) => !task.done);
    if (filter === "completed") return tasks.filter((task) => task.done);
    return tasks.slice();
  }

  function compareTitle(left, right) {
    const a = left.title.toLowerCase();
    const b = right.title.toLowerCase();
    if (a < b) return -1;
    if (a > b) return 1;
    return left.id - right.id;
  }

  function sortTasks(tasks, sort) {
    const copy = tasks.slice();
    if (sort === "title") {
      copy.sort(compareTitle);
    } else if (sort === "created") {
      copy.sort((a, b) => a.id - b.id);
    } else {
      copy.sort((a, b) => {
        const diff = priorityRank(b.priority) - priorityRank(a.priority);
        if (diff !== 0) return diff;
        return a.id - b.id;
      });
    }
    return copy;
  }

  function visibleTasks(tasks, filter, sort) {
    return sortTasks(filterTasks(tasks, filter), sort);
  }

  return {
    PRIORITIES: PRIORITIES,
    normalizeTitle: normalizeTitle,
    priorityRank: priorityRank,
    loadTasks: loadTasks,
    filterTasks: filterTasks,
    sortTasks: sortTasks,
    visibleTasks: visibleTasks
  };
});
