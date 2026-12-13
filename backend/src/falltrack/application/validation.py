"""Validação dos parâmetros contra os metadados reais do vídeo."""

from __future__ import annotations

from ..domain.errors import InvalidInputError
from .mapping import to_rect
from .models import VideoMetadata
from .schemas import AnalysisSettings, PointIn, TemplateDetectorConfig, TrackingConfig

MIN_TRACKED_FRAMES = 4


def validate_time(t_s: float, metadata: VideoMetadata) -> None:
    """Confere se o instante está dentro do vídeo."""
    if t_s > metadata.duration_s + 1.0 / metadata.fps:
        raise InvalidInputError("O instante escolhido está depois do fim do vídeo.")


def validate_point(point: PointIn, metadata: VideoMetadata, label: str) -> None:
    """Confere se o ponto está dentro do quadro."""
    if point.x > metadata.width or point.y > metadata.height:
        raise InvalidInputError(f"{label} está fora do quadro do vídeo.")


def validate_tracking(tracking: TrackingConfig, metadata: VideoMetadata) -> None:
    """Intervalo, região de interesse, ponto de partida e amostragem coerentes com o vídeo."""
    tolerance = 1.0 / metadata.fps
    if tracking.start_s >= metadata.duration_s:
        raise InvalidInputError("O início do intervalo está depois do fim do vídeo.")
    if tracking.end_s > metadata.duration_s + tolerance:
        raise InvalidInputError("O fim do intervalo passa da duração do vídeo.")
    expected_frames = (tracking.end_s - tracking.start_s) * metadata.fps / tracking.stride
    if expected_frames < MIN_TRACKED_FRAMES:
        raise InvalidInputError("O intervalo é curto demais para a amostragem escolhida.")
    roi = to_rect(tracking.roi)
    if roi is not None and not roi.fits_inside(metadata.width, metadata.height):
        raise InvalidInputError("A região de interesse sai do quadro do vídeo.")
    detector = tracking.detector
    if isinstance(detector, TemplateDetectorConfig):
        validate_point(detector.seed, metadata, "O ponto do objeto")
        if roi is not None and not (
            roi.x <= detector.seed.x <= roi.x + roi.width
            and roi.y <= detector.seed.y <= roi.y + roi.height
        ):
            raise InvalidInputError(
                "O ponto do objeto precisa estar dentro da região de interesse."
            )


def validate_settings(settings: AnalysisSettings, metadata: VideoMetadata) -> None:
    """Pontos de calibração, janela e correções coerentes com o vídeo."""
    calibration = settings.calibration
    labeled_points = [
        (calibration.origin, "A origem"),
        (calibration.vertical_top, "O ponto superior da vertical"),
        (calibration.vertical_bottom, "O ponto inferior da vertical"),
        (calibration.scale.start if calibration.scale else None, "O ponto inicial da escala"),
        (calibration.scale.end if calibration.scale else None, "O ponto final da escala"),
    ]
    for point, label in labeled_points:
        if point is not None:
            validate_point(point, metadata, label)
    if settings.window is not None:
        validate_time(settings.window.start_s, metadata)
    for correction in settings.edits.corrections:
        validate_point(PointIn(x=correction.x, y=correction.y), metadata, "Uma correção")
