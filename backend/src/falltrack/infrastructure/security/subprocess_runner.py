"""Execução segura de ferramentas externas (ffmpeg, ffprobe).

Regras: argumentos sempre em lista (nunca ``shell=True``), sem entrada padrão,
tempo limite obrigatório e, em sistemas POSIX, limite de memória do processo.
"""

from __future__ import annotations

import functools
import logging
import os
import subprocess
from collections.abc import Callable, Sequence
from pathlib import Path

from ...domain.errors import DependencyMissingError, JobTimeoutError
from .limits import apply_memory_limit

logger = logging.getLogger(__name__)

STDERR_LOG_LIMIT = 2000


def _memory_limiter(memory_limit_mb: int | None) -> Callable[[], None] | None:
    if memory_limit_mb is None or os.name != "posix":
        return None
    return functools.partial(apply_memory_limit, memory_limit_mb)


def run_tool(
    args: Sequence[str], timeout_s: float, memory_limit_mb: int | None = None
) -> subprocess.CompletedProcess[bytes]:
    """Executa a ferramenta e devolve a saída. Não interpreta o código de saída."""
    try:
        return subprocess.run(
            list(args),
            capture_output=True,
            timeout=timeout_s,
            check=False,
            shell=False,
            stdin=subprocess.DEVNULL,
            preexec_fn=_memory_limiter(memory_limit_mb),
        )
    except FileNotFoundError as exc:
        raise DependencyMissingError(
            f"A ferramenta '{Path(args[0]).name}' não foi encontrada. "
            "Instale o FFmpeg (veja o README)."
        ) from exc
    except subprocess.TimeoutExpired as exc:
        raise JobTimeoutError("A análise do arquivo excedeu o tempo limite.") from exc


def start_tool(args: Sequence[str], memory_limit_mb: int | None = None) -> subprocess.Popen[str]:
    """Inicia a ferramenta com saída padrão em texto, para acompanhar o progresso."""
    try:
        return subprocess.Popen(
            list(args),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            stdin=subprocess.DEVNULL,
            text=True,
            shell=False,
            preexec_fn=_memory_limiter(memory_limit_mb),  # noqa: PLW1509
        )
    except FileNotFoundError as exc:
        raise DependencyMissingError(
            f"A ferramenta '{Path(args[0]).name}' não foi encontrada. "
            "Instale o FFmpeg (veja o README)."
        ) from exc


def log_tool_failure(tool: str, returncode: int, stderr: str | bytes) -> None:
    """Registra a falha nos logs (o usuário recebe só uma mensagem genérica)."""
    text = stderr.decode("utf-8", "replace") if isinstance(stderr, bytes) else stderr
    logger.warning(
        "tool_failed",
        extra={"tool": tool, "returncode": returncode, "stderr": text[-STDERR_LOG_LIMIT:]},
    )
