import { useEffect } from "react";
import { Server, ServerOff, Wifi } from "lucide-react";
import { getHealth } from "../api/client";
import { useRequest } from "../hooks/useRequest.js";
import { usePreferences } from "../context/PreferencesContext.jsx";
import { cn } from "../lib/cn.js";

export default function ApiStatus({ compact = false }) {
  const { t } = usePreferences();
  const { data: health, error, loading, execute } = useRequest(getHealth, { immediate: true });

  useEffect(() => {
    const timer = setInterval(() => {
      execute().catch(() => {
        /* surfaced by error state */
      });
    }, 30000);
    return () => clearInterval(timer);
  }, [execute]);

  const offline = Boolean(error);
  const mockCount = health ? Object.values(health.mock_modules).filter(Boolean).length : 0;
  const total = health ? Object.keys(health.mock_modules).length : 0;

  if (compact) {
    return (
      <div
        className="grid place-items-center py-2"
        title={offline ? t("topbar.apiOffline") : t("topbar.apiOnline")}
        aria-label={offline ? t("topbar.apiOffline") : t("topbar.apiOnline")}
      >
        <span
          className={cn(
            "h-2.5 w-2.5 rounded-full",
            offline ? "bg-red-500" : loading || !health ? "animate-pulse bg-harvest-400" : "bg-brand-500",
          )}
        />
      </div>
    );
  }

  return (
    <div
      className={cn(
        "rounded-xl border px-3 py-2.5 text-xs",
        offline
          ? "border-red-200 bg-red-50 text-red-800 dark:border-red-900/60 dark:bg-red-950/30 dark:text-red-200"
          : "border-line bg-surface-2/60 text-muted",
      )}
    >
      <div className="flex items-center gap-2 font-semibold">
        {offline ? <ServerOff size={14} /> : <Server size={14} />}
        <span className={offline ? "" : "text-ink"}>
          {offline ? t("topbar.apiOffline") : loading || !health ? t("topbar.checking") : t("topbar.apiOnline")}
        </span>
        {!offline && !loading && health && <Wifi size={13} className="ml-auto text-brand-500" />}
      </div>
      {health && !offline && (
        <div className="mt-1 flex items-center justify-between gap-2">
          <span>{health.use_mock ? t("topbar.mock") : t("topbar.real")}</span>
          <span className="font-mono text-[10px]">
            {mockCount ? t("topbar.mockCount", { n: mockCount, total }) : t("topbar.allReal", { total })}
          </span>
        </div>
      )}
    </div>
  );
}
