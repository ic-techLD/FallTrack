"""Representação serializável do resultado da análise (API e exportação JSON)."""

from __future__ import annotations

import math

from pydantic import BaseModel

from ..domain.analysis import AnalysisResult, Curve, FrameRow
from ..domain.fitting.base import FitResult, ParameterEstimate
from ..domain.types import FloatArray


class ParameterOut(BaseModel):
    """Parâmetro estimado."""

    name: str
    value: float | None
    stderr: float | None
    unit: str


class MetricsOut(BaseModel):
    """Métricas do ajuste."""

    r_squared: float | None
    rmse: float | None
    aic: float | None
    bic: float | None
    n: int
    n_params: int


class FitOut(BaseModel):
    """Ajuste de um modelo."""

    model: str
    parameters: list[ParameterOut]
    acceleration: ParameterOut | None
    metrics: MetricsOut


class RowOut(BaseModel):
    """Linha quadro a quadro."""

    frame: int
    t: float
    status: str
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


class GravityOut(BaseModel):
    """Comparação com g."""

    estimate: float | None
    stderr: float | None
    reference: float
    relative_error: float | None
    z_score: float | None


class FallOut(BaseModel):
    """Resumo da queda."""

    window_start: float
    window_end: float
    release_time: float | None
    release_extrapolated: bool
    fall_time: float | None
    fall_height: float | None
    impact_speed: float | None
    impact_velocity_y: float | None


class CurveOut(BaseModel):
    """Curva do modelo para gráficos e sobreposição no vídeo."""

    t: list[float]
    x: list[float | None]
    y: list[float | None]
    vy: list[float | None]
    ay: list[float | None]
    x_px: list[float | None]
    y_px: list[float | None]


class CountsOut(BaseModel):
    """Contagem de quadros."""

    total: int
    detected: int
    missing: int
    excluded: int
    corrected: int
    in_window: int
    used: int
    outliers: int


class WindowOut(BaseModel):
    """Janela efetivamente usada."""

    start_s: float
    end_s: float


class AnalysisResultOut(BaseModel):
    """Resultado completo da análise."""

    unit: str
    is_metric: bool
    tilt_deg: float
    window: WindowOut
    rows: list[RowOut]
    vertical_fit: FitOut | None
    horizontal_fit: FitOut | None
    comparisons: list[FitOut]
    gravity: GravityOut | None
    fall: FallOut | None
    curve: CurveOut | None
    counts: CountsOut
    warnings: list[str]
    fit_error: str | None


def result_to_dto(result: AnalysisResult) -> AnalysisResultOut:
    """Converte o resultado do domínio, trocando NaN/infinito por ``None``."""
    gravity = result.gravity
    fall = result.fall
    return AnalysisResultOut(
        unit=result.unit,
        is_metric=result.is_metric,
        tilt_deg=result.tilt_deg,
        window=WindowOut(start_s=result.window.start, end_s=result.window.end),
        rows=[_row(r) for r in result.rows],
        vertical_fit=_fit(result.vertical_fit) if result.vertical_fit else None,
        horizontal_fit=_fit(result.horizontal_fit) if result.horizontal_fit else None,
        comparisons=[_fit(f) for f in result.comparisons],
        gravity=GravityOut(
            estimate=_finite(gravity.estimate),
            stderr=_finite(gravity.stderr),
            reference=gravity.reference,
            relative_error=_finite(gravity.relative_error),
            z_score=_finite(gravity.z_score),
        )
        if gravity
        else None,
        fall=FallOut(
            window_start=fall.window_start,
            window_end=fall.window_end,
            release_time=_finite(fall.release_time),
            release_extrapolated=fall.release_extrapolated,
            fall_time=_finite(fall.fall_time),
            fall_height=_finite(fall.fall_height),
            impact_speed=_finite(fall.impact_speed),
            impact_velocity_y=_finite(fall.impact_velocity_y),
        )
        if fall
        else None,
        curve=_curve(result.curve) if result.curve else None,
        counts=CountsOut(**{name: getattr(result.counts, name) for name in CountsOut.model_fields}),
        warnings=list(result.warnings),
        fit_error=result.fit_error,
    )


def _finite(value: float | None) -> float | None:
    if value is None:
        return None
    return value if math.isfinite(value) else None


def _param(p: ParameterEstimate) -> ParameterOut:
    return ParameterOut(name=p.name, value=_finite(p.value), stderr=_finite(p.stderr), unit=p.unit)


def _fit(fit: FitResult) -> FitOut:
    m = fit.metrics
    return FitOut(
        model=fit.model,
        parameters=[_param(p) for p in fit.parameters],
        acceleration=_param(fit.acceleration) if fit.acceleration else None,
        metrics=MetricsOut(
            r_squared=_finite(m.r_squared),
            rmse=_finite(m.rmse),
            aic=_finite(m.aic),
            bic=_finite(m.bic),
            n=m.n,
            n_params=m.n_params,
        ),
    )


def _row(row: FrameRow) -> RowOut:
    return RowOut(
        frame=row.frame,
        t=row.t,
        status=row.status.value,
        in_window=row.in_window,
        outlier=row.outlier,
        x_px=row.x_px,
        y_px=row.y_px,
        x=row.x,
        y=row.y,
        vx=row.vx,
        vy=row.vy,
        ax=row.ax,
        ay=row.ay,
        y_fit=row.y_fit,
        residual=row.residual,
    )


def _series(values: FloatArray) -> list[float | None]:
    return [_finite(float(v)) for v in values]


def _curve(curve: Curve) -> CurveOut:
    return CurveOut(
        t=[float(v) for v in curve.t],
        x=_series(curve.x),
        y=_series(curve.y),
        vy=_series(curve.vy),
        ay=_series(curve.ay),
        x_px=_series(curve.x_px),
        y_px=_series(curve.y_px),
    )
