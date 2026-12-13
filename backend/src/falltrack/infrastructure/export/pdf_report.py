"""Relatório em PDF com Matplotlib (sem dependências extras).

Usa ``Figure`` diretamente, sem ``pyplot``, para ser seguro em threads.
"""

from __future__ import annotations

import io
import math
from collections.abc import Sequence

from matplotlib.axes import Axes
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.figure import Figure

from ...application.dto import AnalysisResultOut, FitOut, RowOut
from ...application.ports import ReportData

A4_PORTRAIT = (8.27, 11.69)
ACCENT = "#c2410c"
INK = "#1b1d1f"
MUTED = "#8a8f94"
TITLE_SIZE = 18
BODY_SIZE = 9.5
LINE_STEP = 0.022
MODEL_LABELS = {
    "free_fall": "Queda livre",
    "linear_drag": "Arrasto linear",
    "quadratic_drag": "Arrasto quadrático",
    "uniform": "Uniforme",
    "uniform_acceleration": "Uniformemente variado",
}
PARAMETER_LABELS = {
    "y0": "Posição inicial y0",
    "v0": "Velocidade inicial v0",
    "a": "Aceleração a",
    "g": "Gravidade g",
    "k": "Coeficiente k",
    "c": "Coeficiente c",
    "v_terminal": "Velocidade terminal",
    "x0": "Posição inicial x0",
    "vx": "Velocidade vx",
    "ax": "Aceleração ax",
}


class MatplotlibReportRenderer:
    """Implementação de ``ReportRenderer``."""

    def render_pdf(self, report: ReportData) -> bytes:
        """Três páginas: resumo, cinemática e ajuste."""
        buffer = io.BytesIO()
        with PdfPages(buffer) as pdf:
            for figure in (
                _summary_page(report),
                _kinematics_page(report.result),
                _fit_page(report.result),
            ):
                pdf.savefig(figure)
        return buffer.getvalue()


def _escape(text: str) -> str:
    """Evita que '$' em nomes vire fórmula matemática no Matplotlib."""
    return text.replace("$", r"\$")


def _number(value: float | None, decimals: int = 4) -> str:
    if value is None or not math.isfinite(value):
        return "-"
    return f"{value:.{decimals}f}".replace(".", ",")


def _with_error(value: float | None, error: float | None, unit: str, decimals: int = 4) -> str:
    text = _number(value, decimals)
    if error is not None:
        text += f" ± {_number(error, decimals)}"
    return f"{text} {unit}".strip()


class _TextPage:
    """Escreve linhas de texto de cima para baixo em uma figura."""

    def __init__(self, figure: Figure) -> None:
        self._figure = figure
        self._y = 0.94

    def title(self, text: str) -> None:
        self._figure.text(
            0.08, self._y, _escape(text), fontsize=TITLE_SIZE, color=INK, weight="bold"
        )
        self._y -= LINE_STEP * 2

    def heading(self, text: str) -> None:
        self._y -= LINE_STEP * 0.5
        self._figure.text(
            0.08, self._y, text.upper(), fontsize=BODY_SIZE, color=ACCENT, weight="bold"
        )
        self._y -= LINE_STEP

    def line(self, label: str, value: str = "") -> None:
        self._figure.text(0.08, self._y, _escape(label), fontsize=BODY_SIZE, color=INK)
        if value:
            self._figure.text(
                0.55, self._y, _escape(value), fontsize=BODY_SIZE, color=INK, family="monospace"
            )
        self._y -= LINE_STEP


def _summary_page(report: ReportData) -> Figure:
    figure = Figure(figsize=A4_PORTRAIT)
    result = report.result
    unit = result.unit
    page = _TextPage(figure)
    page.title(f"FallTrack: {report.analysis_name}")
    page.line("Vídeo", report.video_name)
    page.line("Gerado em", report.generated_at.strftime("%d/%m/%Y %H:%M UTC"))
    meta = report.metadata
    page.line("Resolução e FPS", f"{meta.width} x {meta.height} px, {_number(meta.fps, 3)} FPS")
    page.line(
        "Janela analisada",
        f"{_number(result.window.start_s, 3)} s a {_number(result.window.end_s, 3)} s",
    )
    page.line("Unidade", "metro (calibrado)" if result.is_metric else "pixel (sem calibração)")

    settings = report.settings
    page.heading("Parâmetros usados")
    page.line("Modelo", MODEL_LABELS.get(settings.fit.model, settings.fit.model))
    page.line(
        "Suavização",
        f"Savitzky-Golay, janela {settings.smoothing.window}, ordem {settings.smoothing.polyorder}"
        if settings.smoothing.method == "savgol"
        else "nenhuma",
    )
    if settings.calibration.scale is not None:
        scale = settings.calibration.scale
        page.line("Referência de escala", f"{_number(scale.distance, 3)} {scale.unit}")
    page.line("g de referência", f"{_number(settings.fit.g_reference, 5)} m/s²")
    page.line(
        "Pontos usados / quadros na janela", f"{result.counts.used} / {result.counts.in_window}"
    )
    page.line(
        "Excluídos / corrigidos / outliers",
        f"{result.counts.excluded} / {result.counts.corrected} / {result.counts.outliers}",
    )

    if result.gravity is not None:
        gravity = result.gravity
        page.heading("Comparação com g")
        page.line(
            "Aceleração estimada (queda livre)",
            _with_error(gravity.estimate, gravity.stderr, "m/s²"),
        )
        page.line("Erro relativo", f"{_number((gravity.relative_error or 0) * 100, 2)} %")
    if result.fall is not None:
        fall = result.fall
        page.heading("Queda")
        page.line("Altura de queda", f"{_number(fall.fall_height)} {unit}")
        page.line("Tempo de queda", f"{_number(fall.fall_time)} s")
        page.line("Velocidade ao final da janela", f"{_number(fall.impact_speed)} {unit}/s")
    if result.vertical_fit is not None:
        _fit_lines(page, result.vertical_fit)
    if result.comparisons:
        page.heading("Comparação de modelos")
        for fit in result.comparisons:
            m = fit.metrics
            page.line(
                MODEL_LABELS.get(fit.model, fit.model),
                f"R² {_number(m.r_squared, 5)}  RMSE {_number(m.rmse, 5)}  AIC {_number(m.aic, 1)}",
            )
    if result.warnings:
        page.heading("Avisos")
        for warning in result.warnings:
            page.line(warning)
    return figure


