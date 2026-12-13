"""Detector por subtração de fundo (MOG2): bom para câmera parada e fundo estável."""

from __future__ import annotations

import cv2
import numpy as np

from ...application.ports import Detection, Image
from ...domain.geometry import Point2D
from .blobs import clean_mask, pick_blob

FOREGROUND_THRESHOLD = 127
MAX_VALUE = 255


class BackgroundDetector:
    """Encontra a maior região em movimento."""

    def __init__(self, history: int, var_threshold: float, min_area: float) -> None:
        self._history = history
        self._var_threshold = var_threshold
        self._min_area = min_area
        self._subtractor = self._new_subtractor()
        self._previous: Detection | None = None

    def _new_subtractor(self) -> cv2.BackgroundSubtractorMOG2:
        return cv2.createBackgroundSubtractorMOG2(
            history=self._history, varThreshold=self._var_threshold, detectShadows=False
        )

    def prepare(self, image: Image, seed: Point2D | None) -> None:
        """Começa o modelo de fundo com o primeiro quadro."""
        self._subtractor = self._new_subtractor()
        self._subtractor.apply(image)
        self._previous = None

    def mask(self, image: Image) -> Image:
        """Máscara do primeiro plano."""
        foreground = self._subtractor.apply(image)
        _, binary = cv2.threshold(foreground, FOREGROUND_THRESHOLD, MAX_VALUE, cv2.THRESH_BINARY)
        return clean_mask(np.asarray(binary, dtype=np.uint8))

    def detect(self, image: Image) -> Detection | None:
        """Centro da região em movimento escolhida."""
        detection = pick_blob(self.mask(image), self._min_area, self._previous)
        if detection is not None:
            self._previous = detection
        return detection
