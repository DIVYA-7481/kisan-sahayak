import { formatDecimal } from "../lib/format.js";

// Rows are gold labels, columns are predictions. Shading is the share of the row, so classes with few
// examples stay readable; the raw count is always printed in the cell.
export default function ConfusionHeatmap({ confusion, lang, corner, formatLabel = (label) => label, vertical = false }) {
  const { labels, matrix } = confusion;
  return (
    <div className="overflow-x-auto">
      <table className="border-separate border-spacing-0.5 text-[11px]">
        <thead>
          <tr>
            <th />
            <th
              colSpan={labels.length}
              className="px-1 pb-1 text-center text-[11px] font-semibold uppercase tracking-wide text-muted"
            >
              {lang === "hi" ? "मॉडल का अनुमान →" : "Predicted label →"}
            </th>
          </tr>
          <tr>
            <th className="px-2 py-1 text-left font-normal text-muted">{corner}</th>
            {labels.map((label) => (
              <th
                key={label}
                className={
                  vertical
                    ? "px-1 py-1 font-semibold text-muted [writing-mode:vertical-rl] rotate-180"
                    : "px-1 py-1 text-center font-semibold text-muted"
                }
              >
                {formatLabel(label)}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {matrix.map((row, i) => {
            const total = row.reduce((sum, value) => sum + value, 0);
            return (
              <tr key={labels[i]}>
                <th className="whitespace-nowrap px-2 py-1 text-left font-semibold text-ink">{formatLabel(labels[i])}</th>
                {row.map((value, j) => {
                  const share = total ? value / total : 0;
                  const diagonal = i === j;
                  return (
                    <td
                      key={labels[j]}
                      title={`${formatLabel(labels[i])} → ${formatLabel(labels[j])}: ${value} (${formatDecimal(share * 100, 1, lang)}%)`}
                      className="h-11 min-w-12 rounded text-center font-mono text-xs tabular-nums"
                      style={{
                        backgroundColor: value
                          ? diagonal
                            ? `rgba(47, 133, 90, ${0.15 + 0.75 * share})`
                            : `rgba(194, 107, 90, ${0.15 + 0.75 * share})`
                          : "transparent",
                        color: share > 0.55 ? "#fff" : undefined,
                      }}
                    >
                      {value || <span className="opacity-25">·</span>}
                    </td>
                  );
                })}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
