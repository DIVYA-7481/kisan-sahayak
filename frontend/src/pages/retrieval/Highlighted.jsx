// Spans come from the API as offsets into the exact string it returned, so the text is sliced here
// rather than searched again in the browser (JS regex word boundaries do not understand Devanagari).
export default function Highlighted({ text, spans }) {
  const ordered = [...spans].sort((a, b) => a.start - b.start);
  const parts = [];
  let cursor = 0;
  for (const span of ordered) {
    if (span.start < cursor || span.end > text.length) continue;
    if (span.start > cursor) parts.push({ text: text.slice(cursor, span.start), hit: false });
    parts.push({ text: text.slice(span.start, span.end), hit: true });
    cursor = span.end;
  }
  if (cursor < text.length) parts.push({ text: text.slice(cursor), hit: false });

  return parts.map((part, index) =>
    part.hit ? (
      <mark key={index} className="rounded bg-harvest-200/80 px-0.5 text-ink dark:bg-harvest-700/40 dark:text-harvest-50">
        {part.text}
      </mark>
    ) : (
      <span key={index}>{part.text}</span>
    ),
  );
}
