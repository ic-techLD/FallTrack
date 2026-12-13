/* Gráficos sincronizados com o vídeo: posição, velocidade, aceleração, trajetória 2D e resíduos. */

import type { Data, Layout, Shape } from "plotly.js";
import { useMemo, useState } from "react";

import type { AnalysisResult, Row } from "../../api/types";
import { Plot } from "../../components/Plot";
import { chartPalette } from "../../lib/palette";
import type { ChartPalette } from "../../lib/palette";
import { useTheme } from "../../lib/themeContext";

type ChartId = "position" | "velocity" | "acceleration" | "trajectory" | "residuals";

const TABS: { id: ChartId; label: string }[] = [
  { id: "position", label: "Posição" },
  { id: "velocity", label: "Velocidade" },
  { id: "acceleration", label: "Aceleração" },
  { id: "trajectory", label: "Trajetória 2D" },
  { id: "residuals", label: "Resíduos" },
];

interface ChartsPanelProps {
  result: AnalysisResult;
  currentTime: number;
  onHoverTime: (t: number) => void;
  onSelectWindow: (start: number, end: number) => void;
  onClickFrame: (frame: number) => void;
}

const used = (r: Row) => r.in_window && (r.status === "detected" || r.status === "corrected");

function points(rows: Row[], field: keyof Row, xField: keyof Row = "t") {
  const subset = rows.filter((r) => r[field] !== null && r[xField] !== null);
  return {
    x: subset.map((r) => r[xField] as number),
    y: subset.map((r) => r[field] as number),
    customdata: subset.map((r) => r.frame),
  };
}

function markers(
  name: string,
  rows: Row[],
  field: keyof Row,
  color: string,
  symbol = "circle",
  xField: keyof Row = "t",
): Data {
  return {
    ...points(rows, field, xField),
    type: "scatter",
    mode: "markers",
    name,
    marker: { color, size: 6, symbol },
    hovertemplate: `quadro %{customdata}<br>%{x:.4f}; %{y:.4f}<extra>${name}</extra>`,
  };
}

function line(
  name: string,
  x: (number | null)[],
  y: (number | null)[],
  color: string,
  dash = "solid",
): Data {
  return {
    x,
    y,
    type: "scatter",
    mode: "lines",
    name,
    line: { color, width: 2, dash: dash as "solid" },
    hoverinfo: "skip",
  };
}

function buildData(chart: ChartId, result: AnalysisResult, palette: ChartPalette): Data[] {
  const rows = result.rows;
  const usedRows = rows.filter(used);
  const excluded = rows.filter((r) => r.status === "excluded");
  const outliers = rows.filter((r) => r.outlier);
  const curve = result.curve;
  switch (chart) {
    case "position":
      return [
        markers("Medido", usedRows, "y", palette.ink),
        markers("Excluído", excluded, "y", palette.muted, "x"),
        markers("Outlier", outliers, "y", palette.danger, "circle-open"),
        ...(curve ? [line("Modelo", curve.t, curve.y, palette.accent)] : []),
      ];
    case "velocity":
      return [
        markers("vy (derivada suavizada)", usedRows, "vy", palette.ink),
        ...(curve ? [line("vy do modelo", curve.t, curve.vy, palette.accent)] : []),
      ];
    case "acceleration": {
      const reference =
        result.is_metric && result.gravity && curve
          ? [
              line(
                "−g de referência",
                [curve.t[0] ?? 0, curve.t[curve.t.length - 1] ?? 0],
                [-result.gravity.reference, -result.gravity.reference],
                palette.muted,
                "dash",
              ),
            ]
          : [];
      return [
        markers("ay (derivada suavizada)", usedRows, "ay", palette.ink),
        ...(curve ? [line("ay do modelo", curve.t, curve.ay, palette.accent)] : []),
        ...reference,
      ];
    }
    case "trajectory":
      return [
        markers("Medido", usedRows, "y", palette.ink, "circle", "x"),
        ...(curve ? [line("Modelo", curve.x, curve.y, palette.accent)] : []),
      ];
    case "residuals":
      return [
        markers(
          "Resíduo",
          rows.filter((r) => r.in_window && r.status !== "missing"),
          "residual",
          palette.ink,
        ),
        markers("Outlier", outliers, "residual", palette.danger, "circle-open"),
      ];
  }
}

