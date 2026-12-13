/* Gráfico Plotly com zoom, hover e seleção de intervalo no eixo do tempo. */

import Plotly from "plotly.js-basic-dist-min";
import type { Config, Data, Layout, PlotlyHTMLElement } from "plotly.js";
import { useEffect, useRef } from "react";

import { chartPalette } from "../lib/palette";
import { useTheme } from "../lib/themeContext";

interface PlotProps {
  data: Data[];
  layout: Partial<Layout>;
  ariaLabel: string;
  height?: number;
  onHoverX?: (x: number) => void;
  onSelectX?: (start: number, end: number) => void;
  onClickFrame?: (frame: number) => void;
}

const CONFIG: Partial<Config> = {
  displaylogo: false,
  responsive: true,
  modeBarButtonsToRemove: ["lasso2d", "toImage", "autoScale2d"],
};

export function Plot({
  data,
  layout,
  ariaLabel,
  height = 360,
  onHoverX,
  onSelectX,
  onClickFrame,
}: PlotProps) {
  const ref = useRef<HTMLDivElement | null>(null);
  const handlers = useRef({ onHoverX, onSelectX, onClickFrame });
  const { resolved } = useTheme();
  const attached = useRef(false);
  const selectable = onSelectX !== undefined;

  useEffect(() => {
    handlers.current = { onHoverX, onSelectX, onClickFrame };
  });

  useEffect(() => {
    const element = ref.current;
    if (!element) return;
    const palette = chartPalette(resolved);
    const axis = {
      gridcolor: palette.grid,
      zerolinecolor: palette.muted,
      linecolor: palette.muted,
      tickfont: { family: palette.mono, size: 11, color: palette.muted },
      title: { font: { family: palette.font, size: 12, color: palette.ink } },
    };
    const themed: Partial<Layout> = {
      height,
      margin: { l: 64, r: 16, t: 16, b: 48 },
      paper_bgcolor: palette.surface,
      plot_bgcolor: palette.surface,
      font: { family: palette.font, color: palette.ink },
      separators: ",.",
      hovermode: "closest",
      dragmode: selectable ? "select" : "zoom",
      selectdirection: "h",
      showlegend: true,
      legend: { orientation: "h", y: -0.2, font: { size: 11 } },
      hoverlabel: { font: { family: palette.mono, size: 12 } },
      ...layout,
      xaxis: { ...axis, ...layout.xaxis, title: { ...axis.title, ...layout.xaxis?.title } },
      yaxis: { ...axis, ...layout.yaxis, title: { ...axis.title, ...layout.yaxis?.title } },
    };
    void Plotly.react(element, data, themed, CONFIG).then((plot) => {
      if (!attached.current) {
        attached.current = true;
        attachListeners(plot, handlers);
      }
    });
  }, [data, layout, height, resolved, selectable]);

  useEffect(() => {
    const element = ref.current;
    return () => {
      if (element) Plotly.purge(element);
      attached.current = false;
    };
  }, []);

  return <div ref={ref} className="plot" role="img" aria-label={ariaLabel} />;
}

type Handlers = {
  current: {
    onHoverX?: (x: number) => void;
    onSelectX?: (start: number, end: number) => void;
    onClickFrame?: (frame: number) => void;
  };
};

function attachListeners(plot: PlotlyHTMLElement, handlers: Handlers): void {
  plot.on("plotly_hover", (event) => {
    const x = Number(event.points[0]?.x);
    if (Number.isFinite(x)) handlers.current.onHoverX?.(x);
  });
  plot.on("plotly_selected", (event) => {
    const range = event?.range?.x;
    if (range && range.length === 2) {
      const a = Number(range[0]);
      const b = Number(range[1]);
      if (Number.isFinite(a) && Number.isFinite(b)) {
        handlers.current.onSelectX?.(Math.min(a, b), Math.max(a, b));
      }
    }
  });
  plot.on("plotly_click", (event) => {
    const frame = Number(event.points[0]?.customdata);
    if (Number.isFinite(frame)) handlers.current.onClickFrame?.(frame);
  });
}
