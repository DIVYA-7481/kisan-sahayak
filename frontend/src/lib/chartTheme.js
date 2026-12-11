export const CHART_PALETTE = ["#2f855a", "#d6a02e", "#a9683d", "#4f8fbf", "#8b6bb1", "#c26b5a"];

export function chartTheme(theme) {
  const dark = theme === "dark";
  return {
    palette: CHART_PALETTE,
    grid: dark ? "#2d3e33" : "#e1e3d7",
    axis: dark ? "#9cada1" : "#607066",
    cursor: dark ? "rgba(255,255,255,0.04)" : "rgba(25,39,31,0.04)",
    surface: dark ? "#13241b" : "#fffdf8",
    border: dark ? "#2d3e33" : "#dcdfd2",
  };
}

// --- axis titles ---------------------------------------------------------------------------------
// Every cartesian chart names both axes (with the unit or scale) so a screenshot is readable on its own.

const AXIS_TITLE_STYLE = { fontSize: 11, fontWeight: 600 };

/** Height for an XAxis that carries a title under its tick labels. */
export const X_TITLE_HEIGHT = 46;

/** Hindi or English text for the current UI language. */
export function pick(lang, hi, en) {
  return lang === "hi" ? hi : en;
}

/** Recharts `label` prop for an x-axis title (give the XAxis `height={X_TITLE_HEIGHT}`). */
export function xTitle(value, colors) {
  return { value, position: "insideBottom", offset: 2, fill: colors.axis, ...AXIS_TITLE_STYLE };
}

/** Recharts `label` prop for a y-axis title; `side="right"` for a secondary axis. */
export function yTitle(value, colors, side = "left") {
  const left = side === "left";
  return {
    value,
    angle: left ? -90 : 90,
    position: left ? "insideLeft" : "insideRight",
    offset: 2,
    style: { textAnchor: "middle" },
    fill: colors.axis,
    ...AXIS_TITLE_STYLE,
  };
}