function buildLayout(
  chart: ChartId,
  result: AnalysisResult,
  time: number,
  palette: ChartPalette,
): Partial<Layout> {
  const unit = result.unit;
  const titles: Record<ChartId, [string, string]> = {
    position: ["tempo (s)", `y (${unit})`],
    velocity: ["tempo (s)", `vy (${unit}/s)`],
    acceleration: ["tempo (s)", `ay (${unit}/s²)`],
    trajectory: [`x (${unit})`, `y (${unit})`],
    residuals: ["tempo (s)", `resíduo (${unit})`],
  };
  const [xTitle, yTitle] = titles[chart];
  const shapes: Partial<Shape>[] = [];
  if (chart !== "trajectory") {
    shapes.push({
      type: "rect",
      xref: "x",
      yref: "paper",
      x0: result.window.start_s,
      x1: result.window.end_s,
      y0: 0,
      y1: 1,
      fillcolor: palette.accent,
      opacity: 0.06,
      line: { width: 0 },
      layer: "below",
    });
    shapes.push({
      type: "line",
      xref: "x",
      yref: "paper",
      x0: time,
      x1: time,
      y0: 0,
      y1: 1,
      line: { color: palette.accent, width: 1, dash: "dot" },
    });
  }
  if (chart === "residuals") {
    shapes.push({
      type: "line",
      xref: "paper",
      yref: "y",
      x0: 0,
      x1: 1,
      y0: 0,
      y1: 0,
      line: { color: palette.muted, width: 1 },
    });
  }
  return {
    xaxis: { title: { text: xTitle } },
    yaxis: {
      title: { text: yTitle },
      ...(chart === "trajectory" ? { scaleanchor: "x" as const, scaleratio: 1 } : {}),
    },
    shapes,
  };
}

export function ChartsPanel({
  result,
  currentTime,
  onHoverTime,
  onSelectWindow,
  onClickFrame,
}: ChartsPanelProps) {
  const [chart, setChart] = useState<ChartId>("position");
  const { resolved } = useTheme();
  const palette = chartPalette(resolved);
  const timeBased = chart !== "trajectory";
  const data = useMemo(
    () => buildData(chart, result, chartPalette(resolved)),
    [chart, result, resolved],
  );
  const layout = useMemo(
    () => buildLayout(chart, result, currentTime, chartPalette(resolved)),
    [chart, result, currentTime, resolved],
  );

  return (
    <section className="panel" aria-labelledby="charts-title">
      <h2 id="charts-title" className="sr-only">
        Gráficos
      </h2>
      <div className="tabs" role="tablist" aria-label="Gráficos">
        {TABS.map((tab) => (
          <button
            key={tab.id}
            type="button"
            role="tab"
            className="tab"
            aria-selected={chart === tab.id}
            onClick={() => setChart(tab.id)}
          >
            {tab.label}
          </button>
        ))}
      </div>
      <Plot
        data={data}
        layout={layout}
        ariaLabel={`Gráfico de ${TABS.find((t) => t.id === chart)?.label ?? ""}`}
        onHoverX={timeBased ? onHoverTime : undefined}
        onSelectX={timeBased ? onSelectWindow : undefined}
        onClickFrame={onClickFrame}
      />
      <p className="field__hint" style={{ color: palette.muted }}>
        {timeBased
          ? "Arraste no gráfico para escolher a janela do ajuste; passe o cursor para levar o vídeo ao instante; clique em um ponto para selecioná-lo."
          : "A trajetória usa a mesma escala nos dois eixos."}
      </p>
    </section>
  );
}
