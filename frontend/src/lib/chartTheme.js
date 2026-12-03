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
