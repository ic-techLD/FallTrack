"""Rotas de jobs: estado, progresso em tempo real (SSE) e cancelamento."""

from __future__ import annotations

import asyncio
import time
from collections.abc import AsyncIterator

from fastapi import APIRouter, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse

from ...application.jobs import JobKind, JobStatus
from ...bootstrap import Container
from ...domain.errors import NotFoundError
from ..deps import ContainerDep, OwnerDep, ResourceId
from .schemas import JobOut, job_out

router = APIRouter(prefix="/jobs", tags=["processamentos"])

POLL_INTERVAL_S = 0.3
KEEPALIVE_INTERVAL_S = 15.0


def _owned_job(container: Container, job_id: str, owner: str) -> JobStatus:
    """Estado do job, conferindo que o recurso associado pertence ao usuário."""
    status = container.jobs.get(job_id)
    if status is None:
        raise NotFoundError("Processamento não encontrado.")
    if status.kind is JobKind.TRACKING:
        container.analyses.get(status.subject_id, owner)
    else:
        container.videos.get(status.subject_id, owner)
    return status


@router.get("/{job_id}")
def get_job(job_id: ResourceId, container: ContainerDep, owner: OwnerDep) -> JobOut:
    """Estado atual do processamento."""
    return job_out(_owned_job(container, job_id, owner))


@router.post("/{job_id}/cancel", status_code=202)
def cancel_job(job_id: ResourceId, container: ContainerDep, owner: OwnerDep) -> JobOut:
    """Pede o cancelamento."""
    _owned_job(container, job_id, owner)
    container.jobs.cancel(job_id)
    return job_out(_owned_job(container, job_id, owner))


@router.get("/{job_id}/events")
async def job_events(
    job_id: ResourceId, request: Request, container: ContainerDep, owner: OwnerDep
) -> StreamingResponse:
    """Server-Sent Events com o progresso até o job terminar."""
    await run_in_threadpool(_owned_job, container, job_id, owner)

    async def stream() -> AsyncIterator[str]:
        last_payload = ""
        last_sent = time.monotonic()
        while not await request.is_disconnected():
            status = await run_in_threadpool(container.jobs.get, job_id)
            if status is None:
                yield "event: gone\ndata: {}\n\n"
                return
            payload = job_out(status).model_dump_json()
            if payload != last_payload:
                yield f"event: progress\ndata: {payload}\n\n"
                last_payload = payload
                last_sent = time.monotonic()
            elif time.monotonic() - last_sent > KEEPALIVE_INTERVAL_S:
                yield ": keep-alive\n\n"
                last_sent = time.monotonic()
            if status.is_terminal:
                return
            await asyncio.sleep(POLL_INTERVAL_S)

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
