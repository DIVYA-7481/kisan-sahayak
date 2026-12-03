import { Inbox } from "lucide-react";
import { cn } from "../lib/cn.js";

export default function EmptyState({ title = "Nothing here yet", description, action, icon: Icon = Inbox, compact = false }) {
  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center rounded-xl border border-dashed border-line bg-surface-2/30 px-5 text-center",
        compact ? "py-8" : "py-14",
      )}
    >
      <span className="grid h-11 w-11 place-items-center rounded-full bg-surface-2 text-muted">
        <Icon size={20} />
      </span>
      <p className="mt-3 font-semibold text-ink">{title}</p>
      {description && <p className="mt-1 max-w-md text-sm text-muted">{description}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}
