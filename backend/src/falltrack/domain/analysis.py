"""Análise completa de uma trajetória: puro, sem I/O, testável isoladamente.

Fluxo:
    rastreamento + edições -> conversão para o referencial físico
    -> recorte da janela de tempo -> ajuste do modelo vertical
    -> outliers (e, opcionalmente, reajuste sem eles)
    -> derivadas suavizadas -> ajuste horizontal -> comparação de modelos
    -> comparação com g -> resumo da queda -> curva para sobrepor ao vídeo
"""

from __future__ import annotations

import functools
import math
from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np

from .calibration import Calibration
from .constants import STANDARD_GRAVITY
from .errors import DomainError, InvalidInputError
from .events import FallSummary, summarize_fall
from .fitting.base import FitResult
from .fitting.free_fall import fit_free_fall
from .fitting.horizontal import fit_horizontal
from .fitting.registry import VerticalModel, fit_vertical
from .outliers import robust_outliers
from .smoothing import Derivatives, SmoothingOptions, differentiate
from .track import EditedTrack, PointStatus, Track, TrackEdits, apply_edits
from .types import BoolArray, FloatArray

CURVE_SAMPLES = 240
MISSING_WARNING_RATIO = 0.2
FEW_POINTS_WARNING = 10
GRAVITY_WARNING_RATIO = 0.10


@dataclass(frozen=True, slots=True)
class TimeWindow:
    """Intervalo de tempo [start, end] em segundos de vídeo."""

    start: float
    end: float

    def __post_init__(self) -> None:
        if not (math.isfinite(self.start) and math.isfinite(self.end)) or self.end <= self.start:
            raise InvalidInputError("A janela de tempo deve ter fim maior que o início.")


@dataclass(frozen=True, slots=True)
class AnalysisOptions:
    """Opções de cálculo escolhidas pelo usuário."""

    model: VerticalModel = VerticalModel.FREE_FALL
    smoothing: SmoothingOptions = field(default_factory=SmoothingOptions)
    window: TimeWindow | None = None
    horizontal_degree: int = 1
    g_reference: float = STANDARD_GRAVITY
    outlier_threshold: float = 3.5
    exclude_outliers: bool = False
    compare_models: bool = True

    def __post_init__(self) -> None:
        if self.horizontal_degree not in (1, 2):
            raise InvalidInputError("O grau do ajuste horizontal deve ser 1 ou 2.")
        if not math.isfinite(self.g_reference) or self.g_reference <= 0:
            raise InvalidInputError("A gravidade de referência deve ser positiva.")
        if self.outlier_threshold <= 0:
            raise InvalidInputError("O limiar de outliers deve ser positivo.")


@dataclass(frozen=True, slots=True)
class FrameRow:
    """Linha da tabela quadro a quadro. Valores ausentes ficam como ``None``."""

    frame: int
    t: float
    status: PointStatus
    in_window: bool
    outlier: bool
    x_px: float | None
    y_px: float | None
    x: float | None
    y: float | None
    vx: float | None
    vy: float | None
    ax: float | None
    ay: float | None
    y_fit: float | None
    residual: float | None


@dataclass(frozen=True, slots=True)
class GravityComparison:
    """Aceleração estimada pela queda livre comparada com g de referência."""

    estimate: float
    stderr: float | None
    reference: float
    relative_error: float
    z_score: float | None


@dataclass(frozen=True, slots=True)
class Curve:
    """Modelo amostrado densamente na janela, nos dois referenciais."""

    t: FloatArray
    x: FloatArray
    y: FloatArray
    vy: FloatArray
    ay: FloatArray
    x_px: FloatArray
    y_px: FloatArray


@dataclass(frozen=True, slots=True)
class Counts:
    """Contagem de quadros por situação."""

    total: int
    detected: int
    missing: int
    excluded: int
    corrected: int
    in_window: int
    used: int
    outliers: int


@dataclass(frozen=True)
class AnalysisResult:
    """Resultado completo de uma análise."""

    unit: str
    is_metric: bool
    tilt_deg: float
    window: TimeWindow
    rows: tuple[FrameRow, ...]
    vertical_fit: FitResult | None
    horizontal_fit: FitResult | None
    comparisons: tuple[FitResult, ...]
    gravity: GravityComparison | None
    fall: FallSummary | None
    curve: Curve | None
    counts: Counts
    warnings: tuple[str, ...]
    fit_error: str | None


@dataclass
class _Workspace:
    """Estado intermediário da análise (evita funções com muitos parâmetros)."""

    edited: EditedTrack
    x_world: FloatArray
    y_world: FloatArray
    in_window: BoolArray
    used: BoolArray
    outliers: BoolArray
    warnings: list[str] = field(default_factory=list)


