"""Apoio à configuração: pré-visualização da máscara e sugestão a partir de um clique."""

from __future__ import annotations

import cv2
import numpy as np

from ...application.ports import Detection, DetectionPreview, Image, ObjectSuggestion
from ...application.schemas import (
    BackgroundDetectorConfig,
    ColorDetectorConfig,
    DetectorConfig,
    PointIn,
    TemplateDetectorConfig,
)
from ...domain.errors import InvalidInputError
from ...domain.geometry import Point2D, Rect
from .color import ColorDetector
from .template import TemplateDetector

PREVIEW_MAX_WIDTH = 960
MASK_COLOR_BGRA = (12, 110, 235, 170)
HUE_RANGE = 180
HUE_SHIFT = 90
HUE_MARGIN = 8
SATURATION_MARGIN = 50
VALUE_MARGIN = 60
LOW_PERCENTILE = 5
HIGH_PERCENTILE = 95
MAX_CHANNEL = 255
MAX_HUE = 179
MIN_TEMPLATE = 16
MAX_TEMPLATE = 200
TEMPLATE_PADDING = 1.5
MIN_AREA_FRACTION = 0.2
WRAP_SPREAD = 90
BACKGROUND_NOTE = (
    "A subtração de fundo depende de vários quadros; a máscara aparece "
    "apenas durante o processamento."
)
TEMPLATE_NOTE = "O modelo é recortado em volta do ponto escolhido no primeiro quadro."


class OpenCvDetectionPreviewer:
    """Implementação de ``DetectionPreviewer``."""

    def preview(self, image: Image, config: DetectorConfig, roi: Rect | None) -> DetectionPreview:
        """Máscara (PNG com transparência) e detecção no quadro."""
        if isinstance(config, BackgroundDetectorConfig):
            return DetectionPreview(mask_png=None, detection=None, note=BACKGROUND_NOTE)
        if isinstance(config, TemplateDetectorConfig):
            return self._template_preview(image, config)
        return self._color_preview(image, config, roi)

    def suggest(self, image: Image, point: Point2D, radius: int) -> ObjectSuggestion:
        """Faixa HSV do entorno do clique e tamanho do objeto para o modelo."""
        height, width = image.shape[:2]
        x, y = int(point.x), int(point.y)
        x0, x1 = max(0, x - radius), min(width, x + radius + 1)
        y0, y1 = max(0, y - radius), min(height, y + radius + 1)
        if x1 <= x0 or y1 <= y0:
            raise InvalidInputError("O ponto escolhido está fora do quadro.")
        patch = np.asarray(
            cv2.cvtColor(image[y0:y1, x0:x1], cv2.COLOR_BGR2HSV), dtype=np.uint8
        ).reshape(-1, 3)
        lower, upper = _hsv_range(patch)
        color = ColorDetectorConfig(hsv_lower=lower, hsv_upper=upper, min_area_px=1)
        object_size, object_area = _object_extent(image, color, point)
        color = color.model_copy(
            update={"min_area_px": max(4, int(object_area * MIN_AREA_FRACTION))}
        )
        template_size = int(np.clip(object_size * TEMPLATE_PADDING, MIN_TEMPLATE, MAX_TEMPLATE))
        template = TemplateDetectorConfig(
            seed=PointIn(x=point.x, y=point.y), template_size=template_size
        )
        return ObjectSuggestion(color=color, template=template)

    @staticmethod
    def _color_preview(
        image: Image, config: ColorDetectorConfig, roi: Rect | None
    ) -> DetectionPreview:
        detector = ColorDetector(config.hsv_lower, config.hsv_upper, config.min_area_px)
        offset_x = offset_y = 0
        region = image
        if roi is not None:
            offset_x, offset_y = roi.x, roi.y
            region = image[roi.y : roi.y + roi.height, roi.x : roi.x + roi.width]
        region_mask = detector.mask(region)
        full_mask = np.zeros(image.shape[:2], dtype=np.uint8)
        full_mask[
            offset_y : offset_y + region_mask.shape[0], offset_x : offset_x + region_mask.shape[1]
        ] = region_mask
        found = detector.detect(region)
        detection = None
        if found is not None:
            detection = Detection(
                x=found.x + offset_x, y=found.y + offset_y, area=found.area, score=found.score
            )
        return DetectionPreview(mask_png=_mask_png(full_mask), detection=detection, note=None)

    @staticmethod
    def _template_preview(image: Image, config: TemplateDetectorConfig) -> DetectionPreview:
        detector = TemplateDetector(config.template_size, config.search_margin, config.min_score)
        seed = Point2D(config.seed.x, config.seed.y)
        detector.prepare(image, seed)
        return DetectionPreview(mask_png=None, detection=detector.detect(image), note=TEMPLATE_NOTE)


def _hsv_range(patch: Image) -> tuple[tuple[int, int, int], tuple[int, int, int]]:
    hue = patch[:, 0].astype(np.int64)
    wraps = np.ptp(hue) > WRAP_SPREAD
    if wraps:
        hue = (hue + HUE_SHIFT) % HUE_RANGE
    h_lo = int(np.percentile(hue, LOW_PERCENTILE)) - HUE_MARGIN
    h_hi = int(np.percentile(hue, HIGH_PERCENTILE)) + HUE_MARGIN
    if wraps:
        h_lo, h_hi = (h_lo - HUE_SHIFT) % HUE_RANGE, (h_hi - HUE_SHIFT) % HUE_RANGE
    else:
        h_lo, h_hi = max(0, h_lo), min(MAX_HUE, h_hi)
    s_lo, s_hi = _channel_range(patch[:, 1], SATURATION_MARGIN)
    v_lo, v_hi = _channel_range(patch[:, 2], VALUE_MARGIN)
    return (h_lo, s_lo, v_lo), (h_hi, s_hi, v_hi)


def _channel_range(values: Image, margin: int) -> tuple[int, int]:
    low = int(np.percentile(values, LOW_PERCENTILE)) - margin
    high = int(np.percentile(values, HIGH_PERCENTILE)) + margin
    return max(0, low), min(MAX_CHANNEL, high)


def _object_extent(image: Image, color: ColorDetectorConfig, point: Point2D) -> tuple[float, float]:
    """Tamanho (maior lado) e área da mancha de cor que contém o clique."""
    mask = ColorDetector(color.hsv_lower, color.hsv_upper, 1).mask(image)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
    label = int(
        labels[min(int(point.y), labels.shape[0] - 1), min(int(point.x), labels.shape[1] - 1)]
    )
    if count <= 1 or label == 0:
        return float(MIN_TEMPLATE), float(MIN_TEMPLATE * MIN_TEMPLATE)
    width = float(stats[label, cv2.CC_STAT_WIDTH])
    height = float(stats[label, cv2.CC_STAT_HEIGHT])
    return max(width, height), float(stats[label, cv2.CC_STAT_AREA])


def _mask_png(mask: Image) -> bytes:
    height, width = mask.shape
    if width > PREVIEW_MAX_WIDTH:
        new_height = round(height * PREVIEW_MAX_WIDTH / width)
        mask = np.asarray(
            cv2.resize(mask, (PREVIEW_MAX_WIDTH, new_height), interpolation=cv2.INTER_NEAREST),
            dtype=np.uint8,
        )
    overlay = np.zeros((*mask.shape, 4), dtype=np.uint8)
    overlay[mask > 0] = MASK_COLOR_BGRA
    ok, encoded = cv2.imencode(".png", overlay)
    if not ok:
        raise InvalidInputError("Falha ao gerar a pré-visualização.")
    return bytes(encoded.tobytes())
