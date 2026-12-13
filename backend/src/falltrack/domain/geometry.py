"""Primitivas geométricas no plano da imagem (pixels)."""

from __future__ import annotations

import math
from dataclasses import dataclass

from .errors import InvalidInputError


@dataclass(frozen=True, slots=True)
class Point2D:
    """Ponto no plano da imagem, em pixels (y cresce para baixo)."""

    x: float
    y: float

    def distance_to(self, other: Point2D) -> float:
        """Distância euclidiana até outro ponto."""
        return math.hypot(other.x - self.x, other.y - self.y)


@dataclass(frozen=True, slots=True)
class Rect:
    """Retângulo alinhado aos eixos, em pixels inteiros."""

    x: int
    y: int
    width: int
    height: int

    def __post_init__(self) -> None:
        if self.width <= 0 or self.height <= 0:
            raise InvalidInputError("A região precisa ter largura e altura positivas.")
        if self.x < 0 or self.y < 0:
            raise InvalidInputError("A região não pode começar fora do quadro.")

    def fits_inside(self, width: int, height: int) -> bool:
        """Indica se o retângulo cabe em um quadro de ``width`` x ``height``."""
        return self.x + self.width <= width and self.y + self.height <= height

    def contains(self, point: Point2D) -> bool:
        """Indica se o ponto está dentro do retângulo."""
        return (
            self.x <= point.x <= self.x + self.width and self.y <= point.y <= self.y + self.height
        )
