"""Contrato dos rastreadores.

Qualquer rastreador futuro (YOLO, deteccao por cor, modelo treinado, filtro de
Kalman) so precisa herdar de `BaseTracker` e implementar `track`. Nem a API
nem a interface mudam.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional


@dataclass
class BoundingBox:
    x: float
    y: float
    w: float
    h: float

    @property
    def center(self) -> tuple[float, float]:
        return self.x + self.w / 2.0, self.y + self.h / 2.0

    def as_tuple(self) -> tuple[int, int, int, int]:
        return int(self.x), int(self.y), int(self.w), int(self.h)


@dataclass
class TrackResult:
    points: List[dict]
    frames_processed: int
    lost_at_frame: Optional[int]
    tracker_name: str
    confidence: str          # "alta" | "media" | "baixa"
    message: str


class TrackerError(Exception):
    pass


class BaseTracker(ABC):
    name = "base"

    @abstractmethod
    def track(self, video_path: Path, bbox: BoundingBox, start_frame: int = 0,
              end_frame: Optional[int] = None, step: int = 1,
              fps: float = 30.0) -> TrackResult:
        ...
