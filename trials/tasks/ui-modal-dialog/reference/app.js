(function () {
  "use strict";

  const helpers = window.ProfileDialog;
  const STORAGE_KEY = "profile-dialog-v1";
  let profile = {
    name: helpers.DEFAULTS.name,
    email: helpers.DEFAULTS.email
  };
  let isOpen = false;

  const backdrop = document.querySelector('[data-testid="dialog-backdrop"]');
  const openButton = document.querySelector('[data-testid="open-dialog"]');
  const form = document.querySelector('[data-testid="dialog-form"]');
  const nameInput = document.querySelector('[data-testid="dialog-name"]');
  const emailInput = document.querySelector('[data-testid="dialog-email"]');
  const errorElement = document.querySelector('[data-testid="dialog-error"]');
  const cancelButton = document.querySelector('[data-testid="dialog-cancel"]');
  const focusables = [nameInput, emailInput, cancelButton, document.querySelector('[data-testid="dialog-save"]')];

  function loadProfile() {
    const defaults = { name: helpers.DEFAULTS.name, email: helpers.DEFAULTS.email };
    let raw = null;
    try {
      raw = window.localStorage.getItem(STORAGE_KEY);
    } catch (error) {
      return defaults;
    }
    if (!raw) return defaults;
    let data;
    try {
      data = JSON.parse(raw);
    } catch (error) {
      return defaults;
    }
    if (!data || typeof data !== "object" || Array.isArray(data)) return defaults;
    if (typeof data.name !== "string" || typeof data.email !== "string") return defaults;
    const name = helpers.normalizeName(data.name);
    const email = data.email.trim();
    if (name.length < 2 || !helpers.isValidEmail(email)) return defaults;
    return { name: name, email: email };
  }

  function saveProfile(value) {
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(value));
    } catch (error) {
      // Storage unavailable; keep working in memory.
    }
  }

  function renderProfile() {
    document.querySelector('[data-testid="profile-name"]').textContent = profile.name;
    document.querySelector('[data-testid="profile-email"]').textContent = profile.email;
  }

  function showError(message) {
    errorElement.textContent = message;
    errorElement.hidden = false;
  }

  function clearError() {
    errorElement.textContent = "";
    errorElement.hidden = true;
  }

  function openDialog() {
    nameInput.value = profile.name;
    emailInput.value = profile.email;
    clearError();
    backdrop.hidden = false;
    isOpen = true;
    nameInput.focus();
  }

  function closeDialog() {
    backdrop.hidden = true;
    isOpen = false;
    clearError();
    openButton.focus();
  }

  openButton.addEventListener("click", openDialog);
  cancelButton.addEventListener("click", closeDialog);
  backdrop.addEventListener("click", function (event) {
    if (event.target === backdrop) {
      closeDialog();
    }
  });

  document.addEventListener("keydown", function (event) {
    if (!isOpen) return;
    if (event.key === "Escape") {
      event.preventDefault();
      closeDialog();
      return;
    }
    if (event.key === "Tab") {
      const index = focusables.indexOf(document.activeElement);
      if (event.shiftKey) {
        if (index <= 0) {
          event.preventDefault();
          focusables[focusables.length - 1].focus();
        }
      } else if (index === -1 || index === focusables.length - 1) {
        event.preventDefault();
        focusables[0].focus();
      }
    }
  });

  form.addEventListener("submit", function (event) {
    event.preventDefault();
    if (!isOpen) return;
    const name = helpers.normalizeName(nameInput.value);
    const email = emailInput.value.trim();
    if (!name) {
      showError("Name is required");
      nameInput.focus();
      return;
    }
    if (name.length < 2) {
      showError("Name must be at least 2 characters");
      nameInput.focus();
      return;
    }
    if (!helpers.isValidEmail(email)) {
      showError("Invalid email");
      emailInput.focus();
      return;
    }
    clearError();
    profile = { name: name, email: email };
    saveProfile(profile);
    renderProfile();
    closeDialog();
  });

  profile = loadProfile();
  renderProfile();
})();
