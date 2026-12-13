"""Contratos de entrada e saída da API v1."""

from __future__ import annotations

import base64
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, Field

from ...application.analyses import AnalysisView
from ...application.dto import AnalysisResultOut
from ...application.jobs import JobStatus
from ...application.models import AnalysisRecord, VideoRecord
from ...application.ports import DetectionPreview, ObjectSuggestion
from ...application.schemas import (
    AnalysisSettings,
    ColorDetectorConfig,
    DetectorConfig,
    PointIn,
    RectIn,
    StrictModel,
    TemplateDetectorConfig,
    TimeSeconds,
    TrackingConfig,
)
from ...application.text import MAX_NAME_LENGTH

API_PREFIX = "/api/v1"
IdString = Annotated[str, Field(pattern=r"^[0-9a-f]{32}$")]
NameString = Annotated[str, Field(min_length=1, max_length=MAX_NAME_LENGTH * 2)]


class VideoMetadataOut(BaseModel):
    """Metadados do vídeo."""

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


class VideoOut(BaseModel):
    """Vídeo enviado."""

    id: str
    display_name: str
    status: str
    size_bytes: int
    metadata: VideoMetadataOut
    job_id: str | None
    error: str | None
    created_at: datetime
    stream_url: str


class JobOut(BaseModel):
    """Estado de um processamento."""

    id: str
    kind: str
    subject_id: str
    state: str
    progress: float
    message: str
    error: str | None
    created_at: datetime
    finished_at: datetime | None


class AnalysisOut(BaseModel):
    """Análise com sua configuração."""

    id: str
    name: str
    status: str
    video: VideoOut
    job_id: str | None
    error: str | None
    created_at: datetime
    updated_at: datetime
    tracking: TrackingConfig
    settings: AnalysisSettings


class AnalysisListItem(BaseModel):
    """Item do histórico."""

    id: str
    name: str
    status: str
    created_at: datetime
    updated_at: datetime
    video_name: str | None
    duration_s: float | None


class AnalysisViewOut(BaseModel):
    """Análise e resultado calculado."""

    analysis: AnalysisOut
    result: AnalysisResultOut | None
    result_error: str | None


class CreateAnalysisIn(StrictModel):
    """Criação de uma análise."""

    video_id: IdString
    name: NameString
    tracking: TrackingConfig
    settings: AnalysisSettings | None = None


class RetrackIn(StrictModel):
    """Novo processamento com outra configuração."""

    tracking: TrackingConfig


class RenameIn(StrictModel):
    """Novo nome."""

    name: NameString


class PreviewIn(StrictModel):
    """Pedido de pré-visualização da detecção."""

    t_s: TimeSeconds
    roi: RectIn | None = None
    detector: DetectorConfig


class DetectionOut(BaseModel):
    """Posição detectada, em pixels do quadro original."""

    x: float
    y: float
    area: float
    score: float


class PreviewOut(BaseModel):
    """Máscara em PNG (base64) e detecção."""

    mask_png: str | None
    detection: DetectionOut | None
    note: str | None


class SuggestIn(StrictModel):
    """Clique sobre o objeto."""

    t_s: TimeSeconds
    point: PointIn
    radius: Annotated[int, Field(ge=3, le=60)] = 8


class SuggestionOut(BaseModel):
    """Configurações sugeridas."""

    color: ColorDetectorConfig
    template: TemplateDetectorConfig


class LimitsOut(BaseModel):
    """Limites aceitos pelo servidor."""

    max_upload_mb: int
    max_video_seconds: float
    max_video_width: int
    max_video_height: int
    accepted_formats: list[str]


class HealthOut(BaseModel):
    """Situação do servidor."""

    status: str
    version: str


def video_out(record: VideoRecord) -> VideoOut:
    """Converte o registro de vídeo."""
    meta = record.metadata
    return VideoOut(
        id=record.id,
        display_name=record.display_name,
        status=record.status.value,
        size_bytes=record.size_bytes,
        metadata=VideoMetadataOut(
            duration_s=meta.duration_s,
            fps=meta.fps,
            width=meta.width,
            height=meta.height,
            codec=meta.codec,
            container=meta.container,
            pixel_format=meta.pixel_format,
            frame_count=meta.frame_count,
            rotation=meta.rotation,
            variable_frame_rate=meta.variable_frame_rate,
        ),
        job_id=record.job_id,
        error=record.error,
        created_at=record.created_at,
        stream_url=f"{API_PREFIX}/videos/{record.id}/stream",
    )


def job_out(status: JobStatus) -> JobOut:
    """Converte o estado do job."""
    return JobOut(
        id=status.id,
        kind=status.kind.value,
        subject_id=status.subject_id,
        state=status.state.value,
        progress=status.progress,
        message=status.message,
        error=status.error,
        created_at=status.created_at,
        finished_at=status.finished_at,
    )


def analysis_out(record: AnalysisRecord, video: VideoRecord) -> AnalysisOut:
    """Converte a análise."""
    return AnalysisOut(
        id=record.id,
        name=record.name,
        status=record.status.value,
        video=video_out(video),
        job_id=record.job_id,
        error=record.error,
        created_at=record.created_at,
        updated_at=record.updated_at,
        tracking=record.tracking,
        settings=record.settings,
    )


def analysis_view_out(view: AnalysisView) -> AnalysisViewOut:
    """Converte a análise com resultado."""
    return AnalysisViewOut(
        analysis=analysis_out(view.record, view.video),
        result=view.result,
        result_error=view.result_error,
    )


def preview_out(preview: DetectionPreview) -> PreviewOut:
    """Converte a pré-visualização."""
    detection = preview.detection
    return PreviewOut(
        mask_png=base64.b64encode(preview.mask_png).decode("ascii") if preview.mask_png else None,
        detection=DetectionOut(
            x=detection.x, y=detection.y, area=detection.area, score=detection.score
        )
        if detection
        else None,
        note=preview.note,
    )


def suggestion_out(suggestion: ObjectSuggestion) -> SuggestionOut:
    """Converte a sugestão."""
    return SuggestionOut(color=suggestion.color, template=suggestion.template)
