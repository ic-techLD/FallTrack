"""Configuracao central do aplicativo.

Tudo que e caminho, limite ou porta fica aqui. Nenhum outro modulo monta
caminho de arquivo por conta propria.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Set

BASE_DIR = Path(__file__).resolve().parents[2]


@dataclass
class Settings:
    # Servidor: 127.0.0.1 de proposito. A API e LOCAL e nao deve ficar
    # exposta na internet (requisito 14 e 16 do briefing).
    host: str = os.getenv("TA_HOST", "127.0.0.1")
    port: int = int(os.getenv("TA_PORT", "8000"))

    base_dir: Path = BASE_DIR
    data_dir: Path = BASE_DIR / "data"
    media_dir: Path = BASE_DIR / "data" / "media"
    analyses_dir: Path = BASE_DIR / "data" / "analyses"
    frontend_dir: Path = BASE_DIR / "frontend"

    max_upload_mb: int = int(os.getenv("TA_MAX_UPLOAD_MB", "200"))
    max_video_seconds: int = 120
    max_tracking_frames: int = 900

    image_extensions: Set[str] = field(default_factory=lambda: {
        ".jpg", ".jpeg", ".png", ".bmp", ".webp"})
    video_extensions: Set[str] = field(default_factory=lambda: {
        ".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v"})

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def allowed_extensions(self) -> Set[str]:
        return self.image_extensions | self.video_extensions

    def ensure_dirs(self) -> None:
        for d in (self.data_dir, self.media_dir, self.analyses_dir):
            d.mkdir(parents=True, exist_ok=True)


settings = Settings()
settings.ensure_dirs()
