"""Repositórios em SQLite (metadados de vídeos e análises)."""

from __future__ import annotations

import json
import sqlite3
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any

from ...application.models import (
    AnalysisRecord,
    AnalysisStatus,
    ContainerFamily,
    VideoMetadata,
    VideoRecord,
    VideoStatus,
)
from ...application.schemas import AnalysisSettings, TrackingConfig

_SCHEMA = """
CREATE TABLE IF NOT EXISTS videos (
    id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL,
    display_name TEXT NOT NULL,
    family TEXT NOT NULL,
    original_key TEXT NOT NULL,
    playback_key TEXT,
    size_bytes INTEGER NOT NULL,
    metadata TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL,
    job_id TEXT,
    error TEXT
);
CREATE TABLE IF NOT EXISTS analyses (
    id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL,
    video_id TEXT NOT NULL REFERENCES videos(id),
    name TEXT NOT NULL,
    status TEXT NOT NULL,
    tracking TEXT NOT NULL,
    settings TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    track_key TEXT,
    job_id TEXT,
    error TEXT
);
CREATE INDEX IF NOT EXISTS idx_analyses_owner ON analyses(owner_id, updated_at);
CREATE INDEX IF NOT EXISTS idx_analyses_video ON analyses(video_id);
CREATE INDEX IF NOT EXISTS idx_videos_status ON videos(status);
"""


class SqliteDatabase:
    """Conexões curtas, serializadas por trava (o volume local é pequeno)."""

    def __init__(self, path: Path) -> None:
        self._path = path
        self._lock = threading.Lock()
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as connection:
            connection.executescript(_SCHEMA)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        """Abre uma conexão com transação; confirma ao sair sem erro."""
        with self._lock:
            connection = sqlite3.connect(self._path)
            connection.row_factory = sqlite3.Row
            try:
                connection.execute("PRAGMA foreign_keys = ON")
                yield connection
                connection.commit()
            except BaseException:
                connection.rollback()
                raise
            finally:
                connection.close()


class SqliteVideoRepository:
    """Implementação de ``VideoRepository``."""

    def __init__(self, database: SqliteDatabase) -> None:
        self._db = database

    def add(self, record: VideoRecord) -> None:
        """Insere um vídeo."""
        row = _video_row(record)
        columns = ", ".join(row)
        placeholders = ", ".join(f":{c}" for c in row)
        with self._db.connect() as connection:
            connection.execute(
                f"INSERT INTO videos ({columns}) VALUES ({placeholders})",  # noqa: S608
                row,
            )

    def get(self, video_id: str) -> VideoRecord | None:
        """Busca por id."""
        with self._db.connect() as connection:
            row = connection.execute("SELECT * FROM videos WHERE id = ?", (video_id,)).fetchone()
        return _video_from(row) if row else None

    def update(self, record: VideoRecord) -> None:
        """Atualiza todos os campos."""
        row = _video_row(record)
        assignments = ", ".join(f"{c} = :{c}" for c in row if c != "id")
        with self._db.connect() as connection:
            connection.execute(f"UPDATE videos SET {assignments} WHERE id = :id", row)  # noqa: S608

    def delete(self, video_id: str) -> None:
        """Remove o vídeo."""
        with self._db.connect() as connection:
            connection.execute("DELETE FROM videos WHERE id = ?", (video_id,))

    def list_by_status(self, status: VideoStatus) -> list[VideoRecord]:
        """Vídeos em uma situação."""
        with self._db.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM videos WHERE status = ?", (status.value,)
            ).fetchall()
        return [_video_from(r) for r in rows]

    def list_created_before(self, moment: datetime) -> list[VideoRecord]:
        """Vídeos criados antes do instante."""
        with self._db.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM videos WHERE created_at < ?", (moment.isoformat(),)
            ).fetchall()
        return [_video_from(r) for r in rows]


