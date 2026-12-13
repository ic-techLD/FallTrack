"""Dependências injetadas nas rotas."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Path, Request

from ..application.models import LOCAL_OWNER
from ..bootstrap import Container
from .rate_limit import SlidingWindowRateLimiter

ID_PATTERN = r"^[0-9a-f]{32}$"
ResourceId = Annotated[str, Path(pattern=ID_PATTERN)]


@dataclass
class RateLimits:
    """Limitadores por grupo de rotas."""

    uploads: SlidingWindowRateLimiter
    jobs: SlidingWindowRateLimiter
    previews: SlidingWindowRateLimiter


def get_container(request: Request) -> Container:
    """Container criado no ciclo de vida da aplicação."""
    container: Container = request.app.state.container
    return container


def get_rate_limits(request: Request) -> RateLimits:
    """Limitadores criados junto com a aplicação."""
    limits: RateLimits = request.app.state.rate_limits
    return limits


def current_owner() -> str:
    """Dono das requisições.

    Ponto de extensão para autenticação: hoje há um único usuário local. Com
    login, este provedor passa a ler o usuário da sessão ou do token.
    """
    return LOCAL_OWNER


def _client_key(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def limit_uploads(
    request: Request, limits: Annotated[RateLimits, Depends(get_rate_limits)]
) -> None:
    """Rate limit dos uploads."""
    limits.uploads.check(_client_key(request))


def limit_jobs(request: Request, limits: Annotated[RateLimits, Depends(get_rate_limits)]) -> None:
    """Rate limit da criação de processamentos."""
    limits.jobs.check(_client_key(request))


def limit_previews(
    request: Request, limits: Annotated[RateLimits, Depends(get_rate_limits)]
) -> None:
    """Rate limit das pré-visualizações (leem quadros do vídeo)."""
    limits.previews.check(_client_key(request))


ContainerDep = Annotated[Container, Depends(get_container)]
OwnerDep = Annotated[str, Depends(current_owner)]
