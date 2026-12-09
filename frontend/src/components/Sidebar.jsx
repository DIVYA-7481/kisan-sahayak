import { NavLink } from "react-router-dom";
import { ChevronsLeft, ChevronsRight, Sprout, X } from "lucide-react";
import { PAGES } from "../config/pages.js";
import { usePreferences } from "../context/PreferencesContext.jsx";
import { cn } from "../lib/cn.js";
import ApiStatus from "./ApiStatus.jsx";

function NavGroup({ title, pages, compact, onNavigate }) {
  const { t } = usePreferences();
  return (
    <div className="mb-5">
      {compact ? (
        <div className="mx-3 mb-2 border-t border-line" />
      ) : (
        <p className="mb-1.5 px-3 text-[10px] font-bold uppercase tracking-[0.18em] text-muted">{title}</p>
      )}
      <ul className="space-y-1">
        {pages.map((page) => {
          const Icon = page.icon;
          const label = t(`nav.${page.key}`);
          return (
            <li key={page.path}>
              <NavLink
                to={page.path}
                onClick={onNavigate}
                title={compact ? label : undefined}
                className={({ isActive }) =>
                  cn(
                    "group relative flex items-center rounded-xl py-2.5 text-sm font-medium transition-colors",
                    compact ? "justify-center px-2" : "gap-3 px-3",
                    isActive
                      ? "bg-brand-50 text-brand-800 dark:bg-brand-950/50 dark:text-brand-200"
                      : "text-muted hover:bg-surface-2/70 hover:text-ink",
                  )
                }
              >
                {({ isActive }) => (
                  <>
                    {isActive && (
                      <span className="absolute inset-y-2 left-0 w-0.5 rounded-full bg-brand-500" aria-hidden />
                    )}
                    <Icon size={18} strokeWidth={isActive ? 2.2 : 1.9} className="shrink-0" />
                    {!compact && <span className="truncate">{label}</span>}
                  </>
                )}
              </NavLink>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

export default function Sidebar({ collapsed, mobileOpen, onClose, onToggle }) {
  const { t } = usePreferences();
  const compact = collapsed && !mobileOpen;

  return (
    <aside
      className={cn(
        "print-hidden fixed inset-y-0 left-0 z-50 flex w-72 flex-col border-r border-line bg-surface/95 shadow-lift backdrop-blur transition-[width,transform] duration-200 md:sticky md:top-0 md:z-40 md:h-screen md:translate-x-0 md:shadow-none",
        mobileOpen ? "translate-x-0" : "-translate-x-full",
        collapsed ? "md:w-[84px]" : "md:w-72",
      )}
      aria-label="Main navigation"
    >
      <div className={cn("flex items-center gap-3 px-4 pb-4 pt-5", compact && "justify-center px-2")}>
        <span className="grid h-10 w-10 shrink-0 place-items-center rounded-2xl bg-gradient-to-br from-brand-500 to-brand-800 text-white shadow-sm">
          <Sprout size={21} />
        </span>
        {!compact && (
          <div className="min-w-0">
            <p className="truncate font-display text-base font-bold text-ink">{t("app.name")}</p>
            <p className="truncate text-[10px] font-semibold uppercase tracking-[0.12em] text-muted">
              {t("app.tagline")}
            </p>
          </div>
        )}
        <button
          type="button"
          onClick={onClose}
          className="btn-ghost ml-auto p-1.5 md:hidden"
          aria-label={t("common.close")}
        >
          <X size={18} />
        </button>
      </div>

      <nav className="min-h-0 flex-1 overflow-y-auto px-2 py-2" aria-label="Pages">
        <NavGroup
          title={t("nav.phase1")}
          pages={PAGES.filter((page) => page.phase === 1)}
          compact={compact}
          onNavigate={onClose}
        />
        <NavGroup
          title={t("nav.phase2")}
          pages={PAGES.filter((page) => page.phase === 2)}
          compact={compact}
          onNavigate={onClose}
        />
      </nav>

      <div className={cn("border-t border-line p-3", compact && "px-2")}>
        <ApiStatus compact={compact} />
        <button
          type="button"
          onClick={onToggle}
          className={cn(
            "mt-2 hidden w-full items-center gap-2 rounded-xl px-3 py-2 text-xs font-semibold text-muted transition hover:bg-surface-2 hover:text-ink md:flex",
            compact && "justify-center px-2",
          )}
          aria-label={collapsed ? t("nav.expand") : t("nav.collapse")}
          title={collapsed ? t("nav.expand") : t("nav.collapse")}
        >
          {collapsed ? <ChevronsRight size={16} /> : <ChevronsLeft size={16} />}
          {!compact && <span>{t("nav.collapse")}</span>}
        </button>
      </div>
    </aside>
  );
}
