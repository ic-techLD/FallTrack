"""Detector por faixa de cor em HSV."""

from __future__ import annotations

import cv2
import numpy as np

from ...application.ports import Detection, Image
from ...domain.geometry import Point2D
from .blobs import clean_mask, pick_blob

MAX_HUE = 179


class ColorDetector:
    """Encontra a mancha da cor escolhida (aceita faixa de matiz que dá a volta)."""

    def __init__(
        self, lower: tuple[int, int, int], upper: tuple[int, int, int], min_area: float
    ) -> None:
        self._lower = lower
        self._upper = upper
        self._min_area = min_area
        self._previous: Detection | None = None

    def prepare(self, image: Image, seed: Point2D | None) -> None:
        """Reinicia o estado; a cor não precisa de inicialização."""
        self._previous = None

    def mask(self, image: Image) -> Image:
        """Máscara binária dos pixels dentro da faixa."""
        hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
        (h_lo, s_lo, v_lo), (h_hi, s_hi, v_hi) = self._lower, self._upper
        if h_lo <= h_hi:
            mask = cv2.inRange(hsv, np.array(self._lower), np.array(self._upper))
        else:
            mask = cv2.bitwise_or(
                cv2.inRange(hsv, np.array([h_lo, s_lo, v_lo]), np.array([MAX_HUE, s_hi, v_hi])),
                cv2.inRange(hsv, np.array([0, s_lo, v_lo]), np.array([h_hi, s_hi, v_hi])),
            )
        return clean_mask(np.asarray(mask, dtype=np.uint8))

    def detect(self, image: Image) -> Detection | None:
        """Centro da mancha escolhida."""
        detection = pick_blob(self.mask(image), self._min_area, self._previous)
        if detection is not None:
            self._previous = detection
        return detection