def run_analysis(
    track: Track, calibration: Calibration, edits: TrackEdits, options: AnalysisOptions
) -> AnalysisResult:
    """Executa a análise completa sobre um rastreamento."""
    edited = apply_edits(track, edits)
    window = _effective_window(edited.t, options.window)
    x_world, y_world = calibration.to_world(edited.x_px, edited.y_px)
    in_window = (edited.t >= window.start) & (edited.t <= window.end)
    ws = _Workspace(
        edited=edited,
        x_world=x_world,
        y_world=y_world,
        in_window=in_window,
        used=edited.usable & in_window,
        outliers=np.zeros(edited.t.size, dtype=bool),
    )
    unit = calibration.unit
    g_fixed = options.g_reference if calibration.is_metric else None

    vertical, fit_error = _fit_with_outliers(ws, options, unit, g_fixed)
    t_used = edited.t[ws.used]
    derivatives_x, derivatives_y = _derivatives(ws, options.smoothing)
    horizontal = _try_fit(
        lambda: fit_horizontal(t_used, x_world[ws.used], options.horizontal_degree, unit)
    )
    comparisons = _compare_models(ws, options, unit, g_fixed, vertical)
    gravity = _gravity_comparison(ws, options, unit, comparisons) if calibration.is_metric else None
    fall = (
        summarize_fall(vertical, horizontal, float(t_used[0]), float(t_used[-1]))
        if vertical is not None
        else None
    )
    curve = _curve(vertical, horizontal, calibration, ws) if vertical is not None else None

    _collect_warnings(ws, calibration, options, gravity)
    return AnalysisResult(
        unit=unit,
        is_metric=calibration.is_metric,
        tilt_deg=calibration.axes.tilt_deg,
        window=window,
        rows=_rows(ws, vertical, derivatives_x, derivatives_y),
        vertical_fit=vertical,
        horizontal_fit=horizontal,
        comparisons=comparisons,
        gravity=gravity,
        fall=fall,
        curve=curve,
        counts=_counts(ws),
        warnings=tuple(ws.warnings),
        fit_error=fit_error,
    )


def _effective_window(t: FloatArray, requested: TimeWindow | None) -> TimeWindow:
    if t.size == 0:
        raise InvalidInputError("O rastreamento está vazio.")
    first, last = float(t[0]), float(t[-1])
    if requested is None:
        return TimeWindow(first, last if last > first else first + 1e-6)
    start, end = max(requested.start, first), min(requested.end, last)
    if end <= start:
        raise InvalidInputError("A janela de tempo escolhida não contém quadros rastreados.")
    return TimeWindow(start, end)


def _fit_with_outliers(
    ws: _Workspace, options: AnalysisOptions, unit: str, g_fixed: float | None
) -> tuple[FitResult | None, str | None]:
    candidates = ws.used.copy()
    try:
        fit = fit_vertical(
            options.model, ws.edited.t[candidates], ws.y_world[candidates], unit, g_fixed
        )
        ws.outliers[candidates] = robust_outliers(fit.residuals, options.outlier_threshold)
        if options.exclude_outliers and ws.outliers.any():
            ws.used = candidates & ~ws.outliers
            fit = fit_vertical(
                options.model, ws.edited.t[ws.used], ws.y_world[ws.used], unit, g_fixed
            )
    except DomainError as exc:
        return None, exc.message
    return fit, None


def _derivatives(
    ws: _Workspace, smoothing: SmoothingOptions
) -> tuple[Derivatives | None, Derivatives | None]:
    t_used = ws.edited.t[ws.used]
    try:
        return (
            differentiate(t_used, ws.x_world[ws.used], smoothing),
            differentiate(t_used, ws.y_world[ws.used], smoothing),
        )
    except DomainError as exc:
        ws.warnings.append(exc.message)
        return None, None


def _compare_models(
    ws: _Workspace,
    options: AnalysisOptions,
    unit: str,
    g_fixed: float | None,
    selected: FitResult | None,
) -> tuple[FitResult, ...]:
    if selected is None:
        return ()
    if not options.compare_models:
        return (selected,)
    t_used, y_used = ws.edited.t[ws.used], ws.y_world[ws.used]
    results: list[FitResult] = []
    for model in VerticalModel:
        if model is options.model:
            results.append(selected)
            continue
        fitted = _try_fit(functools.partial(fit_vertical, model, t_used, y_used, unit, g_fixed))
        if fitted is not None:
            results.append(fitted)
    return tuple(results)