class SqliteAnalysisRepository:
    """Implementação de ``AnalysisRepository``."""

    def __init__(self, database: SqliteDatabase) -> None:
        self._db = database

    def add(self, record: AnalysisRecord) -> None:
        """Insere uma análise."""
        row = _analysis_row(record)
        columns = ", ".join(row)
        placeholders = ", ".join(f":{c}" for c in row)
        with self._db.connect() as connection:
            connection.execute(
                f"INSERT INTO analyses ({columns}) VALUES ({placeholders})",  # noqa: S608
                row,
            )

    def get(self, analysis_id: str) -> AnalysisRecord | None:
        """Busca por id."""
        with self._db.connect() as connection:
            row = connection.execute(
                "SELECT * FROM analyses WHERE id = ?", (analysis_id,)
            ).fetchone()
        return _analysis_from(row) if row else None

    def update(self, record: AnalysisRecord) -> None:
        """Atualiza todos os campos."""
        row = _analysis_row(record)
        assignments = ", ".join(f"{c} = :{c}" for c in row if c != "id")
        with self._db.connect() as connection:
            connection.execute(f"UPDATE analyses SET {assignments} WHERE id = :id", row)  # noqa: S608

    def delete(self, analysis_id: str) -> None:
        """Remove a análise."""
        with self._db.connect() as connection:
            connection.execute("DELETE FROM analyses WHERE id = ?", (analysis_id,))

    def list_for_owner(self, owner_id: str) -> list[AnalysisRecord]:
        """Análises do dono, da mais recente para a mais antiga."""
        with self._db.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM analyses WHERE owner_id = ? ORDER BY updated_at DESC",
                (owner_id,),
            ).fetchall()
        return [_analysis_from(r) for r in rows]

    def count_for_video(self, video_id: str) -> int:
        """Quantas análises usam o vídeo."""
        with self._db.connect() as connection:
            row = connection.execute(
                "SELECT COUNT(*) FROM analyses WHERE video_id = ?", (video_id,)
            ).fetchone()
        return int(row[0])

    def save_settings(
        self, analysis_id: str, settings: AnalysisSettings, updated_at: datetime
    ) -> None:
        """Atualiza só as configurações (não interfere no estado do processamento)."""
        with self._db.connect() as connection:
            connection.execute(
                "UPDATE analyses SET settings = ?, updated_at = ? WHERE id = ?",
                (settings.model_dump_json(), updated_at.isoformat(), analysis_id),
            )

    def save_name(self, analysis_id: str, name: str, updated_at: datetime) -> None:
        """Atualiza só o nome."""
        with self._db.connect() as connection:
            connection.execute(
                "UPDATE analyses SET name = ?, updated_at = ? WHERE id = ?",
                (name, updated_at.isoformat(), analysis_id),
            )

    def list_by_status(self, status: str) -> list[AnalysisRecord]:
        """Análises em uma situação."""
        with self._db.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM analyses WHERE status = ?", (status,)
            ).fetchall()
        return [_analysis_from(r) for r in rows]


def _video_row(record: VideoRecord) -> dict[str, Any]:
    return {
        "id": record.id,
        "owner_id": record.owner_id,
        "display_name": record.display_name,
        "family": record.family.value,
        "original_key": record.original_key,
        "playback_key": record.playback_key,
        "size_bytes": record.size_bytes,
        "metadata": json.dumps(asdict(record.metadata)),
        "status": record.status.value,
        "created_at": record.created_at.isoformat(),
        "job_id": record.job_id,
        "error": record.error,
    }


def _video_from(row: sqlite3.Row) -> VideoRecord:
    return VideoRecord(
        id=row["id"],
        owner_id=row["owner_id"],
        display_name=row["display_name"],
        family=ContainerFamily(row["family"]),
        original_key=row["original_key"],
        playback_key=row["playback_key"],
        size_bytes=int(row["size_bytes"]),
        metadata=VideoMetadata(**json.loads(row["metadata"])),
        status=VideoStatus(row["status"]),
        created_at=datetime.fromisoformat(row["created_at"]),
        job_id=row["job_id"],
        error=row["error"],
    )


def _analysis_row(record: AnalysisRecord) -> dict[str, Any]:
    return {
        "id": record.id,
        "owner_id": record.owner_id,
        "video_id": record.video_id,
        "name": record.name,
        "status": record.status.value,
        "tracking": record.tracking.model_dump_json(),
        "settings": record.settings.model_dump_json(),
        "created_at": record.created_at.isoformat(),
        "updated_at": record.updated_at.isoformat(),
        "track_key": record.track_key,
        "job_id": record.job_id,
        "error": record.error,
    }


def _analysis_from(row: sqlite3.Row) -> AnalysisRecord:
    return AnalysisRecord(
        id=row["id"],
        owner_id=row["owner_id"],
        video_id=row["video_id"],
        name=row["name"],
        status=AnalysisStatus(row["status"]),
        tracking=TrackingConfig.model_validate_json(row["tracking"]),
        settings=AnalysisSettings.model_validate_json(row["settings"]),
        created_at=datetime.fromisoformat(row["created_at"]),
        updated_at=datetime.fromisoformat(row["updated_at"]),
        track_key=row["track_key"],
        job_id=row["job_id"],
        error=row["error"],
    )
