(function () {
  "use strict";

  const board = window.TaskBoard;
  const state = { tasks: [], filter: "all", sort: "priority", nextId: 1 };

  function render() {
    const list = document.querySelector('[data-testid="task-list"]');
    list.innerHTML = "";
    board.visibleTasks(state.tasks, state.filter, state.sort).forEach(function (task) {
      const row = document.createElement("li");
      row.className = "task-row";
      row.dataset.testid = "task-row";
      row.dataset.id = String(task.id);
      row.dataset.title = task.title;
      const text = document.createElement("span");
      text.className = "task-text";
      text.dataset.testid = "task-text";
      text.textContent = task.title;
      row.append(text);
      list.append(row);
    });
  }

  document.querySelector('[data-testid="task-form"]').addEventListener("submit", function (event) {
    event.preventDefault();
    const input = document.querySelector('[data-testid="task-title"]');
    const priority = document.querySelector('[data-testid="priority-select"]').value;
    const title = board.normalizeTitle(input.value);
    if (!title) return;
    state.tasks.push({ id: state.nextId++, title: title, priority: priority, done: false });
    input.value = "";
    render();
  });

  render();
})();
