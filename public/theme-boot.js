(function () {
  var theme = "dark";
  try {
    var stored = window.localStorage.getItem("phage-frontier-theme");
    if (stored === "light" || stored === "dark") theme = stored;
  } catch (error) {
    /* Storage may be disabled; in-memory default still applies. */
  }
  document.documentElement.setAttribute("data-theme", theme);
  document.documentElement.style.colorScheme = theme;
  var meta = document.querySelector('meta[name="theme-color"]');
  if (meta) meta.setAttribute("content", theme === "light" ? "#f3efe6" : "#0f181d");
})();
