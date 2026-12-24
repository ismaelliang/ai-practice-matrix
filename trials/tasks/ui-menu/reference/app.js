(function () {
  "use strict";

  const menuLib = window.ActionMenu;
  const button = document.querySelector('[data-testid="menu-button"]');
  const menu = document.querySelector('[data-testid="menu"]');
  const status = document.querySelector('[data-testid="status"]');
  let isOpen = false;

  const entries = menuLib.ITEMS.map(function (item) {
    return {
      item: item,
      el: document.querySelector('[data-testid="menu-item-' + item.id + '"]')
    };
  });

  function enabledEntries() {
    return entries.filter(function (entry) {
      return !entry.item.disabled;
    });
  }

  function openMenu(focusLast) {
    menu.hidden = false;
    isOpen = true;
    button.setAttribute("aria-expanded", "true");
    const list = enabledEntries();
    const target = focusLast ? list[list.length - 1] : list[0];
    target.el.focus();
  }

  function closeMenu(focusButton) {
    menu.hidden = true;
    isOpen = false;
    button.setAttribute("aria-expanded", "false");
    if (focusButton) {
      button.focus();
    }
  }

  function activate(item) {
    status.textContent = menuLib.actionStatus(item.label);
    closeMenu(true);
  }

  entries.forEach(function (entry) {
    if (entry.item.disabled) {
      entry.el.disabled = true;
      entry.el.setAttribute("aria-disabled", "true");
    } else {
      entry.el.disabled = false;
      entry.el.removeAttribute("aria-disabled");
    }
    entry.el.addEventListener("click", function () {
      if (!isOpen || entry.item.disabled) return;
      activate(entry.item);
    });
  });

  button.addEventListener("click", function () {
    if (isOpen) {
      closeMenu(true);
    } else {
      openMenu(false);
    }
  });

  button.addEventListener("keydown", function (event) {
    if (event.key === "ArrowDown") {
      event.preventDefault();
      if (!isOpen) openMenu(false);
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      if (!isOpen) openMenu(true);
    }
  });

  menu.addEventListener("keydown", function (event) {
    if (!isOpen) return;
    const list = enabledEntries();
    let index = -1;
    for (let i = 0; i < list.length; i += 1) {
      if (list[i].el === document.activeElement) {
        index = i;
        break;
      }
    }
    if (event.key === "ArrowDown") {
      event.preventDefault();
      list[(index + 1 + list.length) % list.length].el.focus();
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      list[(index - 1 + list.length) % list.length].el.focus();
    } else if (event.key === "Home") {
      event.preventDefault();
      list[0].el.focus();
    } else if (event.key === "End") {
      event.preventDefault();
      list[list.length - 1].el.focus();
    } else if (event.key === "Escape") {
      event.preventDefault();
      closeMenu(true);
    } else if (event.key === "Enter" || event.key === " ") {
      if (index >= 0) {
        event.preventDefault();
        activate(list[index].item);
      }
    } else if (event.key.length === 1 && /[A-Za-z0-9]/.test(event.key)) {
      const char = event.key.toLowerCase();
      const start = index < 0 ? -1 : index;
      for (let step = 1; step <= list.length; step += 1) {
        const candidate = list[(start + step + list.length) % list.length];
        if (candidate.item.label.toLowerCase().startsWith(char)) {
          event.preventDefault();
          candidate.el.focus();
          break;
        }
      }
    }
  });

  document.addEventListener("click", function (event) {
    if (!isOpen) return;
    if (menu.contains(event.target) || button.contains(event.target)) return;
    closeMenu(false);
  });
})();
