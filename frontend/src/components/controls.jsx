import { Check, ChevronDown } from "lucide-react";
import { cn } from "../lib/cn.js";

export function Field({ label, hint, children, htmlFor, className }) {
  return (
    <label htmlFor={htmlFor} className={cn("block", className)}>
      <span className="mb-1.5 flex items-center justify-between gap-2 text-xs font-semibold text-ink">
        <span>{label}</span>
        {hint && <span className="font-normal text-muted">{hint}</span>}
      </span>
      {children}
    </label>
  );
}

export function TextInput({ className, ...props }) {
  return <input className={cn("input-base", className)} {...props} />;
}

export function Textarea({ className, ...props }) {
  return <textarea className={cn("input-base min-h-24 resize-y leading-relaxed", className)} {...props} />;
}

export function Select({ options, className, ...props }) {
  return (
    <span className="relative block">
      <select className={cn("input-base appearance-none pr-9", className)} {...props}>
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
      <ChevronDown size={15} className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 text-muted" />
    </span>
  );
}

export function SegmentedControl({ options, value, onChange, ariaLabel, className, size = "md" }) {
  return (
    <div
      className={cn("inline-flex rounded-xl border border-line bg-surface-2/70 p-1", className)}
      role="group"
      aria-label={ariaLabel}
    >
      {options.map((option) => {
        const active = option.value === value;
        return (
          <button
            key={option.value}
            type="button"
            onClick={() => onChange(option.value)}
            aria-pressed={active}
            className={cn(
              "rounded-lg font-semibold transition",
              size === "sm" ? "px-2.5 py-1 text-[11px]" : "px-3 py-1.5 text-xs",
              active
                ? "bg-surface text-brand-800 shadow-sm dark:text-brand-200"
                : "text-muted hover:text-ink",
            )}
          >
            {option.label}
          </button>
        );
      })}
    </div>
  );
}

export function Toggle({ checked, onChange, label, description }) {
  return (
    <label className="flex cursor-pointer items-start justify-between gap-3 rounded-xl border border-line bg-surface px-3 py-2.5">
      <span>
        <span className="block text-xs font-semibold text-ink">{label}</span>
        {description && <span className="mt-0.5 block text-[11px] text-muted">{description}</span>}
      </span>
      <span className="relative mt-0.5 inline-flex h-5 w-9 shrink-0">
        <input
          type="checkbox"
          className="peer sr-only"
          checked={checked}
          onChange={(event) => onChange(event.target.checked)}
        />
        <span className="h-5 w-9 rounded-full bg-line transition peer-checked:bg-brand-600" />
        <span className="absolute left-0.5 top-0.5 grid h-4 w-4 place-items-center rounded-full bg-white text-brand-700 shadow transition peer-checked:translate-x-4">
          {checked && <Check size={10} strokeWidth={3} />}
        </span>
      </span>
    </label>
  );
}

export function Checkbox({ checked, onChange, label }) {
  return (
    <label className="inline-flex cursor-pointer items-center gap-2 text-xs font-medium text-ink">
      <input
        type="checkbox"
        checked={checked}
        onChange={(event) => onChange(event.target.checked)}
        className="h-4 w-4 rounded border-line text-brand-600 focus:ring-brand-500"
      />
      {label}
    </label>
  );
}

export function ExampleChips({ items, onPick, label }) {
  return (
    <div className="flex flex-wrap items-center gap-2">
      {label && <span className="text-[11px] font-semibold uppercase tracking-wide text-muted">{label}</span>}
      {items.map((item) => (
        <button
          key={item}
          type="button"
          onClick={() => onPick(item)}
          className="rounded-full border border-line bg-surface px-2.5 py-1 text-xs text-muted transition hover:border-brand-300 hover:bg-brand-50 hover:text-brand-800 dark:hover:bg-brand-950/30 dark:hover:text-brand-200"
        >
          {item}
        </button>
      ))}
    </div>
  );
}
