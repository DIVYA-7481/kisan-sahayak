import { cn } from "../lib/cn.js";

export default function Card({
  title,
  description,
  actions,
  children,
  className,
  bodyClassName,
  as: Tag = "section",
}) {
  const hasHeader = title || description || actions;
  return (
    <Tag className={cn("surface-card", className)}>
      {hasHeader && (
        <div className="flex flex-wrap items-start justify-between gap-3 border-b border-line px-5 py-4">
          <div className="min-w-0">
            {title && <h2 className="text-base font-semibold text-ink">{title}</h2>}
            {description && <p className="mt-0.5 text-sm text-muted">{description}</p>}
          </div>
          {actions && <div className="flex shrink-0 items-center gap-2">{actions}</div>}
        </div>
      )}
      <div className={cn("p-5", bodyClassName)}>{children}</div>
    </Tag>
  );
}
