"""Detecção robusta de outliers pelos resíduos do ajuste (z-score modificado)."""

from __future__ import annotations

import numpy as np

from .types import BoolArray, FloatArray

MAD_TO_SIGMA = 0.6745
"""Fator de Iglewicz e Hoaglin: MAD de uma normal vale 0,6745·σ."""
MIN_MAD = 1e-12


def robust_outliers(residuals: FloatArray, threshold: float) -> BoolArray:
    """Marca resíduos com |z modificado| acima de ``threshold``."""
    if residuals.size == 0:
        return np.zeros(0, dtype=bool)
    median = float(np.median(residuals))
    mad = float(np.median(np.abs(residuals - median)))
    if mad < MIN_MAD:
        return np.zeros(residuals.size, dtype=bool)
    z_scores = MAD_TO_SIGMA * (residuals - median) / mad
    return np.asarray(np.abs(z_scores) > threshold, dtype=bool)
