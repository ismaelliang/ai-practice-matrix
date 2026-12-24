(function () {
  "use strict";

  const helpers = window.SettingsForm;
  const STORAGE_KEY = "settings-v1";
  const THEMES = ["light", "dark", "system"];

  const form = document.querySelector('[data-testid="settings-form"]');
  const nameInput = document.querySelector('[data-testid="settings-name"]');
  const emailInput = document.querySelector('[data-testid="settings-email"]');
  const themeSelect = document.querySelector('[data-testid="settings-theme"]');
  const fontInput = document.querySelector('[data-testid="settings-font-size"]');
  const notificationsInput = document.querySelector('[data-testid="settings-notifications"]');
  const nameError = document.querySelector('[data-testid="error-name"]');
  const emailError = document.querySelector('[data-testid="error-email"]');
  const fontError = document.querySelector('[data-testid="error-font-size"]');
  const dirtyIndicator = document.querySelector('[data-testid="dirty"]');
  const savedIndicator = document.querySelector('[data-testid="save-status"]');

  function parseFontSize(raw) {
    if (typeof raw === "number") {
      if (Number.isInteger(raw) && raw >= 12 && raw <= 24) return raw;
      return null;
    }
    if (typeof raw === "string") {
      const text = raw.trim();
      if (/^[0-9]+$/.test(text)) {
        const value = parseInt(text, 10);
        if (value >= 12 && value <= 24) return value;
      }
    }
    return null;
  }

  function loadSaved() {
    const result = {
      name: helpers.DEFAULTS.name,
      email: helpers.DEFAULTS.email,
      theme: helpers.DEFAULTS.theme,
      fontSize: helpers.DEFAULTS.fontSize,
      notifications: helpers.DEFAULTS.notifications
    };
    let raw = null;
    try {
      raw = window.localStorage.getItem(STORAGE_KEY);
    } catch (error) {
      return result;
    }
    if (!raw) return result;
    let data;
    try {
      data = JSON.parse(raw);
    } catch (error) {
      return result;
    }
    if (!data || typeof data !== "object" || Array.isArray(data)) return result;
    if (typeof data.name === "string") {
      const name = helpers.normalizeName(data.name);
      if (name.length >= 1 && name.length <= 40) result.name = name;
    }
    if (typeof data.email === "string") {
      const email = data.email.trim();
      if (helpers.isValidEmail(email)) result.email = email;
    }
    if (typeof data.theme === "string") {
      const theme = data.theme.trim().toLowerCase();
      if (THEMES.indexOf(theme) !== -1) result.theme = theme;
    }
    const size = parseFontSize(data.fontSize);
    if (size !== null) result.fontSize = size;
    if (typeof data.notifications === "boolean") {
      result.notifications = data.notifications;
    }
    return result;
  }

  let saved = loadSaved();

  function fillForm(settings) {
    nameInput.value = settings.name;
    emailInput.value = settings.email;
    themeSelect.value = settings.theme;
    fontInput.value = String(settings.fontSize);
    notificationsInput.checked = settings.notifications;
  }

  function setError(element, message) {
    if (message) {
      element.textContent = message;
      element.hidden = false;
    } else {
      element.textContent = "";
      element.hidden = true;
    }
  }

  function isDirty() {
    return (
      helpers.normalizeName(nameInput.value) !== saved.name ||
      emailInput.value.trim() !== saved.email ||
      themeSelect.value !== saved.theme ||
      fontInput.value.trim() !== String(saved.fontSize) ||
      notificationsInput.checked !== saved.notifications
    );
  }

  function updateDirty() {
    dirtyIndicator.hidden = !isDirty();
  }

  function hideSaved() {
    savedIndicator.hidden = true;
  }

  function resetChanges() {
    fillForm(saved);
    setError(nameError, null);
    setError(emailError, null);
    setError(fontError, null);
    hideSaved();
    updateDirty();
  }

  function save() {
    const name = helpers.normalizeName(nameInput.value);
    const email = emailInput.value.trim();
    const fontSize = parseFontSize(fontInput.value);
    let nameMessage = null;
    let emailMessage = null;
    let fontMessage = null;
    if (!name) nameMessage = "Name is required";
    else if (name.length > 40) nameMessage = "Name is too long";
    if (!helpers.isValidEmail(email)) emailMessage = "Email is invalid";
    fontMessage = fontSize === null ? "Font size must be an integer from 12 to 24" : null;
    setError(nameError, nameMessage);
    setError(emailError, emailMessage);
    setError(fontError, fontMessage);
    if (nameMessage || emailMessage || fontMessage) {
      hideSaved();
      updateDirty();
      if (nameMessage) nameInput.focus();
      else if (emailMessage) emailInput.focus();
      else fontInput.focus();
      return;
    }
    saved = {
      name: name,
      email: email,
      theme: themeSelect.value,
      fontSize: fontSize,
      notifications: notificationsInput.checked
    };
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(saved));
    } catch (error) {
      // Storage unavailable; keep working in memory.
    }
    fillForm(saved);
    updateDirty();
    savedIndicator.textContent = "Saved";
    savedIndicator.hidden = false;
  }

  form.addEventListener("submit", function (event) {
    event.preventDefault();
    save();
  });
  form.addEventListener("input", function () {
    updateDirty();
    hideSaved();
  });
  form.addEventListener("change", function () {
    updateDirty();
    hideSaved();
  });
  document.querySelector('[data-testid="reset-changes"]').addEventListener("click", resetChanges);

  fillForm(saved);
  updateDirty();
  hideSaved();
})();
