"""Rastreamento bruto (posições por quadro) e edições manuais do usuário."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum

import numpy as np

from .errors import InvalidInputError
from .geometry import Point2D
from .types import BoolArray, FloatArray, IntArray


class PointStatus(StrEnum):
    """Situação de um quadro na trajetória."""

    DETECTED = "detected"
    MISSING = "missing"
    EXCLUDED = "excluded"
    CORRECTED = "corrected"


@dataclass(frozen=True, slots=True)
class Sample:
    """Posição do objeto em um quadro. ``x``/``y`` ausentes quando não detectado."""

    frame: int
    t: float
    x: float | None = None
    y: float | None = None

    @property
    def detected(self) -> bool:
        """Indica se o objeto foi encontrado neste quadro."""
        return self.x is not None and self.y is not None


@dataclass(frozen=True, slots=True)
class Track:
    """Sequência de amostras com tempos estritamente crescentes."""

    samples: tuple[Sample, ...]
    fps: float
    width: int
    height: int

    def __post_init__(self) -> None:
        if self.fps <= 0:
            raise InvalidInputError("O FPS do rastreamento deve ser positivo.")
        times = np.fromiter((s.t for s in self.samples), dtype=np.float64)
        if times.size > 1 and np.any(np.diff(times) <= 0):
            raise InvalidInputError("Os tempos do rastreamento precisam ser crescentes.")

    def __len__(self) -> int:
        return len(self.samples)


@dataclass(frozen=True, slots=True)
class TrackEdits:
    """Pontos excluídos e posições corrigidas manualmente, por número de quadro."""

    excluded_frames: frozenset[int] = frozenset()
    corrections: Mapping[int, Point2D] = field(default_factory=dict)


@dataclass(frozen=True)
class EditedTrack:
    """Trajetória com as edições aplicadas, em arrays alinhados por quadro."""

    frames: IntArray
    t: FloatArray
    x_px: FloatArray
    y_px: FloatArray
    status: tuple[PointStatus, ...]

    @property
    def usable(self) -> BoolArray:
        """Quadros com posição válida e não excluídos."""
        ok = np.array(
            [s in (PointStatus.DETECTED, PointStatus.CORRECTED) for s in self.status], dtype=bool
        )
        return ok & np.isfinite(self.x_px) & np.isfinite(self.y_px)


def apply_edits(track: Track, edits: TrackEdits) -> EditedTrack:
    """Aplica exclusões e correções ao rastreamento bruto."""
    known_frames = {s.frame for s in track.samples}
    unknown = (set(edits.corrections) | set(edits.excluded_frames)) - known_frames
    if unknown:
        raise InvalidInputError("Há edições para quadros que não existem neste rastreamento.")

    count = len(track.samples)
    frames = np.empty(count, dtype=np.int64)
    times = np.empty(count, dtype=np.float64)
    xs = np.full(count, np.nan)
    ys = np.full(count, np.nan)
    statuses: list[PointStatus] = []
    for i, sample in enumerate(track.samples):
        frames[i] = sample.frame
        times[i] = sample.t
        correction = edits.corrections.get(sample.frame)
        if correction is not None:
            xs[i], ys[i] = correction.x, correction.y
        elif sample.x is not None and sample.y is not None:
            xs[i], ys[i] = sample.x, sample.y
        statuses.append(_status_for(sample, correction, edits.excluded_frames))
    return EditedTrack(frames=frames, t=times, x_px=xs, y_px=ys, status=tuple(statuses))


def _status_for(
    sample: Sample, correction: Point2D | None, excluded: frozenset[int]
) -> PointStatus:
    if sample.frame in excluded:
        return PointStatus.EXCLUDED
    if correction is not None:
        return PointStatus.CORRECTED
    return PointStatus.DETECTED if sample.detected else PointStatus.MISSING
