"""Rotas de sistema: saúde e limites."""

from __future__ import annotations

from fastapi import APIRouter

from ... import __version__
from ..deps import ContainerDep
from .schemas import HealthOut, LimitsOut

router = APIRouter(tags=["sistema"])


@router.get("/health")
def health() -> HealthOut:
    """Servidor em funcionamento."""
    return HealthOut(status="ok", version=__version__)


@router.get("/limits")
def limits(container: ContainerDep) -> LimitsOut:
    """Limites de upload e de vídeo."""
    settings = container.settings
    return LimitsOut(
        max_upload_mb=settings.max_upload_mb,
        max_video_seconds=settings.max_video_seconds,
        max_video_width=settings.max_video_width,
        max_video_height=settings.max_video_height,
        accepted_formats=["MP4", "MOV", "WebM", "AVI"],
    )
