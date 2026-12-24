(function () {
  "use strict";

  const helpers = window.SettingsForm;
  const form = document.querySelector('[data-testid="settings-form"]');
  const nameInput = document.querySelector('[data-testid="settings-name"]');
  const emailInput = document.querySelector('[data-testid="settings-email"]');
  const themeSelect = document.querySelector('[data-testid="settings-theme"]');
  const fontInput = document.querySelector('[data-testid="settings-font-size"]');
  const notificationsInput = document.querySelector('[data-testid="settings-notifications"]');

  nameInput.value = helpers.DEFAULTS.name;
  emailInput.value = helpers.DEFAULTS.email;
  themeSelect.value = helpers.DEFAULTS.theme;
  fontInput.value = String(helpers.DEFAULTS.fontSize);
  notificationsInput.checked = helpers.DEFAULTS.notifications;

  form.addEventListener("submit", function (event) {
    event.preventDefault();
  });
})();
