"""Queda com arrasto proporcional à velocidade: dv/dt = -g - k·v.

Solução analítica (τ = t - t0, v_t = g/k):
    v(τ) = -v_t + (v0 + v_t)·e^(-kτ)
    y(τ) = y0 - v_t·τ + (v0 + v_t)·(1 - e^(-kτ))/k
"""

from __future__ import annotations

import numpy as np

from ..types import FloatArray
from .base import FitResult, ParameterEstimate, compute_metrics, stderr_at
from .drag_common import solve_drag_fit

MODEL_NAME = "linear_drag"
MIN_POINTS = 5
SMALL_DRAG = 1e-9


def linear_drag_state(
    tau: FloatArray, y0: float, v0: float, gravity: float, drag: float
) -> tuple[FloatArray, FloatArray, FloatArray]:
    """Posição, velocidade e aceleração no instante relativo ``tau``."""
    if drag < SMALL_DRAG:
        velocity = v0 - gravity * tau
        position = y0 + v0 * tau - 0.5 * gravity * tau**2
        return position, velocity, np.full_like(tau, -gravity)
    terminal = gravity / drag
    decay = np.exp(-drag * tau)
    growth = -np.expm1(-drag * tau) / drag
    velocity = -terminal + (v0 + terminal) * decay
    position = y0 - terminal * tau + (v0 + terminal) * growth
    return position, velocity, -gravity - drag * velocity


def fit_linear_drag(t: FloatArray, y: FloatArray, unit: str, g_fixed: float | None) -> FitResult:
    """Ajusta o modelo de arrasto linear."""
    sol = solve_drag_fit(t, y, linear_drag_state, g_fixed, MIN_POINTS)
    se_k = stderr_at(sol.covariance, 2)
    se_g = stderr_at(sol.covariance, 3) if sol.gravity_is_free else None
    parameters = [
        ParameterEstimate("y0", sol.y0, stderr_at(sol.covariance, 0), unit),
        ParameterEstimate("v0", sol.v0, stderr_at(sol.covariance, 1), f"{unit}/s"),
        ParameterEstimate("k", sol.drag, se_k, "1/s"),
        ParameterEstimate("g", sol.gravity, se_g, f"{unit}/s²"),
    ]
    if sol.drag > SMALL_DRAG:
        terminal = sol.gravity / sol.drag
        se_terminal = None if se_k is None else terminal * se_k / sol.drag
        parameters.append(ParameterEstimate("v_terminal", terminal, se_terminal, f"{unit}/s"))

    def evaluate(times: FloatArray) -> tuple[FloatArray, FloatArray, FloatArray]:
        return linear_drag_state(times - sol.t_ref, sol.y0, sol.v0, sol.gravity, sol.drag)

    return FitResult(
        model=MODEL_NAME,
        parameters=tuple(parameters),
        acceleration=(
            ParameterEstimate("g", sol.gravity, se_g, f"{unit}/s²") if sol.gravity_is_free else None
        ),
        metrics=compute_metrics(y, sol.predicted, sol.n_params),
        residuals=sol.residuals,
        evaluate=evaluate,
    )
