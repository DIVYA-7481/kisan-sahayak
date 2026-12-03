import { AlertTriangle, RefreshCw } from "lucide-react";
import { cn } from "../lib/cn.js";

export default function ErrorBanner({ error, onRetry, title, compact = false, className }) {
  if (!error) return null;
  const status = error.status ? `HTTP ${error.status}` : null;
  const message = error.message || String(error);
  return (
    <div
      role="alert"
      className={cn(
        "flex flex-wrap items-start justify-between gap-3 rounded-2xl border border-red-200 bg-red-50/80 px-4 py-3 text-red-900 dark:border-red-900/70 dark:bg-red-950/30 dark:text-red-100",
        compact ? "text-xs" : "text-sm",
        className,
      )}
    >
      <div className="flex min-w-0 items-start gap-2.5">
        <AlertTriangle size={17} className="mt-0.5 shrink-0" />
        <div className="min-w-0">
          <p className="font-semibold">{title || "Request failed"}{status ? ` · ${status}` : ""}</p>
          <p className="mt-0.5 break-words opacity-90">{message}</p>
        </div>
      </div>
      {onRetry && (
        <button type="button" onClick={onRetry} className="btn-secondary shrink-0 border-red-200 bg-white/70 text-red-900 hover:bg-white dark:border-red-800 dark:bg-red-950/40 dark:text-red-100">
          <RefreshCw size={14} />
          Retry
        </button>
      )}
    </div>
  );
}
