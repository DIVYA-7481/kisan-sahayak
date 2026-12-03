import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { translate } from "../i18n.js";

const PreferencesContext = createContext(null);
const THEME_KEY = "kisan.theme";
const LANG_KEY = "kisan.lang";

function readTheme() {
  try {
    const saved = localStorage.getItem(THEME_KEY);
    if (saved === "light" || saved === "dark") return saved;
  } catch {
    /* localStorage can be unavailable in private contexts */
  }
  return window.matchMedia?.("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

function readLang() {
  try {
    const saved = localStorage.getItem(LANG_KEY);
    if (saved === "hi" || saved === "en") return saved;
  } catch {
    /* ignore */
  }
  return "hi";
}

export function PreferencesProvider({ children }) {
  const [theme, setTheme] = useState(readTheme);
  const [lang, setLang] = useState(readLang);

  useEffect(() => {
    document.documentElement.classList.toggle("dark", theme === "dark");
    document.documentElement.dataset.theme = theme;
    document.documentElement.style.colorScheme = theme;
    try {
      localStorage.setItem(THEME_KEY, theme);
    } catch {
      /* ignore */
    }
  }, [theme]);

  useEffect(() => {
    document.documentElement.lang = lang;
    try {
      localStorage.setItem(LANG_KEY, lang);
    } catch {
      /* ignore */
    }
  }, [lang]);

  const t = useCallback((key, vars) => translate(lang, key, vars), [lang]);
  const tr = useCallback((hi, en) => (lang === "hi" ? hi : en), [lang]);

  const value = useMemo(
    () => ({
      theme,
      lang,
      t,
      tr,
      setTheme,
      setLang,
      toggleTheme: () => setTheme((current) => (current === "dark" ? "light" : "dark")),
      toggleLang: () => setLang((current) => (current === "hi" ? "en" : "hi")),
    }),
    [theme, lang, t, tr],
  );

  return <PreferencesContext.Provider value={value}>{children}</PreferencesContext.Provider>;
}

export function usePreferences() {
  const context = useContext(PreferencesContext);
  if (!context) throw new Error("usePreferences must be used inside PreferencesProvider");
  return context;
}
