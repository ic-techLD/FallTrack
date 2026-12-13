"""Modelo de queda livre: y(t) = y0 + v0·τ + ½·a·τ², com τ = t - t0."""

from __future__ import annotations

import numpy as np

from ..types import FloatArray
from .base import FitResult, ParameterEstimate, compute_metrics, stderr_at
from .polynomial import fit_polynomial

MODEL_NAME = "free_fall"
N_PARAMS = 3


def fit_free_fall(t: FloatArray, y: FloatArray, unit: str) -> FitResult:
    """Ajusta a parábola por mínimos quadrados lineares.

    A aceleração estimada ``a`` é negativa quando o objeto cai (eixo y para cima);
    o parâmetro ``g`` reportado é ``-a``.
    """
    poly = fit_polynomial(t, y, degree=2)
    y0, v0, half_a = (float(c) for c in poly.coefficients)
    a = 2.0 * half_a
    se_half_a = stderr_at(poly.covariance, 2)
    se_a = None if se_half_a is None else 2.0 * se_half_a
    t_ref = poly.t_ref

    def evaluate(times: FloatArray) -> tuple[FloatArray, FloatArray, FloatArray]:
        tau = times - t_ref
        return y0 + v0 * tau + 0.5 * a * tau**2, v0 + a * tau, np.full_like(tau, a)

    return FitResult(
        model=MODEL_NAME,
        parameters=(
            ParameterEstimate("y0", y0, stderr_at(poly.covariance, 0), unit),
            ParameterEstimate("v0", v0, stderr_at(poly.covariance, 1), f"{unit}/s"),
            ParameterEstimate("a", a, se_a, f"{unit}/s²"),
        ),
        acceleration=ParameterEstimate("g", -a, se_a, f"{unit}/s²"),
        metrics=compute_metrics(y, poly.predicted, N_PARAMS),
        residuals=poly.residuals,
        evaluate=evaluate,
    )
