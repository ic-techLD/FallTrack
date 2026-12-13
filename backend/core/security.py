"""Boas praticas de seguranca do lado do servidor local.

O que este modulo garante:
  * nenhum nome de arquivo enviado pelo usuario e usado como caminho;
  * nenhum caminho pode escapar da pasta `data/` (path traversal);
  * apenas extensoes conhecidas sao aceitas;
  * o tamanho do upload e limitado.

O que ele NAO tenta fazer: esconder o codigo-fonte. Em ambiente de
desenvolvimento isso e impossivel, e fingir protecao seria pior do que nao
ter nenhuma (requisito 16 do briefing).
"""

from __future__ import annotations

import re
import uuid
from pathlib import Path

from .config import settings

_SAFE = re.compile(r"[^a-zA-Z0-9._-]+")


class SecurityError(Exception):
    pass


def sanitize_filename(name: str) -> str:
    """Remove tudo que nao seja seguro em um nome de arquivo."""
    name = Path(name or "arquivo").name
    name = _SAFE.sub("_", name).strip("._") or "arquivo"
    return name[:80]


def new_media_id() -> str:
    return uuid.uuid4().hex


def check_extension(filename: str) -> str:
    ext = Path(filename).suffix.lower()
    if ext not in settings.allowed_extensions:
        raise SecurityError(
            "Formato não suportado. Use imagem (%s) ou vídeo (%s)."
            % (", ".join(sorted(settings.image_extensions)),
               ", ".join(sorted(settings.video_extensions))))
    return ext


def check_size(size_bytes: int) -> None:
    if size_bytes > settings.max_upload_bytes:
        raise SecurityError(
            "Arquivo muito grande. O limite é %d MB." % settings.max_upload_mb)
    if size_bytes <= 0:
        raise SecurityError("Arquivo vazio ou inválido.")


def resolve_inside(directory: Path, filename: str) -> Path:
    """Monta um caminho e garante que ele esta dentro de `directory`."""
    target = (directory / sanitize_filename(filename)).resolve()
    root = directory.resolve()
    if root != target and root not in target.parents:
        raise SecurityError("Caminho de arquivo inválido.")
    return target
