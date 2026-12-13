"""Graficos.

Duas saidas possiveis:
  1. series em JSON, desenhadas pela interface (padrao, leve e interativo);
  2. PNG gerado por Matplotlib, para exportar ou imprimir o relatorio.

O backend Agg e obrigatorio: sem ele o Matplotlib tenta abrir uma janela e
trava o servidor.
"""

from __future__ import annotations

import io
from typing import Any, Dict, List

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

CHART_KEYS = ["position_time", "velocity_time", "acceleration_time", "trajectory_xy"]

COLOR_OBSERVED = "#1B4FA8"
COLOR_PREDICTED = "#E0641C"
COLOR_SECONDARY = "#1B7F5A"


def available_charts(series: Dict[str, Any]) -> List[Dict[str, str]]:
    return [{"key": k, "title": series[k]["title"]} for k in CHART_KEYS if k in series]


def render_png(chart: Dict[str, Any], width_px: int = 900, height_px: int = 560,
               dpi: int = 110) -> bytes:
    fig, ax = plt.subplots(figsize=(width_px / dpi, height_px / dpi), dpi=dpi)
    palette = [COLOR_OBSERVED, COLOR_PREDICTED, COLOR_SECONDARY]

    for i, s in enumerate(chart.get("series", [])):
        pts = s.get("points", [])
        xs = [p["x"] for p in pts]
        ys = [p["y"] for p in pts]
        ax.plot(xs, ys,
                linestyle="--" if s.get("dashed") else "-",
                marker="o" if len(xs) <= 40 and not s.get("dashed") else None,
                markersize=3.5, linewidth=1.8,
                color=palette[i % len(palette)], label=s.get("name", f"serie {i+1}"))

    ax.set_title(chart.get("title", ""), fontsize=12, pad=12)
    ax.set_xlabel(chart.get("x_label", ""), fontsize=9)
    ax.set_ylabel(chart.get("y_label", ""), fontsize=9)
    ax.grid(True, linewidth=0.5, alpha=0.35)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    if len(chart.get("series", [])) > 1:
        ax.legend(fontsize=9, frameon=False)

    buf = io.BytesIO()
    fig.tight_layout()
    fig.savefig(buf, format="png")
    plt.close(fig)
    return buf.getvalue()
