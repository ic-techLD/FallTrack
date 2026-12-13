"""Tipos dos processamentos em segundo plano."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Any, Protocol


class JobState(StrEnum):
    """Estados de um job."""

    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


TERMINAL_STATES = frozenset({JobState.SUCCEEDED, JobState.FAILED, JobState.CANCELLED})


class JobKind(StrEnum):
    """Tipos de job."""

    TRANSCODE = "transcode"
    TRACKING = "tracking"


@dataclass(frozen=True, slots=True)
class JobStatus:
    """Fotografia do estado de um job."""

    id: str
    kind: JobKind
    subject_id: str
    state: JobState
    progress: float
    message: str
    error: str | None
    created_at: datetime
    finished_at: datetime | None

    @property
    def is_terminal(self) -> bool:
        """Indica se o job terminou (com sucesso, falha ou cancelamento)."""
        return self.state in TERMINAL_STATES


class JobReporter(Protocol):
    """Canal do job em execução para relatar progresso e checar cancelamento."""

    def progress(self, fraction: float, message: str) -> None:
        """Informa o progresso (0 a 1)."""

    def check(self) -> None:
        """Levanta ``JobCancelledError`` ou ``JobTimeoutError`` quando o job deve parar."""


JobPayload = Mapping[str, Any]
JobOutput = dict[str, Any]
JobHandler = Callable[[JobPayload, JobReporter], JobOutput]
JobListener = Callable[[JobStatus, JobOutput | None], None]
