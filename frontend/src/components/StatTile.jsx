import { ArrowDownRight, ArrowUpRight } from "lucide-react";
import { cn } from "../lib/cn.js";

const TONES = {
  brand: "bg-brand-100 text-brand-700 dark:bg-brand-950/60 dark:text-brand-300",
  harvest: "bg-harvest-100 text-harvest-700 dark:bg-harvest-950/50 dark:text-harvest-300",
  earth: "bg-earth-100 text-earth-700 dark:bg-earth-950/50 dark:text-earth-300",
  sky: "bg-sky-100 text-sky-700 dark:bg-sky-950/50 dark:text-sky-300",
  violet: "bg-violet-100 text-violet-700 dark:bg-violet-950/50 dark:text-violet-300",
};

export default function StatTile({ label, value, hint, icon: Icon, tone = "brand", delta, className }) {
  const positive = typeof delta === "number" && delta >= 0;
  return (
    <div className={cn("surface-card relative overflow-hidden p-5", className)}>
      <span className="absolute inset-x-0 top-0 h-0.5 bg-gradient-to-r from-brand-500/70 via-harvest-400/70 to-transparent" />
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="muted-label">{label}</p>
          <p className="mt-2 font-display text-2xl font-bold tabular-nums tracking-tight text-ink md:text-[1.7rem]">
            {value}
          </p>
          {hint && <p className="mt-1 text-xs text-muted">{hint}</p>}
        </div>
        {Icon && (
          <span className={cn("grid h-10 w-10 shrink-0 place-items-center rounded-xl", TONES[tone] ?? TONES.brand)}>
            <Icon size={19} strokeWidth={1.9} />
          </span>
        )}
      </div>
      {typeof delta === "number" && (
        <div
          className={cn(
            "mt-3 inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-semibold",
            positive
              ? "bg-brand-50 text-brand-700 dark:bg-brand-950/50 dark:text-brand-300"
              : "bg-red-50 text-red-700 dark:bg-red-950/40 dark:text-red-300",
          )}
        >
          {positive ? <ArrowUpRight size={12} /> : <ArrowDownRight size={12} />}
          {Math.abs(delta).toFixed(1)}%
        </div>
      )}
    </div>
  );
}
