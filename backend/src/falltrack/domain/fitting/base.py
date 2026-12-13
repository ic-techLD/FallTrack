"""Estruturas comuns aos ajustes: parâmetros, métricas e resultado."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Protocol

import numpy as np

from ..types import FloatArray

_TINY_RSS = 1e-300


@dataclass(frozen=True, slots=True)
class ParameterEstimate:
    """Valor estimado com incerteza padrão (1 desvio) e unidade."""

    name: str
    value: float
    stderr: float | None
    unit: str


class Evaluator(Protocol):
    """Avalia o modelo ajustado em tempos absolutos: (posição, velocidade, aceleração)."""

    def __call__(self, t: FloatArray, /) -> tuple[FloatArray, FloatArray, FloatArray]: ...


@dataclass(frozen=True, slots=True)
class FitMetrics:
    """Métricas de qualidade do ajuste."""

    r_squared: float
    rmse: float
    aic: float
    bic: float
    n: int
    n_params: int


@dataclass(frozen=True)
class FitResult:
    """Resultado de um ajuste de modelo a uma série temporal."""

    model: str
    parameters: tuple[ParameterEstimate, ...]
    acceleration: ParameterEstimate | None
    metrics: FitMetrics
    residuals: FloatArray
    evaluate: Evaluator = field(repr=False, compare=False)

    def parameter(self, name: str) -> ParameterEstimate | None:
        """Busca um parâmetro pelo nome."""
        return next((p for p in self.parameters if p.name == name), None)


def compute_metrics(observed: FloatArray, predicted: FloatArray, n_params: int) -> FitMetrics:
    """R², RMSE e critérios de informação (AIC e BIC) para resíduos gaussianos."""
    residuals = observed - predicted
    n = int(observed.size)
    rss = float(np.sum(residuals**2))
    tss = float(np.sum((observed - observed.mean()) ** 2))
    r_squared = 1.0 - rss / tss if tss > 0 else (1.0 if rss == 0 else 0.0)
    log_term = n * math.log(max(rss, _TINY_RSS) / n)
    return FitMetrics(
        r_squared=r_squared,
        rmse=math.sqrt(rss / n),
        aic=log_term + 2 * n_params,
        bic=log_term + n_params * math.log(n),
        n=n,
        n_params=n_params,
    )


def covariance_from_jacobian(jacobian: FloatArray, residuals: FloatArray) -> FloatArray | None:
    """Covariância dos parâmetros: s² (JᵀJ)⁻¹, com s² = RSS / (n - p)."""
    n, p = jacobian.shape
    dof = n - p
    if dof <= 0:
        return None
    s2 = float(np.sum(residuals**2)) / dof
    return np.asarray(s2 * np.linalg.pinv(jacobian.T @ jacobian), dtype=np.float64)


def stderr_at(covariance: FloatArray | None, index: int) -> float | None:
    """Desvio padrão de um parâmetro a partir da covariância."""
    if covariance is None:
        return None
    variance = float(covariance[index, index])
    return math.sqrt(variance) if variance >= 0 and math.isfinite(variance) else None
