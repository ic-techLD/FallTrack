"""Trajetoria: pontos marcados, escala e conversao pixel <-> metro.

Este modulo e a PONTE entre o mundo da imagem (pixels, com o eixo Y crescendo
para baixo) e o mundo da fisica (metros, com o eixo Y crescendo para cima).

Nenhum calculo fisico acontece aqui, e nenhuma conversao de unidade acontece
no modulo de fisica. Essa separacao evita o erro mais comum neste tipo de
aplicacao: misturar sinais de eixo no meio das formulas.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional, Sequence

import numpy as np


@dataclass
class TrackPoint:
    """Um ponto marcado sobre a midia."""

    x: float                  # pixels
    y: float                  # pixels (cresce para baixo)
    t: float                  # segundos
    frame: Optional[int] = None
    source: str = "manual"    # "manual" | "auto"

    def to_dict(self) -> dict:
        return {"x": self.x, "y": self.y, "t": self.t,
                "frame": self.frame, "source": self.source}

    @staticmethod
    def from_dict(d: dict) -> "TrackPoint":
        return TrackPoint(
            x=float(d["x"]), y=float(d["y"]), t=float(d.get("t", 0.0)),
            frame=d.get("frame"), source=d.get("source", "manual"),
        )


@dataclass
class Scale:
    """Escala espacial da midia.

    Definida por um segmento de referencia: o usuario marca dois pontos sobre
    algo cujo tamanho real conhece (uma regua, uma porta, sua propria altura)
    e informa esse tamanho em metros.
    """

    reference_pixels: float
    reference_meters: float

    @property
    def meters_per_pixel(self) -> float:
        if self.reference_pixels <= 0:
            raise ValueError("O comprimento de referencia em pixels deve ser > 0.")
        return self.reference_meters / self.reference_pixels

    def to_dict(self) -> dict:
        return {"reference_pixels": self.reference_pixels,
                "reference_meters": self.reference_meters,
                "meters_per_pixel": self.meters_per_pixel}

    @staticmethod
    def from_dict(d: Optional[dict]) -> Optional["Scale"]:
        if not d:
            return None
        px = float(d.get("reference_pixels") or 0)
        m = float(d.get("reference_meters") or 0)
        if px <= 0 or m <= 0:
            return None
        return Scale(reference_pixels=px, reference_meters=m)


@dataclass
class PhysicalTrack:
    """Pontos ja convertidos para o referencial fisico."""

    t: List[float]
    x: List[float]
    y: List[float]
    unit: str          # "m" quando ha escala, "px" quando nao ha
    has_scale: bool


@dataclass
class Trajectory:
    """Conjunto ordenado de pontos com metadados da midia."""

    points: List[TrackPoint] = field(default_factory=list)
    scale: Optional[Scale] = None
    fps: Optional[float] = None
    image_height: Optional[int] = None

    # -- edicao -------------------------------------------------------------

    def add(self, point: TrackPoint) -> None:
        self.points.append(point)
        self.sort()

    def remove(self, index: int) -> None:
        if 0 <= index < len(self.points):
            self.points.pop(index)

    def move(self, index: int, x: float, y: float) -> None:
        if 0 <= index < len(self.points):
            self.points[index].x = x
            self.points[index].y = y

    def sort(self) -> None:
        self.points.sort(key=lambda p: p.t)

    def __len__(self) -> int:
        return len(self.points)

    # -- conversao ----------------------------------------------------------

    def to_physical(self, origin: str = "first") -> PhysicalTrack:
        """Converte os pontos para metros com Y para cima.

        origin="first": a origem fica no primeiro ponto marcado. E a escolha
        mais util na pratica, porque o usuario raramente marca o chao.
        """
        if not self.points:
            return PhysicalTrack([], [], [], "m" if self.scale else "px",
                                 self.scale is not None)

        mpp = self.scale.meters_per_pixel if self.scale else 1.0
        unit = "m" if self.scale else "px"

        px = np.array([p.x for p in self.points], dtype=float)
        py = np.array([p.y for p in self.points], dtype=float)
        pt = np.array([p.t for p in self.points], dtype=float)

        if origin == "first":
            x0_px, y0_px = px[0], py[0]
        else:
            x0_px, y0_px = 0.0, float(self.image_height or 0)

        x_m = (px - x0_px) * mpp
        y_m = (y0_px - py) * mpp          # inversao do eixo Y
        t_s = pt - pt[0]

        return PhysicalTrack(
            t=[float(v) for v in t_s],
            x=[float(v) for v in x_m],
            y=[float(v) for v in y_m],
            unit=unit,
            has_scale=self.scale is not None,
        )

    def physical_to_pixel(self, x_m: Sequence[float], y_m: Sequence[float]) -> List[dict]:
        """Caminho inverso: usado para desenhar a previsao sobre a midia."""
        if not self.points:
            return []
        mpp = self.scale.meters_per_pixel if self.scale else 1.0
        if mpp <= 0:
            return []
        x0_px, y0_px = self.points[0].x, self.points[0].y
        return [{"x": x0_px + xm / mpp, "y": y0_px - ym / mpp}
                for xm, ym in zip(x_m, y_m)]

    # -- serializacao -------------------------------------------------------

    def to_dict(self) -> dict:
        return {
            "points": [p.to_dict() for p in self.points],
            "scale": self.scale.to_dict() if self.scale else None,
            "fps": self.fps,
            "image_height": self.image_height,
        }

    @staticmethod
    def from_dict(d: dict) -> "Trajectory":
        return Trajectory(
            points=[TrackPoint.from_dict(p) for p in d.get("points", [])],
            scale=Scale.from_dict(d.get("scale")),
            fps=d.get("fps"),
            image_height=d.get("image_height"),
        )


def points_from_frames(raw: Sequence[dict], fps: Optional[float]) -> List[TrackPoint]:
    """Converte pontos crus vindos da interface em TrackPoints com tempo.

    Se o ponto ja trouxer `t`, ele e respeitado. Caso contrario, o tempo e
    calculado pelo numero do frame e pelo FPS do video.
    """
    out: List[TrackPoint] = []
    for i, item in enumerate(raw):
        t = item.get("t")
        frame = item.get("frame")
        if t is None:
            if frame is not None and fps:
                t = float(frame) / float(fps)
            else:
                t = float(i)  # sem tempo real: indice como tempo relativo
        out.append(TrackPoint(
            x=float(item["x"]), y=float(item["y"]), t=float(t),
            frame=int(frame) if frame is not None else None,
            source=item.get("source", "manual"),
        ))
    out.sort(key=lambda p: p.t)
    return out
