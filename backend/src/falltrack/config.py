"""Configuração da aplicação, lida de variáveis de ambiente (12-factor).

Todas as variáveis usam o prefixo ``FALLTRACK_``. Um arquivo ``.env`` na raiz do
repositório é lido se existir; veja ``.env.example``.
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]
BYTES_PER_MEGABYTE = 1024 * 1024
SECONDS_PER_HOUR = 3600.0


class Settings(BaseSettings):
    """Parâmetros de execução. Valores padrão são seguros para uso local."""

    model_config = SettingsConfigDict(
        env_prefix="FALLTRACK_",
        env_file=REPO_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    environment: Literal["development", "production"] = "development"
    host: str = "127.0.0.1"
    port: int = Field(default=8000, ge=1, le=65535)
    data_dir: Path = REPO_ROOT / "data"
    frontend_dist: Path = REPO_ROOT / "frontend" / "dist"
    cors_origins: list[str] = ["http://127.0.0.1:5173", "http://localhost:5173"]
    allowed_hosts: list[str] = ["127.0.0.1", "localhost"]
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    log_json: bool = True

    max_upload_mb: int = Field(default=1024, ge=1, le=10240)
    max_video_seconds: float = Field(default=300.0, gt=0, le=3600)
    max_video_width: int = Field(default=4096, ge=64, le=16384)
    max_video_height: int = Field(default=4096, ge=64, le=16384)
    min_video_fps: float = Field(default=5.0, gt=0)
    max_video_fps: float = Field(default=1000.0, gt=0)

    ffmpeg_path: str = "ffmpeg"
    ffprobe_path: str = "ffprobe"
    ffprobe_timeout_s: float = Field(default=30.0, gt=0)
    transcode_timeout_s: float = Field(default=1800.0, gt=0)

    max_concurrent_jobs: int = Field(default=2, ge=1, le=32)
    max_pending_jobs: int = Field(default=4, ge=0, le=100)
    job_timeout_s: float = Field(default=1800.0, gt=0)
    worker_memory_limit_mb: int = Field(default=4096, ge=256)

    rate_limit_uploads_per_minute: int = Field(default=10, ge=1)
    rate_limit_jobs_per_minute: int = Field(default=20, ge=1)
    rate_limit_previews_per_minute: int = Field(default=120, ge=1)

    temp_file_ttl_hours: float = Field(default=6.0, gt=0)
    orphan_video_ttl_hours: float = Field(default=24.0, gt=0)
    finished_job_ttl_hours: float = Field(default=24.0, gt=0)
    cleanup_interval_minutes: float = Field(default=30.0, gt=0)

    @property
    def max_upload_bytes(self) -> int:
        """Limite de upload em bytes."""
        return self.max_upload_mb * BYTES_PER_MEGABYTE

    @property
    def database_path(self) -> Path:
        """Arquivo SQLite com os metadados."""
        return self.data_dir / "falltrack.db"

    @property
    def is_development(self) -> bool:
        """Indica o modo de desenvolvimento (documentação da API habilitada)."""
        return self.environment == "development"
