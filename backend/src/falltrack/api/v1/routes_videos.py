"""Rotas de vídeos."""

from __future__ import annotations

from typing import Annotated
from urllib.parse import unquote

from fastapi import APIRouter, Depends, Header, Request, Response
from fastapi.concurrency import run_in_threadpool

from ..deps import ContainerDep, OwnerDep, ResourceId, limit_previews, limit_uploads
from ..streaming import ranged_file_response
from ..uploads import receive_upload
from .schemas import (
    PreviewIn,
    PreviewOut,
    SuggestIn,
    SuggestionOut,
    VideoOut,
    preview_out,
    suggestion_out,
    video_out,
)

router = APIRouter(prefix="/videos", tags=["vídeos"])
MAX_FILENAME_HEADER = 1024


@router.post("", status_code=201, dependencies=[Depends(limit_uploads)])
async def upload_video(
    request: Request,
    container: ContainerDep,
    owner: OwnerDep,
    x_filename: Annotated[str | None, Header(max_length=MAX_FILENAME_HEADER)] = None,
) -> VideoOut:
    """Recebe o vídeo como corpo bruto da requisição.

    O nome original (cabeçalho ``X-Filename``, codificado em URL) serve apenas
    para exibição; o arquivo é gravado com um identificador gerado.
    """
    staged = await receive_upload(request, container.storage, container.settings.max_upload_bytes)
    record = await run_in_threadpool(
        container.videos.ingest, staged, unquote(x_filename or ""), owner
    )
    return video_out(record)


@router.get("/{video_id}")
def get_video(video_id: ResourceId, container: ContainerDep, owner: OwnerDep) -> VideoOut:
    """Dados do vídeo."""
    return video_out(container.videos.get(video_id, owner))


@router.delete("/{video_id}", status_code=204)
def delete_video(video_id: ResourceId, container: ContainerDep, owner: OwnerDep) -> Response:
    """Apaga um vídeo que não pertence a nenhuma análise."""
    container.videos.delete(video_id, owner)
    return Response(status_code=204)


@router.get("/{video_id}/stream")
def stream_video(
    video_id: ResourceId, request: Request, container: ContainerDep, owner: OwnerDep
) -> Response:
    """Arquivo de reprodução, com suporte a Range."""
    playback = container.videos.playback(video_id, owner)
    return ranged_file_response(playback.path, playback.media_type, request.headers.get("range"))


@router.post("/{video_id}/preview", dependencies=[Depends(limit_previews)])
def preview_detection(
    video_id: ResourceId, body: PreviewIn, container: ContainerDep, owner: OwnerDep
) -> PreviewOut:
    """Pré-visualiza a detecção em um quadro."""
    preview = container.videos.preview_detection(video_id, owner, body.t_s, body.detector, body.roi)
    return preview_out(preview)


@router.post("/{video_id}/suggest", dependencies=[Depends(limit_previews)])
def suggest_object(
    video_id: ResourceId, body: SuggestIn, container: ContainerDep, owner: OwnerDep
) -> SuggestionOut:
    """Sugere a configuração de detecção a partir de um clique."""
    suggestion = container.videos.suggest_object(video_id, owner, body.t_s, body.point, body.radius)
    return suggestion_out(suggestion)
