"""Grandezas derivadas da queda: início, altura, duração e velocidade de impacto."""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .errors import DomainError
from .fitting.base import FitResult
from .types import FloatArray

SEARCH_SAMPLES = 600


@dataclass(frozen=True, slots=True)
class FallSummary:
    """Resumo da queda.

    ``release_time`` é o instante em que a velocidade vertical do modelo vale
    zero (início da queda). Quando ele cai antes da janela observada, o valor é
    extrapolado e ``release_extrapolated`` fica verdadeiro.
    """

    window_start: float
    window_end: float
    release_time: float | None
    release_extrapolated: bool
    fall_time: float
    fall_height: float
    impact_speed: float
    impact_velocity_y: float


def summarize_fall(
    vertical: FitResult, horizontal: FitResult | None, t_start: float, t_end: float
) -> FallSummary:
    """Calcula o resumo da queda a partir dos modelos ajustados."""
    release = _find_release(vertical, t_start, t_end)
    begin = release if release is not None else t_start
    y_begin = _scalar(vertical.evaluate(np.array([begin]))[0])
    y_end_arr, vy_end_arr, _ = vertical.evaluate(np.array([t_end]))
    vy_end = _scalar(vy_end_arr)
    vx_end = 0.0
    if horizontal is not None:
        vx_end = _scalar(horizontal.evaluate(np.array([t_end]))[1])
    return FallSummary(
        window_start=t_start,
        window_end=t_end,
        release_time=release,
        release_extrapolated=release is not None and release < t_start,
        fall_time=t_end - begin,
        fall_height=y_begin - _scalar(y_end_arr),
        impact_speed=math.hypot(vx_end, vy_end),
        impact_velocity_y=vy_end,
    )


def _find_release(fit: FitResult, t_start: float, t_end: float) -> float | None:
    """Último instante em que a velocidade passa de >= 0 para < 0 antes do fim."""
    span = t_end - t_start
    grid = np.linspace(t_start - span, t_end, SEARCH_SAMPLES)
    try:
        _, velocity, _ = fit.evaluate(grid)
    except DomainError:
        return None
    crossings = np.nonzero((velocity[:-1] >= 0) & (velocity[1:] < 0))[0]
    if crossings.size == 0:
        return None
    i = int(crossings[-1])
    v_before, v_after = float(velocity[i]), float(velocity[i + 1])
    fraction = v_before / (v_before - v_after)
    return float(grid[i] + fraction * (grid[i + 1] - grid[i]))


def _scalar(values: FloatArray) -> float:
    return float(values[0])
