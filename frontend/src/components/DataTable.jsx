import { cn } from "../lib/cn.js";
import EmptyState from "./EmptyState.jsx";

export default function DataTable({
  columns,
  rows,
  rowKey = (row, index) => row.id ?? index,
  emptyTitle = "No rows",
  emptyDescription,
  caption,
  dense = false,
  className,
}) {
  if (!rows?.length) {
    return <EmptyState title={emptyTitle} description={emptyDescription} compact />;
  }

  return (
    <div className={cn("overflow-x-auto rounded-xl border border-line", className)}>
      <table className="min-w-full text-sm">
        {caption && <caption className="sr-only">{caption}</caption>}
        <thead>
          <tr className="table-head">
            {columns.map((column) => (
              <th
                key={column.key}
                scope="col"
                className={cn(
                  "whitespace-nowrap px-4",
                  dense ? "py-2" : "py-3",
                  column.align === "right" ? "text-right" : "text-left",
                  column.className,
                )}
              >
                {column.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {rows.map((row, index) => (
            <tr key={rowKey(row, index)} className="bg-surface/40 transition-colors hover:bg-surface-2/50">
              {columns.map((column) => (
                <td
                  key={column.key}
                  className={cn(
                    "px-4 text-ink",
                    dense ? "py-2" : "py-3",
                    column.align === "right" ? "text-right tabular-nums" : "text-left",
                    column.cellClassName,
                  )}
                >
                  {column.render ? column.render(row, index) : row[column.key]}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
