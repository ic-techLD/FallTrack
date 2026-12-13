"""Seleção do modelo vertical por nome."""

from __future__ import annotations

from enum import StrEnum

from ..types import FloatArray
from .base import FitResult
from .free_fall import fit_free_fall
from .linear_drag import fit_linear_drag
from .quadratic_drag import fit_quadratic_drag


class VerticalModel(StrEnum):
    """Modelos disponíveis para o movimento vertical."""

    FREE_FALL = "free_fall"
    LINEAR_DRAG = "linear_drag"
    QUADRATIC_DRAG = "quadratic_drag"


def fit_vertical(
    model: VerticalModel, t: FloatArray, y: FloatArray, unit: str, g_fixed: float | None
) -> FitResult:
    """Ajusta o modelo escolhido. ``g_fixed`` só se aplica aos modelos com arrasto."""
    if model is VerticalModel.FREE_FALL:
        return fit_free_fall(t, y, unit)
    if model is VerticalModel.LINEAR_DRAG:
        return fit_linear_drag(t, y, unit, g_fixed)
    return fit_quadratic_drag(t, y, unit, g_fixed)
