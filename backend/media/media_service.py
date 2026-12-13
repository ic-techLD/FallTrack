"""Recebimento e catalogo das midias do usuario.

As midias ficam SOMENTE em `data/media`, no computador do usuario. Nada e
enviado para servidores externos (requisito 15 do briefing).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

from ..core.config import settings
from ..core.security import (SecurityError, check_extension, check_size,
                             new_media_id, sanitize_filename)
from ..image_processing import image_service
from ..video_processing import video_service


@dataclass
class MediaRecord:
    id: str
    type: str            # "video" | "image"
    filename: str
    stored_name: str
    size_bytes: int
    created_at: str
    info: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class MediaService:
    def __init__(self, directory: Optional[Path] = None):
        self.directory = Path(directory or settings.media_dir)
        self.directory.mkdir(parents=True, exist_ok=True)

    def _index_path(self, media_id: str) -> Path:
        return self.directory / f"{media_id}.json"

    def save_upload(self, filename: str, content: bytes) -> MediaRecord:
        ext = check_extension(filename)
        check_size(len(content))

        media_id = new_media_id()
        stored_name = f"{media_id}{ext}"
        (self.directory / stored_name).write_bytes(content)

        kind = "video" if ext in settings.video_extensions else "image"
        path = self.directory / stored_name
        try:
            if kind == "video":
                info = video_service.probe(path).to_dict()
                if info["duration"] > settings.max_video_seconds:
                    raise SecurityError(
                        "Vídeo muito longo (%.0f s). O limite atual é %d s."
                        % (info["duration"], settings.max_video_seconds))
            else:
                info = image_service.probe(path).to_dict()
        except Exception:
            path.unlink(missing_ok=True)
            raise

        record = MediaRecord(
            id=media_id, type=kind, filename=sanitize_filename(filename),
            stored_name=stored_name, size_bytes=len(content),
            created_at=datetime.now(timezone.utc).isoformat(), info=info)
        self._index_path(media_id).write_text(
            json.dumps(record.to_dict(), ensure_ascii=False, indent=2),
            encoding="utf-8")
        return record

    def get(self, media_id: str) -> Optional[MediaRecord]:
        p = self._index_path(sanitize_filename(media_id))
        if not p.exists():
            return None
        return MediaRecord(**json.loads(p.read_text(encoding="utf-8")))

    def path_of(self, media_id: str) -> Path:
        record = self.get(media_id)
        if record is None:
            raise SecurityError("Mídia não encontrada.")
        path = (self.directory / record.stored_name).resolve()
        if self.directory.resolve() not in path.parents:
            raise SecurityError("Caminho de mídia inválido.")
        if not path.exists():
            raise SecurityError("O arquivo da mídia foi removido do disco.")
        return path

    def delete(self, media_id: str) -> bool:
        record = self.get(media_id)
        if not record:
            return False
        (self.directory / record.stored_name).unlink(missing_ok=True)
        self._index_path(record.id).unlink(missing_ok=True)
        return True


media_service = MediaService()
