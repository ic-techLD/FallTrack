"""Leitura de quadros com OpenCV, sequencial e em streaming.

Os quadros pulados pela amostragem usam ``grab()`` (sem decodificar a imagem
completa), e só os quadros usados passam por ``retrieve()``. O tempo de cada
quadro vem do timestamp do contêiner (``CAP_PROP_POS_MSEC``), o que respeita
vídeos com FPS variável.
"""

from __future__ import annotations

import logging
from collections.abc import Iterator
from pathlib import Path

import cv2
import numpy as np

from ...application.ports import Frame, Image
from ...domain.errors import InvalidInputError, UnsupportedMediaError
from ...domain.geometry import Rect

logger = logging.getLogger(__name__)

MILLISECONDS = 1000.0
SEEK_MARGIN_S = 1.0
DEFAULT_FPS = 30.0


class OpenCvFrameReader:
    """Implementação de ``FrameReader``."""

    def read_at(self, path: Path, t_s: float) -> Image:
        """Lê o quadro completo mais próximo de ``t_s``."""
        capture = _open(path)
        try:
            capture.set(cv2.CAP_PROP_POS_MSEC, max(0.0, t_s) * MILLISECONDS)
            ok, image = capture.read()
            if not ok or image is None:
                raise InvalidInputError("Não foi possível ler o quadro neste instante.")
            return np.asarray(image, dtype=np.uint8)
        finally:
            capture.release()

    def iterate(
        self,
        path: Path,
        start_s: float,
        end_s: float,
        stride: int,
        roi: Rect | None,
        downscale: float,
    ) -> Iterator[Frame]:
        """Percorre os quadros de ``[start_s, end_s]`` um a um."""
        capture = _open(path)
        try:
            fps = float(capture.get(cv2.CAP_PROP_FPS)) or DEFAULT_FPS
            half_frame = 0.5 / fps
            capture.set(cv2.CAP_PROP_POS_MSEC, max(0.0, start_s - SEEK_MARGIN_S) * MILLISECONDS)
            kept = 0
            last_t = -np.inf
            while capture.grab():
                index = int(capture.get(cv2.CAP_PROP_POS_FRAMES)) - 1
                t = _timestamp(capture, index, fps, last_t)
                last_t = t
                if t < start_s - half_frame:
                    continue
                if t > end_s + half_frame:
                    break
                if kept % stride == 0:
                    ok, image = capture.retrieve()
                    if ok and image is not None:
                        yield _prepare(index, t, np.asarray(image, dtype=np.uint8), roi, downscale)
                kept += 1
        finally:
            capture.release()


def _open(path: Path) -> cv2.VideoCapture:
    capture = cv2.VideoCapture(str(path))
    if not capture.isOpened():
        capture.release()
        raise UnsupportedMediaError("Não foi possível abrir o vídeo para leitura.")
    return capture


def _timestamp(capture: cv2.VideoCapture, index: int, fps: float, last_t: float) -> float:
    """Tempo do quadro; recorre a índice/FPS se o contêiner não informar algo crescente."""
    t = float(capture.get(cv2.CAP_PROP_POS_MSEC)) / MILLISECONDS
    if not np.isfinite(t) or t <= last_t:
        fallback = index / fps
        t = fallback if fallback > last_t else last_t + 1.0 / fps
    return t


def _prepare(index: int, t: float, image: Image, roi: Rect | None, downscale: float) -> Frame:
    offset_x = offset_y = 0
    if roi is not None:
        offset_x, offset_y = roi.x, roi.y
        image = image[roi.y : roi.y + roi.height, roi.x : roi.x + roi.width]
    if downscale < 1.0:
        image = np.asarray(
            cv2.resize(image, None, fx=downscale, fy=downscale, interpolation=cv2.INTER_AREA),
            dtype=np.uint8,
        )
    return Frame(
        index=index,
        t=t,
        image=np.ascontiguousarray(image),
        offset_x=offset_x,
        offset_y=offset_y,
        scale=downscale,
    )
