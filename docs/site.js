{
  const THEME_KEY = "harness-map-theme";
  const COPY_LABEL = "Copy";
  const LABEL_RESET_MS = 1600;
  const page = document.documentElement;

  const readTheme = () => {
    try {
      return localStorage.getItem(THEME_KEY);
    } catch (error) {
      console.warn("The saved theme could not be read.", error);
      return null;
    }
  };

  const saveTheme = (theme) => {
    try {
      localStorage.setItem(THEME_KEY, theme);
    } catch (error) {
      console.warn("The theme could not be saved.", error);
    }
  };

  const systemTheme = window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  page.dataset.theme = readTheme() ?? systemTheme;

  const bindTheme = (button) => {
    const showTheme = () => {
      button.textContent = page.dataset.theme === "dark" ? "Light" : "Dark";
      button.setAttribute("aria-label", `Switch to the ${button.textContent.toLowerCase()} theme`);
    };
    button.addEventListener("click", () => {
      page.dataset.theme = page.dataset.theme === "dark" ? "light" : "dark";
      saveTheme(page.dataset.theme);
      showTheme();
    });
    showTheme();
  };

  const selectText = (element) => {
    const range = document.createRange();
    range.selectNodeContents(element);
    const selection = window.getSelection();
    selection?.removeAllRanges();
    selection?.addRange(range);
  };

  const copyCommand = async (button) => {
    try {
      await navigator.clipboard.writeText(button.dataset.copy ?? "");
      button.textContent = "Copied";
    } catch (error) {
      console.warn("The clipboard is not available; the command is selected for copying.", error);
      selectText(button.parentElement.querySelector("code"));
      button.textContent = "Press Ctrl+C";
    }
    setTimeout(() => {
      button.textContent = COPY_LABEL;
    }, LABEL_RESET_MS);
  };

  document.addEventListener("DOMContentLoaded", () => {
    const themeButton = document.querySelector("[data-theme-toggle]");
    if (themeButton) bindTheme(themeButton);
    document.addEventListener("click", (event) => {
      const button = event.target instanceof Element ? event.target.closest("[data-copy]") : null;
      if (button instanceof HTMLElement) void copyCommand(button);
    });
  });
}
