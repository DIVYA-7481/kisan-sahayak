import { cn } from "../lib/cn.js";

const TONES = {
  brand: "border-brand-200 bg-brand-50 text-brand-800 dark:border-brand-800 dark:bg-brand-950/50 dark:text-brand-200",
  earth: "border-earth-200 bg-earth-50 text-earth-800 dark:border-earth-800 dark:bg-earth-950/40 dark:text-earth-200",
  harvest: "border-harvest-200 bg-harvest-50 text-harvest-800 dark:border-harvest-800 dark:bg-harvest-950/40 dark:text-harvest-200",
  sky: "border-sky-200 bg-sky-50 text-sky-800 dark:border-sky-800 dark:bg-sky-950/40 dark:text-sky-200",
  violet: "border-violet-200 bg-violet-50 text-violet-800 dark:border-violet-800 dark:bg-violet-950/40 dark:text-violet-200",
  red: "border-red-200 bg-red-50 text-red-800 dark:border-red-800 dark:bg-red-950/40 dark:text-red-200",
  neutral: "border-line bg-surface-2 text-muted",
};

export default function Badge({ children, tone = "neutral", dot = false, className }) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-semibold",
        TONES[tone] ?? TONES.neutral,
        className,
      )}
    >
      {dot && <span className="h-1.5 w-1.5 rounded-full bg-current opacity-80" />}
      {children}
    </span>
  );
}
