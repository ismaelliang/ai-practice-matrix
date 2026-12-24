(function () {
  "use strict";

  const dialog = window.ProfileDialog;
  let profile = { name: dialog.DEFAULTS.name, email: dialog.DEFAULTS.email };

  const backdrop = document.querySelector('[data-testid="dialog-backdrop"]');
  const nameInput = document.querySelector('[data-testid="dialog-name"]');
  const emailInput = document.querySelector('[data-testid="dialog-email"]');

  function renderProfile() {
    document.querySelector('[data-testid="profile-name"]').textContent = profile.name;
    document.querySelector('[data-testid="profile-email"]').textContent = profile.email;
  }

  function close() {
    backdrop.hidden = true;
  }

  document.querySelector('[data-testid="open-dialog"]').addEventListener("click", function () {
    nameInput.value = profile.name;
    emailInput.value = profile.email;
    backdrop.hidden = false;
  });

  document.querySelector('[data-testid="dialog-cancel"]').addEventListener("click", close);

  document.querySelector('[data-testid="dialog-form"]').addEventListener("submit", function (event) {
    event.preventDefault();
    profile = { name: nameInput.value, email: emailInput.value };
    renderProfile();
    close();
  });

  renderProfile();
})();
