(function (root, factory) {
  if (typeof module === "object" && module.exports) {
    module.exports = factory();
  } else {
    root.ProfileDialog = factory();
  }
})(typeof self !== "undefined" ? self : this, function () {
  const DEFAULTS = { name: "Ada Lovelace", email: "ada@example.com" };
  const EMAIL_RE = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;

  function normalizeName(text) {
    return String(text == null ? "" : text).trim();
  }

  function isValidEmail(text) {
    return typeof text === "string" && EMAIL_RE.test(text);
  }

  return {
    DEFAULTS: DEFAULTS,
    normalizeName: normalizeName,
    isValidEmail: isValidEmail
  };
});
