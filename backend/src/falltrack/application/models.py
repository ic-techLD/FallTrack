"""Entidades persistidas e estados dos recursos."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from .schemas import AnalysisSettings, TrackingConfig

LOCAL_OWNER = "local"
"""Dono único enquanto não houver autenticação (ponto de extensão multiusuário)."""


class VideoStatus(StrEnum):
    """Situação de um vídeo enviado."""

    PREPARING = "preparing"
    READY = "ready"
    FAILED = "failed"


class AnalysisStatus(StrEnum):
    """Situação de uma análise."""

    TRACKING = "tracking"
    READY = "ready"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ContainerFamily(StrEnum):
    """Famílias de contêiner aceitas, identificadas pela assinatura do arquivo."""

    MP4 = "mp4"
    WEBM = "webm"
    AVI = "avi"


@dataclass(frozen=True, slots=True)
class VideoMetadata:
    """Metadados obtidos com ffprobe. Largura e altura já consideram a rotação."""

    duration_s: float
    fps: float
    width: int
    height: int
    codec: str
    container: str
    pixel_format: str | None
    frame_count: int | None
    rotation: int
    variable_frame_rate: bool


@dataclass(slots=True)
class VideoRecord:
    """Vídeo armazenado."""

    id: str
    owner_id: str
    display_name: str
    family: ContainerFamily
    original_key: str
    playback_key: str | None
    size_bytes: int
    metadata: VideoMetadata
    status: VideoStatus
    created_at: datetime
    job_id: str | None = None
    error: str | None = None


@dataclass(slots=True)
class AnalysisRecord:
    """Análise: configuração do rastreamento, ajustes do cálculo e resultado bruto."""

    id: str
    owner_id: str
    video_id: str
    name: str
    status: AnalysisStatus
    tracking: TrackingConfig
    settings: AnalysisSettings
    created_at: datetime
    updated_at: datetime
    track_key: str | None = None
    job_id: str | None = None
    error: str | None = None
