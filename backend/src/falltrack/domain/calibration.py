"""Calibração: conversão entre pixels da imagem e o referencial físico.

Referencial físico adotado:
  * origem em um ponto escolhido da imagem;
  * eixo vertical positivo para CIMA, alinhado à direção da gravidade
    informada (permite câmera levemente inclinada);
  * eixo horizontal positivo para a direita, perpendicular ao vertical;
  * unidade metro quando há referência de escala, pixel quando não há.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .errors import InvalidInputError
from .geometry import Point2D
from .types import FloatArray

MIN_REFERENCE_PIXELS = 5.0
UNIT_METER = "m"
UNIT_PIXEL = "px"


@dataclass(frozen=True, slots=True)
class ScaleReference:
    """Segmento de comprimento real conhecido marcado sobre o quadro."""

    start: Point2D
    end: Point2D
    distance_m: float

    def __post_init__(self) -> None:
        if not math.isfinite(self.distance_m) or self.distance_m <= 0:
            raise InvalidInputError("A distância real da referência deve ser maior que zero.")
        if self.pixel_length < MIN_REFERENCE_PIXELS:
            raise InvalidInputError(
                "Os dois pontos da referência de escala precisam estar a pelo menos "
                f"{MIN_REFERENCE_PIXELS:.0f} px de distância."
            )

    @property
    def pixel_length(self) -> float:
        """Comprimento do segmento em pixels."""
        return self.start.distance_to(self.end)

    @property
    def meters_per_pixel(self) -> float:
        """Fator de escala em metros por pixel."""
        return self.distance_m / self.pixel_length


@dataclass(frozen=True, slots=True)
class AxisFrame:
    """Origem e direção "para baixo" (sentido da gravidade) na imagem."""

    origin: Point2D
    down_x: float = 0.0
    down_y: float = 1.0

    def __post_init__(self) -> None:
        norm = math.hypot(self.down_x, self.down_y)
        if not math.isfinite(norm) or norm < 1e-9:
            raise InvalidInputError("A direção vertical informada é inválida.")
        object.__setattr__(self, "down_x", self.down_x / norm)
        object.__setattr__(self, "down_y", self.down_y / norm)

    @classmethod
    def from_plumb_line(cls, origin: Point2D, top: Point2D, bottom: Point2D) -> AxisFrame:
        """Cria o referencial a partir de uma linha vertical marcada (de cima para baixo)."""
        if top.distance_to(bottom) < MIN_REFERENCE_PIXELS:
            raise InvalidInputError("Os pontos da linha vertical estão próximos demais.")
        return cls(origin=origin, down_x=bottom.x - top.x, down_y=bottom.y - top.y)

    @property
    def tilt_deg(self) -> float:
        """Inclinação do eixo vertical em relação à vertical da imagem, em graus."""
        return math.degrees(math.atan2(self.down_x, self.down_y))


@dataclass(frozen=True, slots=True)
class Calibration:
    """Transformação afim entre pixels e o referencial físico."""

    axes: AxisFrame
    scale: ScaleReference | None = None

    @property
    def is_metric(self) -> bool:
        """Indica se os resultados saem em metros."""
        return self.scale is not None

    @property
    def unit(self) -> str:
        """Unidade de comprimento dos resultados."""
        return UNIT_METER if self.scale is not None else UNIT_PIXEL

    @property
    def units_per_pixel(self) -> float:
        """Fator de conversão de pixel para a unidade de saída."""
        return self.scale.meters_per_pixel if self.scale is not None else 1.0

    def to_world(self, x_px: FloatArray, y_px: FloatArray) -> tuple[FloatArray, FloatArray]:
        """Converte coordenadas de pixel em coordenadas físicas (y para cima)."""
        dx = x_px - self.axes.origin.x
        dy = y_px - self.axes.origin.y
        factor = self.units_per_pixel
        right_x, right_y = self.axes.down_y, -self.axes.down_x
        x_world = (dx * right_x + dy * right_y) * factor
        y_world = -(dx * self.axes.down_x + dy * self.axes.down_y) * factor
        return x_world, y_world

    def to_pixel(self, x_world: FloatArray, y_world: FloatArray) -> tuple[FloatArray, FloatArray]:
        """Converte coordenadas físicas de volta para pixels."""
        factor = self.units_per_pixel
        along_right = x_world / factor
        along_down = -y_world / factor
        right_x, right_y = self.axes.down_y, -self.axes.down_x
        x_px = self.axes.origin.x + along_right * right_x + along_down * self.axes.down_x
        y_px = self.axes.origin.y + along_right * right_y + along_down * self.axes.down_y
        return x_px, y_px
