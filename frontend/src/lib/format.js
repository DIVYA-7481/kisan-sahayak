export function formatNumber(value, lang = "en") {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "—";
  return new Intl.NumberFormat(lang === "hi" ? "hi-IN" : "en-IN", {
    maximumFractionDigits: 2,
  }).format(Number(value));
}

export function formatPercent(value, digits = 1, lang = "en") {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "—";
  return new Intl.NumberFormat(lang === "hi" ? "hi-IN" : "en-IN", {
    style: "percent",
    maximumFractionDigits: digits,
  }).format(Number(value));
}

export function formatDecimal(value, digits = 2, lang = "en") {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "—";
  return new Intl.NumberFormat(lang === "hi" ? "hi-IN" : "en-IN", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(Number(value));
}

export function formatCurrency(value, lang = "en") {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "—";
  return `₹${new Intl.NumberFormat(lang === "hi" ? "hi-IN" : "en-IN", {
    maximumFractionDigits: 0,
  }).format(Number(value))}`;
}

export function formatDate(value, lang = "en") {
  if (!value) return "—";
  // Date-only API fields (e.g. mandi prices) should not shift a day in western timezones.
  const source = /^\d{4}-\d{2}-\d{2}$/.test(String(value)) ? `${value}T00:00:00` : value;
  const date = new Date(source);
  if (Number.isNaN(date.getTime())) return String(value);
  return new Intl.DateTimeFormat(lang === "hi" ? "hi-IN" : "en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  }).format(date);
}

export function truncate(text, length = 150) {
  if (!text || text.length <= length) return text || "";
  return `${text.slice(0, length).trimEnd()}…`;
}