def _gravity_comparison(
    ws: _Workspace, options: AnalysisOptions, unit: str, comparisons: tuple[FitResult, ...]
) -> GravityComparison | None:
    free_fall = next((f for f in comparisons if f.model == VerticalModel.FREE_FALL), None)
    if free_fall is None:
        free_fall = _try_fit(lambda: fit_free_fall(ws.edited.t[ws.used], ws.y_world[ws.used], unit))
    if free_fall is None or free_fall.acceleration is None:
        return None
    estimate = free_fall.acceleration.value
    stderr = free_fall.acceleration.stderr
    reference = options.g_reference
    return GravityComparison(
        estimate=estimate,
        stderr=stderr,
        reference=reference,
        relative_error=(estimate - reference) / reference,
        z_score=(estimate - reference) / stderr if stderr else None,
    )


def _curve(
    vertical: FitResult, horizontal: FitResult | None, calibration: Calibration, ws: _Workspace
) -> Curve:
    t_used = ws.edited.t[ws.used]
    times = np.linspace(float(t_used[0]), float(t_used[-1]), CURVE_SAMPLES)
    y, vy, ay = vertical.evaluate(times)
    if horizontal is not None:
        x = horizontal.evaluate(times)[0]
    else:
        x = np.full_like(times, float(np.nanmean(ws.x_world[ws.used])))
    x_px, y_px = calibration.to_pixel(x, y)
    return Curve(t=times, x=x, y=y, vy=vy, ay=ay, x_px=x_px, y_px=y_px)


def _rows(
    ws: _Workspace, vertical: FitResult | None, dx: Derivatives | None, dy: Derivatives | None
) -> tuple[FrameRow, ...]:
    edited = ws.edited
    count = edited.t.size
    vx = np.full(count, np.nan)
    vy = np.full(count, np.nan)
    ax = np.full(count, np.nan)
    ay = np.full(count, np.nan)
    if dx is not None and dy is not None:
        vx[ws.used], ax[ws.used] = dx.first, dx.second
        vy[ws.used], ay[ws.used] = dy.first, dy.second
    y_fit = np.full(count, np.nan)
    if vertical is not None:
        y_fit[ws.in_window] = vertical.evaluate(edited.t[ws.in_window])[0]
    residual = ws.y_world - y_fit
    return tuple(
        FrameRow(
            frame=int(edited.frames[i]),
            t=float(edited.t[i]),
            status=edited.status[i],
            in_window=bool(ws.in_window[i]),
            outlier=bool(ws.outliers[i]),
            x_px=_opt(edited.x_px[i]),
            y_px=_opt(edited.y_px[i]),
            x=_opt(ws.x_world[i]),
            y=_opt(ws.y_world[i]),
            vx=_opt(vx[i]),
            vy=_opt(vy[i]),
            ax=_opt(ax[i]),
            ay=_opt(ay[i]),
            y_fit=_opt(y_fit[i]),
            residual=_opt(residual[i]),
        )
        for i in range(count)
    )


def _counts(ws: _Workspace) -> Counts:
    statuses = ws.edited.status
    return Counts(
        total=len(statuses),
        detected=sum(s is PointStatus.DETECTED for s in statuses),
        missing=sum(s is PointStatus.MISSING for s in statuses),
        excluded=sum(s is PointStatus.EXCLUDED for s in statuses),
        corrected=sum(s is PointStatus.CORRECTED for s in statuses),
        in_window=int(ws.in_window.sum()),
        used=int(ws.used.sum()),
        outliers=int(ws.outliers.sum()),
    )


def _collect_warnings(
    ws: _Workspace,
    calibration: Calibration,
    options: AnalysisOptions,
    gravity: GravityComparison | None,
) -> None:
    if not calibration.is_metric:
        ws.warnings.append(
            "Sem calibração de escala: posições, velocidades e acelerações estão em pixels."
        )
    in_window = int(ws.in_window.sum())
    missing = sum(
        1 for i in np.nonzero(ws.in_window)[0] if ws.edited.status[i] is PointStatus.MISSING
    )
    if in_window and missing / in_window > MISSING_WARNING_RATIO:
        ws.warnings.append(
            f"{missing / in_window:.0%} dos quadros da janela não têm o objeto detectado."
        )
    if 0 < int(ws.used.sum()) < FEW_POINTS_WARNING:
        ws.warnings.append("Poucos pontos na janela: as incertezas tendem a ser grandes.")
    outliers = int(ws.outliers.sum())
    if outliers and not options.exclude_outliers:
        ws.warnings.append(f"{outliers} ponto(s) parecem outliers. Considere excluí-los do ajuste.")
    if gravity is not None and abs(gravity.relative_error) > GRAVITY_WARNING_RATIO:
        ws.warnings.append(
            f"A aceleração estimada difere {abs(gravity.relative_error):.0%} de g de referência. "
            "Verifique a calibração, a perspectiva e a janela de tempo."
        )


def _try_fit(action: Callable[[], FitResult]) -> FitResult | None:
    try:
        return action()
    except DomainError:
        return None


def _opt(value: float) -> float | None:
    number = float(value)
    return number if math.isfinite(number) else None
