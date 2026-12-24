# Task board UI

This repository is a small static task board (`index.html`, `styles.css`, `board.js`,
`app.js`). The seed renders a basic in-memory list, but form validation, completion,
filtering, sorting, counters, clear-completed and persistence are missing or incomplete.

Implement the behaviour below in `board.js` and `app.js`. Do not modify files under
`tests/`. Existing unit tests (run with `make check`) cover `normalizeTitle` and
`priorityRank`; keep them passing.

## Helpers and data model

- `board.js` stays loadable by Node (`module.exports`) and by the browser
  (`window.TaskBoard`).
- A task is `{id, title, priority, done}`: `id` is a positive integer, `title` is a
  normalized string, `priority` is `"low"`, `"medium"` or `"high"`, `done` is boolean.
- `normalizeTitle(text)` trims the string and collapses every run of whitespace to one
  space. Display titles normalized; duplicate detection compares normalized titles
  case-insensitively.
- `priorityRank`: high=2, medium=1, low=0.
- New task id is `max(existing ids, 0) + 1`.

## DOM contract

- Form `[data-testid="task-form"]` with title input `[data-testid="task-title"]`,
  priority select `[data-testid="priority-select"]` (options `low`, `medium`, `high`;
  default `medium`), submit button `[data-testid="add-task"]`, and error element
  `[data-testid="form-error"]` (hidden when there is no error).
- Table/list `[data-testid="task-list"]` with one row per visible task:
  `<li data-testid="task-row" data-id="<id>" data-title="<normalized title>">`.
  Each row contains:
  - the title in `[data-testid="task-text"]`,
  - priority label `[data-testid="task-priority"]` with text `High`, `Medium` or `Low`,
  - toggle button `[data-testid="toggle-task"]` with text `Complete` when active and
    `Undo` when done,
  - delete button `[data-testid="delete-task"]` with accessible name
    `Delete <title>` (`aria-label`) and text `Delete`.
  Completed rows also have CSS class `done`; active rows do not.
- Controls: filter select `[data-testid="filter-select"]` (options `all`, `active`,
  `completed`, default `all`), sort select `[data-testid="sort-select"]` (options
  `priority`, `title`, `created`, default `priority`), counters
  `[data-testid="active-count"]` text `<n> active` and
  `[data-testid="completed-count"]` text `<n> completed` (counts over all tasks, not
  just the filtered view), clear button `[data-testid="clear-completed"]` (disabled when
  there are no completed tasks), and empty state `[data-testid="empty-state"]`.
- Empty state is visible exactly when no rows match the current filter; its text is
  `No tasks yet` for `all`, `No active tasks` for `active`, and `No completed tasks`
  for `completed`.

## Behaviour

- Submitting the form (click or Enter in the title input) normalizes the title and
  validates in this order:
  1. empty normalized title -> error `Title is required`;
  2. more than 40 characters -> error `Title is too long`;
  3. normalized title equal ignoring case to any existing task's title -> error
     `Task already exists`.
  On error show `[data-testid="form-error"]` with that exact text, keep the title input
  value, and add nothing. On success hide the error, append the task with the selected
  priority and `done=false`, clear the title input, reset priority to `medium`, save and
  re-render.
- Toggle flips `done`, saves and re-renders. Delete removes the task, saves and
  re-renders. Clear-completed removes all done tasks (when enabled), saves and
  re-renders.
- Visible rows = filter tasks by `all` (everything), `active` (`done == false`) or
  `completed` (`done == true`), then sort:
  - `priority`: priority rank descending, ties by id ascending;
  - `title`: case-insensitive title ascending, ties by id ascending;
  - `created`: id ascending.
- Persistence: save the ordered task array as JSON in `localStorage` under key
  `task-board-v1` after every add/toggle/delete/clear. On load, ignore invalid JSON or
  a non-array value (start empty); for array entries, ignore non-objects and entries
  whose `id` is not a positive integer, whose `title` is not a string or is empty after
  normalization or longer than 40 characters, whose `priority` is not one of the three
  values, or whose `done` is not a boolean. Ignore later entries with a duplicate `id`
  (the first valid entry wins). Valid loaded tasks keep their id, normalized title,
  priority and done flag.

The page must work when served over `http://127.0.0.1` from a static file server.
