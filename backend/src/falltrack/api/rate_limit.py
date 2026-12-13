"""Limitação de taxa simples por cliente (janela deslizante em memória).

Suficiente para uso local; em hospedagem com várias instâncias, troque por um
limitador compartilhado (Redis) ou pelo proxy reverso.
"""

from __future__ import annotations

import threading
import time
from collections import deque
from collections.abc import Callable

from ..domain.errors import RateLimitedError

WINDOW_S = 60.0


class SlidingWindowRateLimiter:
    """Permite até ``limit`` chamadas por ``window_s`` segundos por chave."""

    def __init__(
        self, limit: int, window_s: float = WINDOW_S, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self._limit = limit
        self._window_s = window_s
        self._clock = clock
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def check(self, key: str) -> None:
        """Registra a chamada ou levanta ``RateLimitedError``."""
        now = self._clock()
        with self._lock:
            hits = self._hits.setdefault(key, deque())
            while hits and now - hits[0] > self._window_s:
                hits.popleft()
            if len(hits) >= self._limit:
                raise RateLimitedError(
                    "Muitas requisições em pouco tempo. Aguarde alguns segundos."
                )
            hits.append(now)
            self._forget_idle(now)

    def _forget_idle(self, now: float) -> None:
        idle = [k for k, v in self._hits.items() if not v or now - v[-1] > self._window_s]
        for key in idle:
            del self._hits[key]
