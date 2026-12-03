import { cn } from "../../lib/cn.js";
import { formatDecimal } from "../../lib/format.js";
import { LABEL_STYLES } from "./labels.js";

export default function HighlightedText({ text, entities, lang = "en", className }) {
  const sorted = [...entities].sort((a, b) => a.start - b.start);
  const parts = [];
  let cursor = 0;

  sorted.forEach((entity, index) => {
    if (entity.start < cursor) return;
    if (entity.start > cursor) {
      parts.push(<span key={`text-${cursor}`}>{text.slice(cursor, entity.start)}</span>);
    }
    parts.push(
      <span
        key={`entity-${entity.start}-${index}`}
        title={`${entity.label} · ${formatDecimal(entity.score, 3, lang)}`}
        className={cn(
          "mx-0.5 inline rounded-md border px-1 py-0.5 font-medium",
          LABEL_STYLES[entity.label] ?? "border-line bg-surface-2 text-ink",
        )}
      >
        {text.slice(entity.start, entity.end)}
        <span className="ml-1 align-super text-[9px] font-bold uppercase opacity-70">{entity.label}</span>
      </span>,
    );
    cursor = entity.end;
  });

  if (cursor < text.length) {
    parts.push(<span key={`text-${cursor}`}>{text.slice(cursor)}</span>);
  }

  return <p className={cn("whitespace-pre-wrap text-[15px] leading-9 text-ink", className)}>{parts}</p>;
}
