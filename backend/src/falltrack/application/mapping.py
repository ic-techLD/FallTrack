"""Conversão das configurações validadas em objetos do domínio."""

from __future__ import annotations

from ..domain.analysis import AnalysisOptions, TimeWindow
from ..domain.calibration import AxisFrame, Calibration, ScaleReference
from ..domain.fitting.registry import VerticalModel
from ..domain.geometry import Point2D, Rect
from ..domain.smoothing import SmoothingMethod, SmoothingOptions
from ..domain.track import Track, TrackEdits
from .schemas import AnalysisSettings, CalibrationConfig, EditsConfig, PointIn, RectIn


def to_point(point: PointIn) -> Point2D:
    """Ponto validado para o domínio."""
    return Point2D(point.x, point.y)


def to_rect(rect: RectIn | None) -> Rect | None:
    """Retângulo validado para o domínio."""
    return None if rect is None else Rect(rect.x, rect.y, rect.width, rect.height)


def build_calibration(config: CalibrationConfig, track: Track) -> Calibration:
    """Monta a calibração. Sem origem informada, usa o primeiro ponto detectado."""
    origin = to_point(config.origin) if config.origin else _default_origin(track)
    if config.vertical_top is not None and config.vertical_bottom is not None:
        axes = AxisFrame.from_plumb_line(
            origin, to_point(config.vertical_top), to_point(config.vertical_bottom)
        )
    else:
        axes = AxisFrame(origin=origin)
    scale = None
    if config.scale is not None:
        scale = ScaleReference(
            to_point(config.scale.start), to_point(config.scale.end), config.scale.distance_m
        )
    return Calibration(axes=axes, scale=scale)


def build_edits(config: EditsConfig) -> TrackEdits:
    """Edições manuais para o domínio."""
    return TrackEdits(
        excluded_frames=frozenset(config.excluded_frames),
        corrections={c.frame: Point2D(c.x, c.y) for c in config.corrections},
    )


def build_options(settings: AnalysisSettings) -> AnalysisOptions:
    """Opções de cálculo para o domínio."""
    window = None
    if settings.window is not None:
        window = TimeWindow(settings.window.start_s, settings.window.end_s)
    return AnalysisOptions(
        model=VerticalModel(settings.fit.model),
        smoothing=SmoothingOptions(
            method=SmoothingMethod(settings.smoothing.method),
            window=settings.smoothing.window,
            polyorder=settings.smoothing.polyorder,
        ),
        window=window,
        horizontal_degree=settings.fit.horizontal_degree,
        g_reference=settings.fit.g_reference,
        outlier_threshold=settings.fit.outlier_threshold,
        exclude_outliers=settings.fit.exclude_outliers,
        compare_models=settings.fit.compare_models,
    )


def _default_origin(track: Track) -> Point2D:
    for sample in track.samples:
        if sample.x is not None and sample.y is not None:
            return Point2D(sample.x, sample.y)
    return Point2D(track.width / 2.0, track.height / 2.0)
