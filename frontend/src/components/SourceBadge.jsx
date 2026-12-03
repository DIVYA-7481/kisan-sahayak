import { BookOpen, ExternalLink } from "lucide-react";
import { cn } from "../lib/cn.js";

export default function SourceBadge({ source, compact = false, className }) {
  if (!source) return null;
  const content = (
    <>
      <span className="grid h-7 w-7 shrink-0 place-items-center rounded-lg bg-brand-50 text-brand-700 dark:bg-brand-950/60 dark:text-brand-300">
        <BookOpen size={14} />
      </span>
      <span className="min-w-0">
        <span className="block truncate text-xs font-semibold text-ink">{source.name}</span>
        {source.title && !compact && (
          <span className="block truncate text-[11px] text-muted">{source.title}</span>
        )}
        {source.doc_id && (
          <span className="mt-0.5 block text-[10px] font-mono uppercase tracking-wide text-muted">
            {source.doc_id}
          </span>
        )}
      </span>
      {source.url && <ExternalLink size={13} className="ml-auto shrink-0 text-muted" />}
    </>
  );

  const classes = cn(
    "inline-flex max-w-full items-center gap-2 rounded-xl border border-line bg-surface px-2.5 py-1.5 text-left",
    source.url && "transition hover:border-brand-300 hover:bg-brand-50/40 dark:hover:bg-brand-950/30",
    className,
  );

  if (source.url) {
    return (
      <a href={source.url} target="_blank" rel="noreferrer" className={classes} title={source.title || source.name}>
        {content}
      </a>
    );
  }
  return <div className={classes}>{content}</div>;
}
