"""Configurações enviadas pelo usuário, validadas com rigor (nunca confiar no frontend).

Estes modelos são compartilhados pela API (corpo das requisições), pelos jobs
(payload serializado) e pela persistência (JSON no SQLite).
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from ..domain.constants import STANDARD_GRAVITY

MAX_COORDINATE = 16384.0
MAX_TIME_S = 3600.0
MAX_HUE = 179
MAX_CHANNEL = 255
CENTIMETERS_PER_METER = 100.0

Coordinate = Annotated[float, Field(ge=0, le=MAX_COORDINATE, allow_inf_nan=False)]
TimeSeconds = Annotated[float, Field(ge=0, le=MAX_TIME_S, allow_inf_nan=False)]
Channel = Annotated[int, Field(ge=0, le=MAX_CHANNEL)]


class StrictModel(BaseModel):
    """Base: rejeita campos desconhecidos e é imutável."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class PointIn(StrictModel):
    """Ponto em pixels do quadro original."""

    x: Coordinate
    y: Coordinate


class RectIn(StrictModel):
    """Retângulo em pixels do quadro original."""

    x: Annotated[int, Field(ge=0, le=int(MAX_COORDINATE))]
    y: Annotated[int, Field(ge=0, le=int(MAX_COORDINATE))]
    width: Annotated[int, Field(ge=8, le=int(MAX_COORDINATE))]
    height: Annotated[int, Field(ge=8, le=int(MAX_COORDINATE))]


class ColorDetectorConfig(StrictModel):
    """Detecção por faixa de cor em HSV (H de 0 a 179, como no OpenCV).

    Se ``hsv_lower[0] > hsv_upper[0]`` a faixa de matiz dá a volta (vermelhos).
    """

    kind: Literal["color"] = "color"
    hsv_lower: tuple[Channel, Channel, Channel]
    hsv_upper: tuple[Channel, Channel, Channel]
    min_area_px: Annotated[int, Field(ge=1, le=1_000_000)] = 12

    @model_validator(mode="after")
    def _check_ranges(self) -> ColorDetectorConfig:
        if self.hsv_lower[0] > MAX_HUE or self.hsv_upper[0] > MAX_HUE:
            raise ValueError("A matiz (H) deve estar entre 0 e 179.")
        if self.hsv_lower[1] > self.hsv_upper[1] or self.hsv_lower[2] > self.hsv_upper[2]:
            raise ValueError("Os limites inferiores de S e V devem ser menores que os superiores.")
        return self


class BackgroundDetectorConfig(StrictModel):
    """Detecção por subtração de fundo (MOG2)."""

    kind: Literal["background"] = "background"
    history: Annotated[int, Field(ge=10, le=5000)] = 200
    var_threshold: Annotated[float, Field(ge=2, le=500)] = 32.0
    min_area_px: Annotated[int, Field(ge=1, le=1_000_000)] = 20


class TemplateDetectorConfig(StrictModel):
    """Detecção por correspondência de modelo, a partir de um clique no objeto."""

    kind: Literal["template"] = "template"
    seed: PointIn
    template_size: Annotated[int, Field(ge=8, le=400)] = 40
    search_margin: Annotated[int, Field(ge=16, le=2000)] = 120
    min_score: Annotated[float, Field(ge=0.1, le=1.0)] = 0.55


DetectorConfig = Annotated[
    ColorDetectorConfig | BackgroundDetectorConfig | TemplateDetectorConfig,
    Field(discriminator="kind"),
]


class TrackingConfig(StrictModel):
    """Parâmetros do processamento do vídeo."""

    start_s: TimeSeconds
    end_s: TimeSeconds
    roi: RectIn | None = None
    stride: Annotated[int, Field(ge=1, le=30)] = 1
    downscale: Annotated[float, Field(ge=0.2, le=1.0)] = 1.0
    detector: DetectorConfig

    @model_validator(mode="after")
    def _check_interval(self) -> TrackingConfig:
        if self.end_s <= self.start_s:
            raise ValueError("O fim do intervalo deve ser maior que o início.")
        return self


class ScaleIn(StrictModel):
    """Referência de escala: dois pontos e a distância real entre eles."""

    start: PointIn
    end: PointIn
    distance: Annotated[float, Field(gt=0, le=10_000, allow_inf_nan=False)]
    unit: Literal["m", "cm"] = "m"

    @property
    def distance_m(self) -> float:
        """Distância convertida para metros."""
        return self.distance / CENTIMETERS_PER_METER if self.unit == "cm" else self.distance


class CalibrationConfig(StrictModel):
    """Calibração: origem, eixo vertical opcional e escala opcional."""

    origin: PointIn | None = None
    vertical_top: PointIn | None = None
    vertical_bottom: PointIn | None = None
    scale: ScaleIn | None = None

    @model_validator(mode="after")
    def _check_vertical(self) -> CalibrationConfig:
        if (self.vertical_top is None) != (self.vertical_bottom is None):
            raise ValueError("Informe os dois pontos da linha vertical, ou nenhum.")
        return self


class SmoothingConfig(StrictModel):
    """Suavização das derivadas."""

    method: Literal["none", "savgol"] = "savgol"
    window: Annotated[int, Field(ge=3, le=101)] = 9
    polyorder: Annotated[int, Field(ge=2, le=5)] = 2

    @model_validator(mode="after")
    def _check_window(self) -> SmoothingConfig:
        if self.window % 2 == 0:
            raise ValueError("A janela de suavização deve ser ímpar.")
        if self.polyorder >= self.window:
            raise ValueError("A ordem do polinômio deve ser menor que a janela.")
        return self


class FitConfig(StrictModel):
    """Modelo de ajuste e critérios."""

    model: Literal["free_fall", "linear_drag", "quadratic_drag"] = "free_fall"
    horizontal_degree: Literal[1, 2] = 1
    g_reference: Annotated[float, Field(gt=0, le=100, allow_inf_nan=False)] = STANDARD_GRAVITY
    outlier_threshold: Annotated[float, Field(ge=1.5, le=10)] = 3.5
    exclude_outliers: bool = False
    compare_models: bool = True


class WindowConfig(StrictModel):
    """Janela de tempo do ajuste."""

    start_s: TimeSeconds
    end_s: TimeSeconds

    @model_validator(mode="after")
    def _check_window(self) -> WindowConfig:
        if self.end_s <= self.start_s:
            raise ValueError("O fim da janela deve ser maior que o início.")
        return self


class CorrectionIn(StrictModel):
    """Posição corrigida manualmente para um quadro."""

    frame: Annotated[int, Field(ge=0, le=10_000_000)]
    x: Coordinate
    y: Coordinate


class EditsConfig(StrictModel):
    """Edições manuais sobre o rastreamento."""

    excluded_frames: Annotated[
        list[Annotated[int, Field(ge=0, le=10_000_000)]], Field(max_length=200_000)
    ] = []
    corrections: Annotated[list[CorrectionIn], Field(max_length=20_000)] = []


class AnalysisSettings(StrictModel):
    """Tudo o que influencia o cálculo e pode mudar sem reprocessar o vídeo."""

    calibration: CalibrationConfig = CalibrationConfig()
    smoothing: SmoothingConfig = SmoothingConfig()
    fit: FitConfig = FitConfig()
    window: WindowConfig | None = None
    edits: EditsConfig = EditsConfig()