def _fit_lines(page: _TextPage, fit: FitOut) -> None:
    page.heading(f"Ajuste: {MODEL_LABELS.get(fit.model, fit.model)}")
    for parameter in fit.parameters:
        page.line(
            PARAMETER_LABELS.get(parameter.name, parameter.name),
            _with_error(parameter.value, parameter.stderr, parameter.unit),
        )
    page.line("R² / RMSE", f"{_number(fit.metrics.r_squared, 5)} / {_number(fit.metrics.rmse, 5)}")


def _used_rows(result: AnalysisResultOut) -> list[RowOut]:
    return [
        r
        for r in result.rows
        if r.in_window and r.y is not None and r.status in ("detected", "corrected")
    ]


def _style(axes: Axes, title: str, ylabel: str) -> None:
    axes.set_title(title, fontsize=10, loc="left", color=INK)
    axes.set_xlabel("tempo (s)", fontsize=8)
    axes.set_ylabel(ylabel, fontsize=8)
    axes.grid(True, linewidth=0.4, alpha=0.4)
    axes.tick_params(labelsize=7)
    for side in ("top", "right"):
        axes.spines[side].set_visible(False)


def _floats(values: Sequence[float | None]) -> list[float]:
    return [math.nan if v is None else v for v in values]


def _series(rows: Sequence[RowOut], field: str) -> tuple[list[float], list[float]]:
    pairs = [(r.t, getattr(r, field)) for r in rows if getattr(r, field) is not None]
    return [p[0] for p in pairs], [p[1] for p in pairs]


def _kinematics_page(result: AnalysisResultOut) -> Figure:
    figure = Figure(figsize=A4_PORTRAIT)
    unit = result.unit
    rows = _used_rows(result)
    axes = figure.subplots(3, 1)
    for ax, field, curve_field, title, ylabel in (
        (axes[0], "y", "y", "Posição vertical", f"y ({unit})"),
        (axes[1], "vy", "vy", "Velocidade vertical", f"vy ({unit}/s)"),
        (axes[2], "ay", "ay", "Aceleração vertical", f"ay ({unit}/s²)"),
    ):
        times, values = _series(rows, field)
        ax.plot(times, values, "o", markersize=2.5, color=INK, label="medido")
        if result.curve is not None:
            curve_values = _floats(getattr(result.curve, curve_field))
            ax.plot(result.curve.t, curve_values, color=ACCENT, linewidth=1.4, label="modelo")
        _style(ax, title, ylabel)
        ax.legend(fontsize=7, frameon=False)
    figure.tight_layout(rect=(0.04, 0.04, 0.96, 0.96))
    return figure


def _fit_page(result: AnalysisResultOut) -> Figure:
    figure = Figure(figsize=A4_PORTRAIT)
    unit = result.unit
    rows = _used_rows(result)
    residual_axes, trajectory_axes = figure.subplots(2, 1)
    times, residuals = _series(rows, "residual")
    residual_axes.axhline(0.0, color=MUTED, linewidth=0.8)
    residual_axes.plot(times, residuals, "o", markersize=2.5, color=INK)
    _style(residual_axes, "Resíduos do ajuste vertical", f"resíduo ({unit})")
    xs = [r.x for r in rows if r.x is not None and r.y is not None]
    ys = [r.y for r in rows if r.x is not None and r.y is not None]
    trajectory_axes.plot(xs, ys, "o", markersize=2.5, color=INK, label="medido")
    if result.curve is not None:
        trajectory_axes.plot(
            _floats(result.curve.x),
            _floats(result.curve.y),
            color=ACCENT,
            linewidth=1.4,
            label="modelo",
        )
    _style(trajectory_axes, "Trajetória 2D", f"y ({unit})")
    trajectory_axes.set_xlabel(f"x ({unit})", fontsize=8)
    trajectory_axes.set_aspect("equal", adjustable="datalim")
    trajectory_axes.legend(fontsize=7, frameon=False)
    figure.tight_layout(rect=(0.04, 0.04, 0.96, 0.96))
    return figure
