"""Ajuste polinomial linear por mínimos quadrados, com covariância."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..errors import InsufficientDataError
from ..types import FloatArray
from .base import covariance_from_jacobian


@dataclass(frozen=True)
class PolynomialFit:
    """Coeficientes em ordem crescente de grau, no tempo relativo ``t - t_ref``."""

    coefficients: FloatArray
    covariance: FloatArray | None
    predicted: FloatArray
    residuals: FloatArray
    t_ref: float


def fit_polynomial(t: FloatArray, values: FloatArray, degree: int) -> PolynomialFit:
    """Ajusta um polinômio de grau ``degree``. Exige ao menos um grau de liberdade."""
    if t.size <= degree + 1:
        raise InsufficientDataError(
            f"São necessários pelo menos {degree + 2} pontos válidos para este ajuste."
        )
    t_ref = float(t[0])
    design = np.vander(t - t_ref, degree + 1, increasing=True)
    coefficients, *_ = np.linalg.lstsq(design, values, rcond=None)
    predicted = design @ coefficients
    residuals = values - predicted
    return PolynomialFit(
        coefficients=np.asarray(coefficients, dtype=np.float64),
        covariance=covariance_from_jacobian(design, residuals),
        predicted=predicted,
        residuals=residuals,
        t_ref=t_ref,
    )
