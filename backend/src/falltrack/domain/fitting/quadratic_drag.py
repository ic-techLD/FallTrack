"""Queda com arrasto proporcional ao quadrado da velocidade: dv/dt = -g - c·v·|v|.

O termo v·|v| faz o arrasto sempre se opor ao movimento, então o modelo cobre
subida e descida. A solução é analítica por trechos, com v_t = sqrt(g/c),
escala de tempo T = v_t/g e de comprimento L = v_t²/g:

    subida (antes do ápice t_a):  v = v_t·tan(σ),   y = y_a + L·ln cos(σ),   σ = (t_a - τ)/T
    descida (depois do ápice):    v = -v_t·tanh(s), y = y_a - L·ln cosh(s),  s = (τ - t_a)/T
    queda acima de v_t:           v = -v_t·coth(ψ), y = y0 - L·[ln sinh(ψ) - ln sinh(ψ0)]

Funções logarítmicas usam séries para argumentos pequenos, o que mantém a
precisão quando c → 0 (L muito grande).
"""

from __future__ import annotations

import math

import numpy as np

from ..types import FloatArray
from .base import FitResult, ParameterEstimate, compute_metrics, stderr_at
from .drag_common import solve_drag_fit

MODEL_NAME = "quadratic_drag"
MIN_POINTS = 5
SMALL_DRAG = 1e-12
SERIES_LIMIT = 1e-3
LN2 = math.log(2.0)


def _log_cosh(s: FloatArray) -> FloatArray:
    a = np.abs(s)
    series = a**2 / 2 - a**4 / 12
    stable = a + np.log1p(np.exp(-2 * a)) - LN2
    return np.where(a < SERIES_LIMIT, series, stable)


def _log_cos(sigma: FloatArray) -> FloatArray:
    series = -(sigma**2) / 2 - sigma**4 / 12
    with np.errstate(invalid="ignore", divide="ignore"):
        direct = np.log(np.cos(sigma))
    return np.where(np.abs(sigma) < SERIES_LIMIT, series, direct)


def _log_sinh(s: FloatArray) -> FloatArray:
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.asarray(s + np.log1p(-np.exp(-2 * s)) - LN2, dtype=np.float64)


def _free_fall(
    tau: FloatArray, y0: float, v0: float, gravity: float
) -> tuple[FloatArray, FloatArray, FloatArray]:
    velocity = v0 - gravity * tau
    return y0 + v0 * tau - 0.5 * gravity * tau**2, velocity, np.full_like(tau, -gravity)


def quadratic_drag_state(
    tau: FloatArray, y0: float, v0: float, gravity: float, drag: float
) -> tuple[FloatArray, FloatArray, FloatArray]:
    """Posição, velocidade e aceleração em ``tau`` (pode ser negativo).

    Instantes fora do domínio físico (antes de uma velocidade infinita) saem NaN.
    """
    if drag < SMALL_DRAG or gravity <= 0:
        return _free_fall(tau, y0, v0, gravity)
    terminal = math.sqrt(gravity / drag)
    time_scale = terminal / gravity
    length = terminal * terminal / gravity
    if v0 <= -terminal:
        velocity, position = _faster_than_terminal(tau, y0, -v0, terminal, time_scale, length)
    else:
        velocity, position = _with_apex(tau, y0, v0, terminal, time_scale, length)
    return position, velocity, -gravity - drag * velocity * np.abs(velocity)


def _with_apex(
    tau: FloatArray, y0: float, v0: float, terminal: float, time_scale: float, length: float
) -> tuple[FloatArray, FloatArray]:
    if v0 > 0:
        theta0 = math.atan(v0 / terminal)
        apex_time = time_scale * theta0
        apex_y = y0 - length * float(_log_cos(np.array([theta0]))[0])
    else:
        phi0 = math.atanh(-v0 / terminal)
        apex_time = -time_scale * phi0
        apex_y = y0 + length * float(_log_cosh(np.array([phi0]))[0])
    falling = tau >= apex_time
    s = np.where(falling, (tau - apex_time) / time_scale, 0.0)
    sigma = np.where(falling, 0.0, (apex_time - tau) / time_scale)
    valid_rise = sigma < math.pi / 2
    with np.errstate(invalid="ignore", over="ignore"):
        velocity = np.where(
            falling, -terminal * np.tanh(s), np.where(valid_rise, terminal * np.tan(sigma), np.nan)
        )
        position = np.where(
            falling,
            apex_y - length * _log_cosh(s),
            np.where(valid_rise, apex_y + length * _log_cos(sigma), np.nan),
        )
    return np.asarray(velocity, dtype=np.float64), np.asarray(position, dtype=np.float64)


def _faster_than_terminal(
    tau: FloatArray, y0: float, speed0: float, terminal: float, time_scale: float, length: float
) -> tuple[FloatArray, FloatArray]:
    if math.isclose(speed0, terminal):
        return np.full_like(tau, -terminal), y0 - terminal * tau
    psi0 = 0.5 * math.log((speed0 + terminal) / (speed0 - terminal))
    psi = psi0 + tau / time_scale
    valid = psi > 0
    safe = np.where(valid, psi, 1.0)
    velocity = np.where(valid, -terminal / np.tanh(safe), np.nan)
    position = np.where(
        valid, y0 - length * (_log_sinh(safe) - _log_sinh(np.array([psi0]))[0]), np.nan
    )
    return np.asarray(velocity, dtype=np.float64), np.asarray(position, dtype=np.float64)


def fit_quadratic_drag(t: FloatArray, y: FloatArray, unit: str, g_fixed: float | None) -> FitResult:
    """Ajusta o modelo de arrasto quadrático."""
    sol = solve_drag_fit(t, y, quadratic_drag_state, g_fixed, MIN_POINTS)
    se_c = stderr_at(sol.covariance, 2)
    se_g = stderr_at(sol.covariance, 3) if sol.gravity_is_free else None
    parameters = [
        ParameterEstimate("y0", sol.y0, stderr_at(sol.covariance, 0), unit),
        ParameterEstimate("v0", sol.v0, stderr_at(sol.covariance, 1), f"{unit}/s"),
        ParameterEstimate("c", sol.drag, se_c, f"1/{unit}"),
        ParameterEstimate("g", sol.gravity, se_g, f"{unit}/s²"),
    ]
    if sol.drag > SMALL_DRAG:
        terminal = math.sqrt(sol.gravity / sol.drag)
        se_terminal = None if se_c is None else 0.5 * terminal * se_c / sol.drag
        parameters.append(ParameterEstimate("v_terminal", terminal, se_terminal, f"{unit}/s"))

    def evaluate(times: FloatArray) -> tuple[FloatArray, FloatArray, FloatArray]:
        return quadratic_drag_state(times - sol.t_ref, sol.y0, sol.v0, sol.gravity, sol.drag)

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
