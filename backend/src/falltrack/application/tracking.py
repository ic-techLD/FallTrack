"""Pipeline de rastreamento: percorre os quadros e registra a posição do objeto.

Independe de OpenCV: recebe quadros e um detector pelas portas. Quadros em que
o objeto não aparece viram amostras ausentes, sem interromper a análise.
"""

from __future__ import annotations

from collections.abc import Iterable

from ..domain.errors import InsufficientDataError
from ..domain.geometry import Point2D
from ..domain.track import Sample, Track
from .jobs import JobReporter
from .ports import Detector, Frame

PROGRESS_UPDATES = 200
MAX_PROGRESS_BEFORE_SAVE = 0.99


def track_frames(
    frames: Iterable[Frame],
    detector: Detector,
    seed: Point2D | None,
    expected_frames: int,
    fps: float,
    width: int,
    height: int,
    reporter: JobReporter,
) -> Track:
    """Rastreia o objeto em cada quadro e devolve as posições no quadro original."""
    samples: list[Sample] = []
    report_every = max(1, expected_frames // PROGRESS_UPDATES)
    for count, frame in enumerate(frames, start=1):
        reporter.check()
        if count == 1:
            detector.prepare(frame.image, _to_frame_space(seed, frame))
        detection = detector.detect(frame.image)
        if detection is None:
            samples.append(Sample(frame=frame.index, t=frame.t))
        else:
            samples.append(
                Sample(
                    frame=frame.index,
                    t=frame.t,
                    x=frame.offset_x + detection.x / frame.scale,
                    y=frame.offset_y + detection.y / frame.scale,
                )
            )
        if count % report_every == 0:
            fraction = min(count / max(expected_frames, 1), MAX_PROGRESS_BEFORE_SAVE)
            reporter.progress(fraction, f"Quadro {count} de aproximadamente {expected_frames}")
    if not samples:
        raise InsufficientDataError("Nenhum quadro foi lido no intervalo escolhido.")
    return Track(samples=tuple(samples), fps=fps, width=width, height=height)


def _to_frame_space(point: Point2D | None, frame: Frame) -> Point2D | None:
    if point is None:
        return None
    return Point2D(
        (point.x - frame.offset_x) * frame.scale, (point.y - frame.offset_y) * frame.scale
    )
