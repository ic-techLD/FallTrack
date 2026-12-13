"""Fila de jobs em processos separados (``ProcessPoolExecutor``).

O processamento pesado roda fora do processo da API, então a interface nunca
trava. Progresso e cancelamento trafegam por dicionários compartilhados de um
``multiprocessing.Manager``. Para hospedar com vários servidores, basta outra
implementação de ``JobQueue`` (por exemplo Redis/Celery).
"""

from __future__ import annotations

import functools
import logging
import multiprocessing
import threading
import time
import uuid
from collections import defaultdict
from collections.abc import Mapping, MutableMapping
from concurrent.futures import Future, ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from typing import Any

from ...application.jobs import (
    JobHandler,
    JobKind,
    JobListener,
    JobOutput,
    JobPayload,
    JobState,
    JobStatus,
)
from ...domain.errors import CapacityError, DomainError, JobCancelledError, JobTimeoutError
from ...logging_setup import configure_logging, job_id_var
from ..security.limits import apply_memory_limit

logger = logging.getLogger(__name__)

PROGRESS_THROTTLE_S = 0.2
GENERIC_FAILURE = "Falha inesperada no processamento."
_FINAL_MESSAGES = {JobState.SUCCEEDED: "Concluído", JobState.CANCELLED: "Cancelado"}


class _WorkerReporter:
    """Reporter usado dentro do processo de trabalho."""

    def __init__(
        self,
        job_id: str,
        shared: MutableMapping[str, Any],
        cancel_flags: Mapping[str, bool],
        deadline: float,
    ) -> None:
        self._job_id = job_id
        self._shared = shared
        self._cancel_flags = cancel_flags
        self._deadline = deadline
        self._last_update = 0.0

    def progress(self, fraction: float, message: str) -> None:
        now = time.monotonic()
        if now - self._last_update < PROGRESS_THROTTLE_S and fraction < 1.0:
            return
        self._last_update = now
        self._shared[self._job_id] = {
            "state": JobState.RUNNING.value,
            "progress": max(0.0, min(1.0, fraction)),
            "message": message,
        }

    def check(self) -> None:
        if self._cancel_flags.get(self._job_id):
            raise JobCancelledError("Processamento cancelado.")
        if time.time() > self._deadline:
            raise JobTimeoutError("O processamento excedeu o tempo máximo permitido.")


def _initialize_worker(memory_limit_mb: int, log_level: str, log_json: bool) -> None:
    configure_logging(log_level, log_json)
    apply_memory_limit(memory_limit_mb)


def _execute(
    handler: JobHandler,
    job_id: str,
    payload: JobPayload,
    shared: MutableMapping[str, Any],
    cancel_flags: Mapping[str, bool],
    deadline: float,
) -> JobOutput:
    token = job_id_var.set(job_id)
    try:
        reporter = _WorkerReporter(job_id, shared, cancel_flags, deadline)
        reporter.check()
        reporter.progress(0.0, "Iniciando")
        logger.info("job_started")
        output = handler(payload, reporter)
        logger.info("job_finished")
        return output
    finally:
        job_id_var.reset(token)


@dataclass
class _Entry:
    status: JobStatus
    future: Future[JobOutput] | None


