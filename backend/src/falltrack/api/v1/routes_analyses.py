"""Rotas de análises: criação, histórico, recálculo e exportação."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Response

from ...application.schemas import AnalysisSettings
from ..deps import ContainerDep, OwnerDep, ResourceId, limit_jobs
from .schemas import (
    AnalysisListItem,
    AnalysisOut,
    AnalysisViewOut,
    CreateAnalysisIn,
    RenameIn,
    RetrackIn,
    analysis_out,
    analysis_view_out,
)

router = APIRouter(prefix="/analyses", tags=["análises"])


@router.post("", status_code=202, dependencies=[Depends(limit_jobs)])
def create_analysis(
    body: CreateAnalysisIn, container: ContainerDep, owner: OwnerDep
) -> AnalysisOut:
    """Cria a análise e inicia o processamento do vídeo."""
    service = container.analyses
    record = service.create(body.video_id, owner, body.name, body.tracking, body.settings)
    return analysis_out(record, service.video_of(record))


@router.get("")
def list_analyses(container: ContainerDep, owner: OwnerDep) -> list[AnalysisListItem]:
    """Histórico de análises salvas."""
    return [
        AnalysisListItem(
            id=record.id,
            name=record.name,
            status=record.status.value,
            created_at=record.created_at,
            updated_at=record.updated_at,
            video_name=video.display_name if video else None,
            duration_s=video.metadata.duration_s if video else None,
        )
        for record, video in container.analyses.list(owner)
    ]


@router.get("/{analysis_id}")
def get_analysis(analysis_id: ResourceId, container: ContainerDep, owner: OwnerDep) -> AnalysisOut:
    """Dados da análise."""
    service = container.analyses
    record = service.get(analysis_id, owner)
    return analysis_out(record, service.video_of(record))


@router.patch("/{analysis_id}")
def rename_analysis(
    analysis_id: ResourceId, body: RenameIn, container: ContainerDep, owner: OwnerDep
) -> AnalysisOut:
    """Renomeia a análise."""
    service = container.analyses
    record = service.rename(analysis_id, owner, body.name)
    return analysis_out(record, service.video_of(record))


@router.delete("/{analysis_id}", status_code=204)
def delete_analysis(analysis_id: ResourceId, container: ContainerDep, owner: OwnerDep) -> Response:
    """Apaga a análise e seus arquivos."""
    container.analyses.delete(analysis_id, owner)
    return Response(status_code=204)


@router.post("/{analysis_id}/track", status_code=202, dependencies=[Depends(limit_jobs)])
def retrack_analysis(
    analysis_id: ResourceId, body: RetrackIn, container: ContainerDep, owner: OwnerDep
) -> AnalysisOut:
    """Processa o vídeo de novo com outra configuração."""
    service = container.analyses
    record = service.retrack(analysis_id, owner, body.tracking)
    return analysis_out(record, service.video_of(record))


@router.get("/{analysis_id}/result")
def get_result(
    analysis_id: ResourceId, container: ContainerDep, owner: OwnerDep
) -> AnalysisViewOut:
    """Resultado calculado com as configurações salvas."""
    return analysis_view_out(container.analyses.view(analysis_id, owner))


@router.put("/{analysis_id}/settings")
def update_settings(
    analysis_id: ResourceId, body: AnalysisSettings, container: ContainerDep, owner: OwnerDep
) -> AnalysisViewOut:
    """Recalcula e salva novas configurações, sem reprocessar o vídeo."""
    return analysis_view_out(container.analyses.update_settings(analysis_id, owner, body))


@router.get("/{analysis_id}/export/{fmt}")
def export_analysis(
    analysis_id: ResourceId,
    fmt: Literal["csv", "json", "pdf"],
    container: ContainerDep,
    owner: OwnerDep,
) -> Response:
    """Exporta o resultado em CSV, JSON ou PDF."""
    exported = container.analyses.export(analysis_id, owner, fmt)
    return Response(
        content=exported.content,
        media_type=exported.media_type,
        headers={"Content-Disposition": f'attachment; filename="{exported.filename}"'},
    )
