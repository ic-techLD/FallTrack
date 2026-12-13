/* Cores dos gráficos por tema. */

import type { ResolvedTheme } from "./themeContext";

export interface ChartPalette {
  ink: string;
  muted: string;
  grid: string;
  accent: string;
  danger: string;
  surface: string;
  font: string;
  mono: string;
}

export function chartPalette(theme: ResolvedTheme): ChartPalette {
  const dark = theme === "dark";
  return {
    ink: dark ? "#ebe8e2" : "#1a1c1e",
    muted: dark ? "#7c8287" : "#8a8f94",
    grid: dark ? "#262a2d" : "#e4e1da",
    accent: dark ? "#ff8a4c" : "#c2410c",
    danger: dark ? "#ff6b5e" : "#b42318",
    surface: dark ? "#181b1d" : "#ffffff",
    font: '"Space Grotesk Variable", system-ui, sans-serif',
    mono: '"IBM Plex Mono", ui-monospace, monospace',
  };
}
