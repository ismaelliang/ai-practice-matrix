(function () {
  "use strict";

  const menuLib = window.ActionMenu;
  const button = document.querySelector('[data-testid="menu-button"]');
  const menu = document.querySelector('[data-testid="menu"]');
  const status = document.querySelector('[data-testid="status"]');

  button.addEventListener("click", function () {
    menu.hidden = !menu.hidden;
  });

  menuLib.ITEMS.forEach(function (item) {
    const element = document.querySelector('[data-testid="menu-item-' + item.id + '"]');
    element.addEventListener("click", function () {
      status.textContent = menuLib.actionStatus(item.label);
      menu.hidden = true;
    });
  });
})();
