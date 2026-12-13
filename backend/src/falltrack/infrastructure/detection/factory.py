"""Registro dos detectores: escolhe a implementação pela configuração."""

from __future__ import annotations

from ...application.ports import Detector
from ...application.schemas import (
    BackgroundDetectorConfig,
    ColorDetectorConfig,
    DetectorConfig,
    TemplateDetectorConfig,
)
from .background import BackgroundDetector
from .color import ColorDetector
from .template import TemplateDetector

MIN_AREA = 1.0
MIN_SIZE = 8


class OpenCvDetectorFactory:
    """Cria detectores OpenCV ajustando tamanhos ao fator de redução dos quadros."""

    def create(self, config: DetectorConfig, scale: float) -> Detector:
        """Detector correspondente à configuração."""
        area_scale = scale * scale
        if isinstance(config, ColorDetectorConfig):
            return ColorDetector(
                config.hsv_lower, config.hsv_upper, max(MIN_AREA, config.min_area_px * area_scale)
            )
        if isinstance(config, BackgroundDetectorConfig):
            return BackgroundDetector(
                config.history, config.var_threshold, max(MIN_AREA, config.min_area_px * area_scale)
            )
        if isinstance(config, TemplateDetectorConfig):
            return TemplateDetector(
                max(MIN_SIZE, round(config.template_size * scale)),
                max(MIN_SIZE, round(config.search_margin * scale)),
                config.min_score,
            )
        raise TypeError(type(config).__name__)
