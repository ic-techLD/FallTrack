"""Execução direta: ``python -m falltrack`` (usa host e porta das configurações)."""

from __future__ import annotations

import uvicorn

from .config import Settings


def main() -> None:
    """Sobe o servidor sem recarga automática."""
    settings = Settings()
    uvicorn.run(
        "falltrack.api.app_factory:create_app",
        factory=True,
        host=settings.host,
        port=settings.port,
        log_config=None,
        proxy_headers=False,
    )


if __name__ == "__main__":
    main()
