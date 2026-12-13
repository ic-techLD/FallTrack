"""Detector por correspondência de modelo (template matching) a partir de um clique."""

from __future__ import annotations

import cv2
import numpy as np

from ...application.ports import Detection, Image
from ...domain.errors import InvalidInputError
from ...domain.geometry import Point2D

MIN_TEMPLATE = 4


class TemplateDetector:
    """Procura, perto da última posição, o recorte capturado no primeiro quadro."""

    def __init__(self, template_size: int, search_margin: int, min_score: float) -> None:
        self._half = max(MIN_TEMPLATE, template_size // 2)
        self._margin = search_margin
        self._min_score = min_score
        self._template: Image | None = None
        self._last: Point2D | None = None

    def prepare(self, image: Image, seed: Point2D | None) -> None:
        """Recorta o modelo em volta do clique."""
        if seed is None:
            raise InvalidInputError(
                "O rastreamento por modelo precisa de um clique sobre o objeto."
            )
        gray = _gray(image)
        height, width = gray.shape
        x0, y0 = max(0, int(seed.x) - self._half), max(0, int(seed.y) - self._half)
        x1, y1 = min(width, int(seed.x) + self._half), min(height, int(seed.y) + self._half)
        if x1 - x0 < MIN_TEMPLATE or y1 - y0 < MIN_TEMPLATE:
            raise InvalidInputError("O ponto do objeto está na borda do quadro.")
        self._template = gray[y0:y1, x0:x1].copy()
        self._last = seed

    def detect(self, image: Image) -> Detection | None:
        """Melhor correspondência; ``None`` se a semelhança ficar abaixo do mínimo."""
        if self._template is None:
            return None
        gray = _gray(image)
        t_height, t_width = self._template.shape
        x0, y0, region = self._search_region(gray, t_width, t_height)
        if region.shape[0] < t_height or region.shape[1] < t_width:
            x0, y0, region = 0, 0, gray
        scores = cv2.matchTemplate(region, self._template, cv2.TM_CCOEFF_NORMED)
        _, best, _, location = cv2.minMaxLoc(scores)
        if best < self._min_score:
            self._last = None
            return None
        cx = x0 + location[0] + t_width / 2.0
        cy = y0 + location[1] + t_height / 2.0
        self._last = Point2D(cx, cy)
        return Detection(x=cx, y=cy, area=float(t_width * t_height), score=float(best))

    def _search_region(self, gray: Image, t_width: int, t_height: int) -> tuple[int, int, Image]:
        if self._last is None:
            return 0, 0, gray
        height, width = gray.shape
        reach_x, reach_y = self._margin + t_width, self._margin + t_height
        x0 = max(0, int(self._last.x) - reach_x)
        y0 = max(0, int(self._last.y) - reach_y)
        x1 = min(width, int(self._last.x) + reach_x)
        y1 = min(height, int(self._last.y) + reach_y)
        return x0, y0, gray[y0:y1, x0:x1]


def _gray(image: Image) -> Image:
    return np.asarray(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY), dtype=np.uint8)
