"""Leitura e preparo de imagens estaticas."""

from __future__ import annotations

from dataclasses import dataclass, asdict
from pathlib import Path

import cv2
import numpy as np


class ImageError(Exception):
    pass


@dataclass
class ImageInfo:
    width: int
    height: int
    channels: int

    def to_dict(self) -> dict:
        return asdict(self)


def load(path: Path) -> np.ndarray:
    img = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if img is None:
        raise ImageError("Não foi possível ler a imagem. Formato inválido ou "
                         "arquivo corrompido.")
    return img


def probe(path: Path) -> ImageInfo:
    img = load(path)
    h, w = img.shape[:2]
    return ImageInfo(width=int(w), height=int(h),
                     channels=int(img.shape[2] if img.ndim > 2 else 1))


def enhance_contrast(img: np.ndarray) -> np.ndarray:
    """CLAHE no canal L. Ajuda o usuario a enxergar objetos escuros ao marcar."""
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
    l, a, b = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    return cv2.cvtColor(cv2.merge((clahe.apply(l), a, b)), cv2.COLOR_LAB2BGR)


def detect_candidates(img: np.ndarray, max_items: int = 8) -> list[dict]:
    """Sugere regioes que podem conter o objeto (contornos destacados).

    E apenas uma SUGESTAO para agilizar a selecao manual. Nunca substitui a
    marcacao do usuario.
    """
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    blur = cv2.GaussianBlur(gray, (5, 5), 0)
    edges = cv2.Canny(blur, 60, 160)
    edges = cv2.dilate(edges, np.ones((3, 3), np.uint8), iterations=1)
    contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    area_img = img.shape[0] * img.shape[1]
    out = []
    for c in sorted(contours, key=cv2.contourArea, reverse=True):
        x, y, w, h = cv2.boundingRect(c)
        area = w * h
        if area < area_img * 0.0005 or area > area_img * 0.5:
            continue
        out.append({"x": int(x), "y": int(y), "w": int(w), "h": int(h),
                    "score": round(float(cv2.contourArea(c)) / area, 3)})
        if len(out) >= max_items:
            break
    return out
