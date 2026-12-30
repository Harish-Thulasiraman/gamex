// Runs before the page draws, so the wrong theme never flashes.
function applyTheme(theme) {
  document.documentElement.dataset.theme = theme;
  for (const button of document.querySelectorAll("[data-theme-switch]")) {
    button.setAttribute("aria-checked", String(theme === "dark"));
  }
}

const savedTheme = localStorage.getItem("gamex-theme");
const systemTheme = matchMedia("(prefers-color-scheme: light)").matches
  ? "light"
  : "dark";
applyTheme(savedTheme ?? systemTheme);

document.addEventListener("DOMContentLoaded", () => {
  applyTheme(document.documentElement.dataset.theme);
  for (const button of document.querySelectorAll("[data-theme-switch]")) {
    button.addEventListener("click", () => {
      const next =
        document.documentElement.dataset.theme === "dark" ? "light" : "dark";
      localStorage.setItem("gamex-theme", next);
      applyTheme(next);
    });
  }
});
