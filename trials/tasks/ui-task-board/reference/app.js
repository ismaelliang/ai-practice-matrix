(function () {
  "use strict";

  const board = window.TaskBoard;
  const STORAGE_KEY = "task-board-v1";
  const state = { tasks: [], filter: "all", sort: "priority", nextId: 1 };

  function loadState() {
    state.tasks = [];
    state.filter = "all";
    state.sort = "priority";
    state.nextId = 1;
    let raw = null;
    try {
      raw = window.localStorage.getItem(STORAGE_KEY);
    } catch (error) {
      return;
    }
    if (!raw) return;
    let data;
    try {
      data = JSON.parse(raw);
    } catch (error) {
      return;
    }
    state.tasks = board.loadTasks(data);
    const maxId = state.tasks.reduce(function (maximum, task) {
      return Math.max(maximum, task.id);
    }, 0);
    state.nextId = maxId + 1;
  }

  function saveState() {
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(state.tasks));
    } catch (error) {
      // Storage unavailable; keep working in memory.
    }
  }

  function priorityLabel(priority) {
    return priority.charAt(0).toUpperCase() + priority.slice(1);
  }

  function emptyText(filter) {
    if (filter === "active") return "No active tasks";
    if (filter === "completed") return "No completed tasks";
    return "No tasks yet";
  }

  function render() {
    const list = document.querySelector('[data-testid="task-list"]');
    list.innerHTML = "";
    const visible = board.visibleTasks(state.tasks, state.filter, state.sort);
    visible.forEach(function (task) {
      const row = document.createElement("li");
      row.className = "task-row" + (task.done ? " done" : "");
      row.dataset.testid = "task-row";
      row.dataset.id = String(task.id);
      row.dataset.title = task.title;

      const text = document.createElement("span");
      text.className = "task-text";
      text.dataset.testid = "task-text";
      text.textContent = task.title;

      const priority = document.createElement("span");
      priority.className = "priority priority-" + task.priority;
      priority.dataset.testid = "task-priority";
      priority.textContent = priorityLabel(task.priority);

      const toggle = document.createElement("button");
      toggle.type = "button";
      toggle.dataset.testid = "toggle-task";
      toggle.textContent = task.done ? "Undo" : "Complete";
      toggle.addEventListener("click", function () {
        task.done = !task.done;
        saveState();
        render();
      });

      const remove = document.createElement("button");
      remove.type = "button";
      remove.dataset.testid = "delete-task";
      remove.textContent = "Delete";
      remove.setAttribute("aria-label", "Delete " + task.title);
      remove.addEventListener("click", function () {
        state.tasks = state.tasks.filter((item) => item.id !== task.id);
        saveState();
        render();
      });

      row.append(text, priority, toggle, remove);
      list.append(row);
    });

    const active = state.tasks.filter((task) => !task.done).length;
    const completed = state.tasks.length - active;
    document.querySelector('[data-testid="active-count"]').textContent = active + " active";
    document.querySelector('[data-testid="completed-count"]').textContent =
      completed + " completed";
    document.querySelector('[data-testid="clear-completed"]').disabled = completed === 0;

    const empty = document.querySelector('[data-testid="empty-state"]');
    empty.textContent = emptyText(state.filter);
    empty.hidden = visible.length > 0;
  }

  function showError(message) {
    const error = document.querySelector('[data-testid="form-error"]');
    error.textContent = message;
    error.hidden = false;
  }

  function clearError() {
    const error = document.querySelector('[data-testid="form-error"]');
    error.textContent = "";
    error.hidden = true;
  }

  function submitForm(event) {
    event.preventDefault();
    const input = document.querySelector('[data-testid="task-title"]');
    const prioritySelect = document.querySelector('[data-testid="priority-select"]');
    const title = board.normalizeTitle(input.value);
    if (!title) {
      showError("Title is required");
      return;
    }
    if (title.length > 40) {
      showError("Title is too long");
      return;
    }
    const lowered = title.toLowerCase();
    const duplicate = state.tasks.some(function (task) {
      return task.title.toLowerCase() === lowered;
    });
    if (duplicate) {
      showError("Task already exists");
      return;
    }
    clearError();
    const nextId =
      state.tasks.reduce(function (maximum, task) {
        return Math.max(maximum, task.id);
      }, 0) + 1;
    state.tasks.push({
      id: nextId,
      title: title,
      priority: prioritySelect.value,
      done: false
    });
    input.value = "";
    prioritySelect.value = "medium";
    saveState();
    render();
  }

  document.querySelector('[data-testid="task-form"]').addEventListener("submit", submitForm);
  document.querySelector('[data-testid="filter-select"]').addEventListener("change", function (event) {
    state.filter = event.target.value;
    render();
  });
  document.querySelector('[data-testid="sort-select"]').addEventListener("change", function (event) {
    state.sort = event.target.value;
    render();
  });
  document.querySelector('[data-testid="clear-completed"]').addEventListener("click", function () {
    state.tasks = state.tasks.filter((task) => !task.done);
    saveState();
    render();
  });

  loadState();
  render();
})();
