"""Rastreamento automatico com os algoritmos nativos do OpenCV.

Estrategia da versao 1: CSRT (preciso, um pouco lento) com queda automatica
para KCF e MIL caso a build do OpenCV nao tenha o CSRT.

Regra do briefing (item 4): nao forcar deteccao automatica. Se o rastreador
perder o objeto, devolvemos os pontos obtidos ate ali, dizemos em qual frame
ele se perdeu e deixamos o usuario completar a mao.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import cv2

from .base import BaseTracker, BoundingBox, TrackerError, TrackResult
from ..video_processing import video_service


def _create_tracker():
    for name, factory in (
        ("CSRT", getattr(cv2, "TrackerCSRT_create", None)),
        ("KCF", getattr(cv2, "TrackerKCF_create", None)),
        ("MIL", getattr(cv2, "TrackerMIL_create", None)),
    ):
        if factory is not None:
            try:
                return name, factory()
            except Exception:
                continue
    legacy = getattr(cv2, "legacy", None)
    if legacy is not None and hasattr(legacy, "TrackerCSRT_create"):
        return "CSRT(legacy)", legacy.TrackerCSRT_create()
    raise TrackerError("Esta instalação do OpenCV não possui rastreadores. "
                       "Use a marcação manual.")


class OpenCVTracker(BaseTracker):
    name = "opencv"

    def track(self, video_path: Path, bbox: BoundingBox, start_frame: int = 0,
              end_frame: Optional[int] = None, step: int = 1,
              fps: float = 30.0) -> TrackResult:
        algo, tracker = _create_tracker()

        first = video_service.read_frame(Path(video_path), start_frame)
        h, w = first.shape[:2]
        x, y, bw, bh = bbox.as_tuple()
        x = max(0, min(x, w - 2)); y = max(0, min(y, h - 2))
        bw = max(4, min(bw, w - x)); bh = max(4, min(bh, h - y))
        tracker.init(first, (x, y, bw, bh))

        points = [{"x": x + bw / 2.0, "y": y + bh / 2.0, "frame": start_frame,
                   "t": start_frame / fps if fps else 0.0, "source": "auto"}]

        lost_at = None
        processed = 1
        for idx, frame in video_service.iter_frames(Path(video_path),
                                                    start=start_frame + 1,
                                                    end=end_frame, step=step):
            ok, box = tracker.update(frame)
            processed += 1
            if not ok:
                lost_at = idx
                break
            bx, by, bwi, bhi = box
            points.append({"x": float(bx + bwi / 2.0), "y": float(by + bhi / 2.0),
                           "frame": int(idx), "t": idx / fps if fps else 0.0,
                           "source": "auto"})

        if len(points) < 3:
            confidence = "baixa"
            message = ("O objeto foi perdido logo no início. Marque os pontos "
                       "manualmente ou selecione o objeto com mais precisão.")
        elif lost_at is not None:
            confidence = "media"
            message = ("O objeto foi rastreado até o quadro %d e depois se perdeu. "
                       "Complete o restante manualmente." % lost_at)
        else:
            confidence = "alta"
            message = "Rastreamento concluído com %d pontos." % len(points)

        return TrackResult(points=points, frames_processed=processed,
                           lost_at_frame=lost_at, tracker_name=algo,
                           confidence=confidence, message=message)


def get_tracker(name: str = "opencv") -> BaseTracker:
    """Ponto unico de escolha do rastreador. Registre modelos novos aqui."""
    return OpenCVTracker()
