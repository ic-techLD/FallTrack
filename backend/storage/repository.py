"""Armazenamento local em JSON.

Simples de proposito. A interface `AnalysisRepository` isola o resto do
sistema do formato: trocar por SQLite ou por um banco remoto no futuro
significa escrever outra classe com os mesmos quatro metodos.
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..core.config import settings
from ..core.security import sanitize_filename


class AnalysisRepository:
    def __init__(self, directory: Optional[Path] = None):
        self.directory = Path(directory or settings.analyses_dir)
        self.directory.mkdir(parents=True, exist_ok=True)

    def _path(self, analysis_id: str) -> Path:
        return self.directory / (sanitize_filename(analysis_id) + ".json")

    def save(self, record: Dict[str, Any]) -> Dict[str, Any]:
        analysis_id = record.get("id") or uuid.uuid4().hex
        record["id"] = analysis_id
        record.setdefault("created_at", datetime.now(timezone.utc).isoformat())
        record["updated_at"] = datetime.now(timezone.utc).isoformat()
        self._path(analysis_id).write_text(
            json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
        return record

    def get(self, analysis_id: str) -> Optional[Dict[str, Any]]:
        p = self._path(analysis_id)
        if not p.exists():
            return None
        return json.loads(p.read_text(encoding="utf-8"))

    def list(self) -> List[Dict[str, Any]]:
        out = []
        for p in sorted(self.directory.glob("*.json"),
                        key=lambda f: f.stat().st_mtime, reverse=True):
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                continue
            out.append({
                "id": data.get("id"),
                "title": data.get("title") or "Analise",
                "created_at": data.get("created_at"),
                "media_type": (data.get("media") or {}).get("type"),
                "n_points": (data.get("result", {}).get("input", {}) or {}).get("n_points"),
                "quality": (data.get("result", {}).get("reliability", {}) or {}).get("label"),
            })
        return out

    def delete(self, analysis_id: str) -> bool:
        p = self._path(analysis_id)
        if p.exists():
            p.unlink()
            return True
        return False


repository = AnalysisRepository()
