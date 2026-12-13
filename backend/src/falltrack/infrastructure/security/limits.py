"""Limite de memória para processos (somente POSIX; no Windows não há equivalente simples)."""

from __future__ import annotations

import sys

BYTES_PER_MEGABYTE = 1024 * 1024


def apply_memory_limit(memory_limit_mb: int) -> None:
    """Limita o espaço de endereçamento do processo atual."""
    if sys.platform == "win32":
        return
    import resource  # noqa: PLC0415 - módulo existe apenas em POSIX

    limit = memory_limit_mb * BYTES_PER_MEGABYTE
    resource.setrlimit(resource.RLIMIT_AS, (limit, limit))
