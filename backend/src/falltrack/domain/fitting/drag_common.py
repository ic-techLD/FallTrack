"""Infraestrutura numérica compartilhada pelos modelos com arrasto."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
from scipy.optimize import least_squares

from ..errors import FitError, InsufficientDataError
from ..types import FloatArray
from .base import covariance_from_jacobian
from .free_fall import fit_free_fall

INITIAL_DRAG = 0.1
MAX_DRAG = 1e3
MAX_FUNCTION_EVALUATIONS = 400
MIN_GRAVITY_GUESS = 1e-6

StateFunction = Callable[
    [FloatArray, float, float, float, float], tuple[FloatArray, FloatArray, FloatArray]
]


@dataclass(frozen=True)
class DragSolution:
    """Parâmetros ajustados (y0, v0, coeficiente de arrasto, g) e covariância."""

    y0: float
    v0: float
    drag: float
    gravity: float
    gravity_is_free: bool
    covariance: FloatArray | None
    predicted: FloatArray
    residuals: FloatArray
    t_ref: float
    n_params: int


def solve_drag_fit(
    t: FloatArray, y: FloatArray, state: StateFunction, g_fixed: float | None, min_points: int
) -> DragSolution:
    """Ajuste não linear (trust region reflective) com chute inicial da queda livre.

    Com ``g_fixed`` informado (vídeo calibrado em metros) estima-se só o arrasto;
    sem ele, ``g`` também é estimado, o que torna o problema mal condicionado
    para quedas curtas, e isso aparece nas incertezas.
    """
    if t.size < min_points:
        raise InsufficientDataError(
            f"O modelo com arrasto precisa de pelo menos {min_points} pontos válidos."
        )
    seed = fit_free_fall(t, y, unit="")
    t_ref = float(t[0])
    tau = t - t_ref
    gravity_is_free = g_fixed is None
    y0_guess = seed.parameters[0].value
    v0_guess = seed.parameters[1].value
    g_guess = max(abs(seed.parameters[2].value), MIN_GRAVITY_GUESS)

    start = [y0_guess, v0_guess, INITIAL_DRAG] + ([g_guess] if gravity_is_free else [])
    lower = [-np.inf, -np.inf, 0.0] + ([0.0] if gravity_is_free else [])
    upper = [np.inf, np.inf, MAX_DRAG] + ([np.inf] if gravity_is_free else [])

    def unpack(params: FloatArray) -> tuple[float, float, float, float]:
        gravity = float(params[3]) if gravity_is_free else float(g_fixed or 0.0)
        return float(params[0]), float(params[1]), float(params[2]), gravity

    def residual(params: FloatArray) -> FloatArray:
        y0, v0, drag, gravity = unpack(params)
        return state(tau, y0, v0, gravity, drag)[0] - y

    try:
        solution = least_squares(
            residual,
            np.asarray(start),
            bounds=(lower, upper),
            x_scale="jac",
            max_nfev=MAX_FUNCTION_EVALUATIONS,
        )
    except (ValueError, ArithmeticError) as exc:
        raise FitError("O ajuste com arrasto não convergiu para estes dados.") from exc
    if not solution.success or not np.all(np.isfinite(solution.x)):
        raise FitError("O ajuste com arrasto não convergiu para estes dados.")

    y0, v0, drag, gravity = unpack(solution.x)
    residuals = -np.asarray(solution.fun, dtype=np.float64)
    return DragSolution(
        y0=y0,
        v0=v0,
        drag=drag,
        gravity=gravity,
        gravity_is_free=gravity_is_free,
        covariance=covariance_from_jacobian(np.asarray(solution.jac, dtype=np.float64), residuals),
        predicted=y - residuals,
        residuals=residuals,
        t_ref=t_ref,
        n_params=len(start),
    )
