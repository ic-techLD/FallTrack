"""Suavização e derivação numérica de séries temporais.

O método Savitzky-Golay ajusta, em cada ponto, um polinômio local por mínimos
quadrados e lê o valor e as derivadas diretamente dos coeficientes. Aqui ele é
implementado na forma generalizada, que aceita tempos não uniformes (quadros
ausentes, vídeo com FPS variável). Isso evita derivar duas vezes por
diferenças finitas, que amplifica o ruído na ordem de 1/dt².
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

import numpy as np

from .errors import InsufficientDataError, InvalidInputError
from .types import FloatArray

MIN_WINDOW = 3
MAX_WINDOW = 101
MIN_POLYORDER = 2
MAX_POLYORDER = 5
MIN_POINTS_FOR_DERIVATIVES = 3


class SmoothingMethod(StrEnum):
    """Métodos de derivação disponíveis."""

    NONE = "none"
    SAVITZKY_GOLAY = "savgol"


@dataclass(frozen=True, slots=True)
class SmoothingOptions:
    """Parâmetros da suavização."""

    method: SmoothingMethod = SmoothingMethod.SAVITZKY_GOLAY
    window: int = 9
    polyorder: int = 2

    def __post_init__(self) -> None:
        if not MIN_WINDOW <= self.window <= MAX_WINDOW or self.window % 2 == 0:
            raise InvalidInputError(
                f"A janela de suavização deve ser ímpar, entre {MIN_WINDOW} e {MAX_WINDOW}."
            )
        if not MIN_POLYORDER <= self.polyorder <= MAX_POLYORDER or self.polyorder >= self.window:
            raise InvalidInputError(
                "A ordem do polinômio deve estar entre 2 e 5 e ser menor que a janela."
            )


@dataclass(frozen=True, slots=True)
class Derivatives:
    """Valor suavizado, primeira e segunda derivadas em cada instante."""

    value: FloatArray
    first: FloatArray
    second: FloatArray


def differentiate(t: FloatArray, values: FloatArray, options: SmoothingOptions) -> Derivatives:
    """Calcula valor, velocidade e aceleração de uma série amostrada em ``t``."""
    if t.size < MIN_POINTS_FOR_DERIVATIVES:
        raise InsufficientDataError(
            "São necessários pelo menos 3 pontos para calcular velocidade e aceleração."
        )
    if options.method is SmoothingMethod.NONE:
        first = np.gradient(values, t)
        return Derivatives(value=values.copy(), first=first, second=np.gradient(first, t))

    window = min(options.window, t.size if t.size % 2 else t.size - 1)
    order = min(options.polyorder, window - 1)
    if order < MIN_POLYORDER:
        raise InsufficientDataError("Há poucos pontos para a suavização escolhida.")
    return _local_polynomial(t, values, window, order)


def _local_polynomial(t: FloatArray, values: FloatArray, window: int, order: int) -> Derivatives:
    """Savitzky-Golay generalizado para amostragem não uniforme, vetorizado.

    Para cada ponto i, ajusta um polinômio de grau ``order`` nos ``window``
    vizinhos (janela deslocada nas bordas), em tempo normalizado u = (t - t_i)/h,
    o que mantém as equações normais bem condicionadas.
    """
    count = t.size
    half = window // 2
    starts = np.clip(np.arange(count) - half, 0, count - window)
    index = starts[:, None] + np.arange(window)[None, :]
    offsets = t[index] - t[:, None]
    scale = np.max(np.abs(offsets), axis=1)
    scale[scale == 0] = 1.0
    design = (offsets / scale[:, None])[:, :, None] ** np.arange(order + 1)[None, None, :]
    normal = np.einsum("nwi,nwj->nij", design, design)
    rhs = np.einsum("nwi,nw->ni", design, values[index])
    coefficients = np.linalg.solve(normal, rhs[:, :, None])[:, :, 0]
    return Derivatives(
        value=coefficients[:, 0],
        first=coefficients[:, 1] / scale,
        second=2.0 * coefficients[:, 2] / scale**2,
    )
