import { FlaskConical } from "lucide-react";
import { usePreferences } from "../context/PreferencesContext.jsx";
import Badge from "./Badge.jsx";

export default function PageHeader({ page, title, subtitle, actions, mock = true }) {
  const { t } = usePreferences();
  const Icon = page.icon;
  return (
    <header className="mb-6 flex flex-wrap items-start justify-between gap-4">
      <div className="flex min-w-0 items-start gap-3.5">
        <span className="mt-0.5 hidden h-12 w-12 shrink-0 place-items-center rounded-2xl border border-brand-200/70 bg-brand-50 text-brand-700 shadow-sm dark:border-brand-800/60 dark:bg-brand-950/50 dark:text-brand-300 sm:grid">
          <Icon size={23} strokeWidth={1.8} />
        </span>
        <div className="min-w-0">
          <div className="mb-1.5 flex flex-wrap items-center gap-2">
            <Badge tone="brand">{t("common.phase")} {page.phase}</Badge>
            <span className="text-[11px] font-medium text-muted">{t("common.pageOf", { n: page.id })}</span>
            {mock && (
              <Badge tone="harvest">
                <FlaskConical size={11} />
                {t("common.mock")}
              </Badge>
            )}
          </div>
          <h1 className="font-display text-2xl font-bold tracking-tight text-ink md:text-[1.8rem]">
            {title}
          </h1>
          {subtitle && <p className="mt-1.5 max-w-3xl text-sm leading-relaxed text-muted">{subtitle}</p>}
        </div>
      </div>
      {actions && <div className="print-hidden flex flex-wrap items-center gap-2">{actions}</div>}
    </header>
  );
}