class ProcessPoolJobQueue:
    """Implementação de ``JobQueue`` com processos locais."""

    def __init__(
        self,
        handlers: Mapping[JobKind, JobHandler],
        *,
        max_workers: int,
        max_pending: int,
        timeout_s: float,
        memory_limit_mb: int,
        log_level: str,
        log_json: bool,
    ) -> None:
        self._handlers = dict(handlers)
        self._capacity = max_workers + max_pending
        self._max_workers = max_workers
        self._timeout_s = timeout_s
        self._init_args = (memory_limit_mb, log_level, log_json)
        self._context = multiprocessing.get_context("spawn")
        self._manager = self._context.Manager()
        self._shared: MutableMapping[str, Any] = self._manager.dict()
        self._cancel_flags: MutableMapping[str, bool] = self._manager.dict()
        self._executor = self._new_executor()
        self._lock = threading.RLock()
        self._entries: dict[str, _Entry] = {}
        self._listeners: dict[JobKind, list[JobListener]] = defaultdict(list)
        self._closing = False

    def _new_executor(self) -> ProcessPoolExecutor:
        return ProcessPoolExecutor(
            max_workers=self._max_workers,
            mp_context=self._context,
            initializer=_initialize_worker,
            initargs=self._init_args,
        )

    def submit(self, kind: JobKind, payload: JobPayload, subject_id: str) -> JobStatus:
        """Enfileira o job, respeitando o limite de jobs ativos."""
        handler = self._handlers[kind]
        with self._lock:
            active = sum(1 for e in self._entries.values() if not e.status.is_terminal)
            if active >= self._capacity:
                raise CapacityError(
                    "Há processamentos demais em andamento. Aguarde um terminar e tente de novo."
                )
            job_id = uuid.uuid4().hex
            status = JobStatus(
                id=job_id,
                kind=kind,
                subject_id=subject_id,
                state=JobState.QUEUED,
                progress=0.0,
                message="Na fila",
                error=None,
                created_at=datetime.now(UTC),
                finished_at=None,
            )
            self._cancel_flags[job_id] = False
            entry = _Entry(status=status, future=None)
            self._entries[job_id] = entry
            future = self._executor.submit(
                _execute,
                handler,
                job_id,
                dict(payload),
                self._shared,
                self._cancel_flags,
                time.time() + self._timeout_s,
            )
            entry.future = future
        future.add_done_callback(functools.partial(self._complete, job_id))
        logger.info("job_submitted", extra={"job_id": job_id, "kind": kind.value})
        return status

    def get(self, job_id: str) -> JobStatus | None:
        """Estado atual, com o progresso relatado pelo processo de trabalho."""
        with self._lock:
            entry = self._entries.get(job_id)
            if entry is None:
                return None
            status = entry.status
        if status.is_terminal:
            return status
        live = self._shared.get(job_id)
        if not live:
            return status
        return replace(
            status,
            state=JobState(live["state"]),
            progress=float(live["progress"]),
            message=str(live["message"]),
        )

    def cancel(self, job_id: str) -> bool:
        """Pede o cancelamento; jobs ainda na fila são descartados na hora."""
        with self._lock:
            entry = self._entries.get(job_id)
            if entry is None or entry.status.is_terminal:
                return False
            self._cancel_flags[job_id] = True
            future = entry.future
        if future is not None:
            future.cancel()
        logger.info("job_cancel_requested", extra={"job_id": job_id})
        return True

    def add_listener(self, kind: JobKind, listener: JobListener) -> None:
        """Registra uma função chamada no término dos jobs do tipo."""
        self._listeners[kind].append(listener)

    def purge_finished(self, older_than: timedelta) -> int:
        """Esquece jobs terminados há muito tempo."""
        cutoff = datetime.now(UTC) - older_than
        with self._lock:
            stale = [
                job_id
                for job_id, e in self._entries.items()
                if e.status.finished_at is not None and e.status.finished_at < cutoff
            ]
            for job_id in stale:
                del self._entries[job_id]
        return len(stale)

    def shutdown(self) -> None:
        """Cancela tudo, espera os processos pararem e só então desliga o Manager."""
        with self._lock:
            self._closing = True
            for job_id, entry in self._entries.items():
                if not entry.status.is_terminal:
                    self._cancel_flags[job_id] = True
        self._executor.shutdown(wait=True, cancel_futures=True)
        self._manager.shutdown()

    def _complete(self, job_id: str, future: Future[JobOutput]) -> None:
        """Finaliza o job. Os ouvintes rodam antes de o estado final ficar visível,
        para que quem vê o job concluído já encontre o recurso atualizado."""
        state, error, output = self._outcome(job_id, future)
        with self._lock:
            entry = self._entries.get(job_id)
            if entry is None:
                return
            final = replace(
                entry.status,
                state=state,
                error=error,
                progress=1.0 if state is JobState.SUCCEEDED else entry.status.progress,
                message=_FINAL_MESSAGES.get(state, "Falhou"),
                finished_at=datetime.now(UTC),
            )
        for listener in self._listeners[final.kind]:
            try:
                listener(final, output)
            except Exception:
                logger.exception("job_listener_failed", extra={"job_id": job_id})
        with self._lock:
            entry.status = final
        self._forget_shared(job_id)
        logger.info("job_completed", extra={"job_id": job_id, "state": state.value})

    def _forget_shared(self, job_id: str) -> None:
        if self._closing:
            return
        try:
            self._shared.pop(job_id, None)
            self._cancel_flags.pop(job_id, None)
        except (OSError, EOFError):
            logger.warning("job_state_cleanup_failed", extra={"job_id": job_id})

    def _outcome(
        self, job_id: str, future: Future[JobOutput]
    ) -> tuple[JobState, str | None, JobOutput | None]:
        if future.cancelled():
            return JobState.CANCELLED, None, None
        exc = future.exception()
        if exc is None:
            return JobState.SUCCEEDED, None, future.result()
        if isinstance(exc, JobCancelledError):
            return JobState.CANCELLED, None, None
        if isinstance(exc, DomainError):
            return JobState.FAILED, exc.message, None
        if isinstance(exc, BrokenProcessPool):
            logger.error("worker_pool_broken", extra={"job_id": job_id})
            with self._lock:
                self._executor = self._new_executor()
        else:
            logger.error("job_failed", extra={"job_id": job_id}, exc_info=exc)
        return JobState.FAILED, GENERIC_FAILURE, None
