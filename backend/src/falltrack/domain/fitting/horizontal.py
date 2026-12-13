"""Ajuste do movimento horizontal: uniforme (grau 1) ou uniformemente variado (grau 2)."""

from __future__ import annotations

import numpy as np

from ..errors import InvalidInputError
from ..types import FloatArray
from .base import FitResult, ParameterEstimate, compute_metrics, stderr_at
from .polynomial import fit_polynomial

UNIFORM = "uniform"
UNIFORM_ACCELERATION = "uniform_acceleration"


def fit_horizontal(t: FloatArray, x: FloatArray, degree: int, unit: str) -> FitResult:
    """Ajusta x(t) por polinômio de grau 1 ou 2."""
    if degree not in (1, 2):
        raise InvalidInputError("O grau do ajuste horizontal deve ser 1 ou 2.")
    poly = fit_polynomial(t, x, degree)
    coefficients = [float(c) for c in poly.coefficients]
    x0, vx = coefficients[0], coefficients[1]
    ax = 2.0 * coefficients[2] if degree == 2 else 0.0
    t_ref = poly.t_ref

    def evaluate(times: FloatArray) -> tuple[FloatArray, FloatArray, FloatArray]:
        tau = times - t_ref
        return x0 + vx * tau + 0.5 * ax * tau**2, vx + ax * tau, np.full_like(tau, ax)

    parameters = [
        ParameterEstimate("x0", x0, stderr_at(poly.covariance, 0), unit),
        ParameterEstimate("vx", vx, stderr_at(poly.covariance, 1), f"{unit}/s"),
    ]
    if degree == 2:
        se = stderr_at(poly.covariance, 2)
        parameters.append(
            ParameterEstimate("ax", ax, None if se is None else 2.0 * se, f"{unit}/s²")
        )
    return FitResult(
        model=UNIFORM if degree == 1 else UNIFORM_ACCELERATION,
        parameters=tuple(parameters),
        acceleration=None,
        metrics=compute_metrics(x, poly.predicted, degree + 1),
        residuals=poly.residuals,
        evaluate=evaluate,
    )
