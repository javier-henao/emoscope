(() => {
  "use strict";

  const STORAGE_KEY = "emoscope-theme";
  const root = document.documentElement;
  const systemDark = window.matchMedia("(prefers-color-scheme: dark)");
  const themeColor = document.querySelector('meta[name="theme-color"]');

  const readPreference = () => {
    try {
      const value = localStorage.getItem(STORAGE_KEY);
      if (value === "light" || value === "dark" || value === "system") {
        return value;
      }
    } catch {
      // El almacenamiento puede estar bloqueado; se usa la preferencia del sistema.
    }
    return "system";
  };

  const storePreference = (value) => {
    try {
      if (value === "system") {
        localStorage.removeItem(STORAGE_KEY);
      } else {
        localStorage.setItem(STORAGE_KEY, value);
      }
    } catch {
      // Sin persistencia el tema sigue funcionando durante esta visita.
    }
  };

  const applyPreference = (value) => {
    if (value === "light" || value === "dark") {
      root.dataset.theme = value;
    } else {
      delete root.dataset.theme;
    }

    if (themeColor) {
      const isDark = value === "dark" || (value === "system" && systemDark.matches);
      themeColor.setAttribute("content", isDark ? "#12100e" : "#6b1a2a");
    }

    const select = document.getElementById("theme-select");
    if (select && select.value !== value) {
      select.value = value;
    }
  };

  // Se ejecuta antes del primer render para evitar el destello de tema.
  applyPreference(readPreference());

  document.addEventListener("DOMContentLoaded", () => {
    const select = document.getElementById("theme-select");
    if (select) {
      select.value = readPreference();
      select.addEventListener("change", () => {
        storePreference(select.value);
        applyPreference(select.value);
      });
    }

    const syncSystemTheme = () => {
      if (readPreference() === "system") {
        applyPreference("system");
      }
    };
    if (typeof systemDark.addEventListener === "function") {
      systemDark.addEventListener("change", syncSystemTheme);
    } else if (typeof systemDark.addListener === "function") {
      systemDark.addListener(syncSystemTheme);
    }
  });
})();
