"""Seleção do objeto em uma máscara binária."""

from __future__ import annotations

import math

import cv2
import numpy as np

from ...application.ports import Detection, Image

MORPH_KERNEL = np.ones((3, 3), dtype=np.uint8)


def clean_mask(mask: Image) -> Image:
    """Remove ruído pontual e fecha pequenos buracos."""
    opened = cv2.morphologyEx(mask, cv2.MORPH_OPEN, MORPH_KERNEL)
    return np.asarray(cv2.morphologyEx(opened, cv2.MORPH_CLOSE, MORPH_KERNEL), dtype=np.uint8)


def pick_blob(mask: Image, min_area: float, previous: Detection | None) -> Detection | None:
    """Escolhe a mancha mais próxima da detecção anterior, ou a maior se não houver."""
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    best: Detection | None = None
    best_key = math.inf
    for contour in contours:
        area = float(cv2.contourArea(contour))
        if area < min_area:
            continue
        moments = cv2.moments(contour)
        if moments["m00"] <= 0:
            continue
        cx = moments["m10"] / moments["m00"]
        cy = moments["m01"] / moments["m00"]
        key = math.hypot(cx - previous.x, cy - previous.y) if previous else -area
        if key < best_key:
            best, best_key = Detection(x=cx, y=cy, area=area, score=1.0), key
    return best
