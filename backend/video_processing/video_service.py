"""Leitura de video com OpenCV: metadados e extracao de frames."""

from __future__ import annotations

from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Iterator, Optional

import cv2
import numpy as np


class VideoError(Exception):
    pass


@dataclass
class VideoInfo:
    fps: float
    frame_count: int
    duration: float
    width: int
    height: int

    def to_dict(self) -> dict:
        return asdict(self)


def _open(path: Path) -> cv2.VideoCapture:
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        cap.release()
        raise VideoError("Não foi possível abrir o vídeo. O arquivo pode estar "
                         "corrompido ou em um formato não suportado.")
    return cap


def probe(path: Path) -> VideoInfo:
    cap = _open(path)
    try:
        fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
        count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
        # Alguns arquivos reportam FPS zerado ou absurdo.
        if fps <= 0 or fps > 480:
            fps = 30.0
        if count <= 0:
            count = _count_frames(cap)
        return VideoInfo(fps=fps, frame_count=count,
                         duration=count / fps if fps else 0.0,
                         width=width, height=height)
    finally:
        cap.release()


def _count_frames(cap: cv2.VideoCapture) -> int:
    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
    n = 0
    while True:
        ok, _ = cap.read()
        if not ok:
            break
        n += 1
        if n > 100000:
            break
    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
    return n


def read_frame(path: Path, index: int) -> np.ndarray:
    cap = _open(path)
    try:
        cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, int(index)))
        ok, frame = cap.read()
        if not ok or frame is None:
            raise VideoError("Quadro %d indisponível." % index)
        return frame
    finally:
        cap.release()


def iter_frames(path: Path, start: int = 0, end: Optional[int] = None,
                step: int = 1) -> Iterator[tuple[int, np.ndarray]]:
    cap = _open(path)
    try:
        cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, start))
        idx = max(0, start)
        while end is None or idx <= end:
            ok, frame = cap.read()
            if not ok or frame is None:
                break
            if (idx - start) % step == 0:
                yield idx, frame
            idx += 1
    finally:
        cap.release()


def encode_jpeg(frame: np.ndarray, quality: int = 85) -> bytes:
    ok, buf = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), quality])
    if not ok:
        raise VideoError("Falha ao codificar o quadro.")
    return buf.tobytes()
