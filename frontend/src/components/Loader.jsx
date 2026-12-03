import { LoaderCircle } from "lucide-react";
import { cn } from "../lib/cn.js";

export function Spinner({ size = 16, className }) {
  return <LoaderCircle size={size} className={cn("animate-spin text-brand-500", className)} aria-hidden />;
}

export default function Loader({ label = "Loading…", className, compact = false }) {
  return (
    <div
      className={cn(
        "flex items-center justify-center gap-2 text-sm text-muted",
        compact ? "py-2" : "py-12",
        className,
      )}
      role="status"
      aria-live="polite"
    >
      <Spinner size={18} />
      <span>{label}</span>
    </div>
  );
}

export function Skeleton({ className }) {
  return <div className={cn("animate-pulse rounded-xl bg-surface-2", className)} aria-hidden />;
}

export function PageLoader({ label }) {
  return (
    <div className="space-y-4" role="status" aria-live="polite">
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {[0, 1, 2, 3].map((item) => (
          <Skeleton key={item} className="h-28" />
        ))}
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <Skeleton className="h-72" />
        <Skeleton className="h-72" />
      </div>
      <span className="sr-only">{label}</span>
    </div>
  );
}
