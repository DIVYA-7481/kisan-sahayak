import { Link, useLocation } from "react-router-dom";
import { ChevronRight, Languages, Menu, Moon, Sun } from "lucide-react";
import { getPageByPath } from "../config/pages.js";
import { usePreferences } from "../context/PreferencesContext.jsx";
import { cn } from "../lib/cn.js";

export default function TopBar({ onMenu }) {
  const { pathname } = useLocation();
  const { t, theme, toggleTheme, lang, setLang } = usePreferences();
  const page = getPageByPath(pathname);
  const Icon = page.icon;

  return (
    <header className="print-hidden sticky top-0 z-30 border-b border-line bg-canvas/85 backdrop-blur-xl">
      <div className="mx-auto flex h-16 w-full max-w-[1500px] items-center gap-3 px-4 md:px-8">
        <button type="button" onClick={onMenu} className="btn-ghost -ml-1 p-2 md:hidden" aria-label={t("nav.menu")}>
          <Menu size={20} />
        </button>

        <div className="flex min-w-0 items-center gap-2 text-sm">
          <Link to="/corpus" className="hidden items-center gap-2 font-semibold text-ink sm:flex">
            <span className="grid h-7 w-7 place-items-center rounded-lg bg-brand-100 text-brand-700 dark:bg-brand-950/60 dark:text-brand-300">
              <Icon size={15} />
            </span>
            {t("app.name")}
          </Link>
          <ChevronRight size={14} className="hidden text-muted/60 sm:block" />
          <span className="truncate text-muted">{t(`nav.${page.key}`)}</span>
        </div>

        <div className="ml-auto flex items-center gap-1.5 sm:gap-2">
          <div className="flex items-center gap-1 rounded-xl border border-line bg-surface/70 p-1" aria-label={t("topbar.language")}>
            <Languages size={14} className="ml-1.5 hidden text-muted sm:block" />
            <button
              type="button"
              onClick={() => setLang("hi")}
              className={cn(
                "rounded-lg px-2 py-1 text-[11px] font-bold transition",
                lang === "hi" ? "bg-brand-600 text-white" : "text-muted hover:text-ink",
              )}
              aria-pressed={lang === "hi"}
            >
              हिं
            </button>
            <button
              type="button"
              onClick={() => setLang("en")}
              className={cn(
                "rounded-lg px-2 py-1 text-[11px] font-bold transition",
                lang === "en" ? "bg-brand-600 text-white" : "text-muted hover:text-ink",
              )}
              aria-pressed={lang === "en"}
            >
              EN
            </button>
          </div>

          <button
            type="button"
            onClick={toggleTheme}
            className="btn-secondary h-9 w-9 rounded-xl p-0"
            aria-label={theme === "dark" ? t("topbar.light") : t("topbar.dark")}
            title={theme === "dark" ? t("topbar.light") : t("topbar.dark")}
          >
            {theme === "dark" ? <Sun size={16} /> : <Moon size={16} />}
          </button>
        </div>
      </div>
    </header>
  );
}
