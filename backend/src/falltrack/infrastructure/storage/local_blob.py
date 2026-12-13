"""Armazenamento de arquivos em disco local, com chaves validadas.

Nenhum nome enviado pelo usuário chega aqui: as chaves são montadas pela
aplicação com UUIDs. Ainda assim, toda chave é validada e o caminho final é
conferido contra a raiz (defesa em profundidade contra path traversal).
"""

from __future__ import annotations

import os
import re
import shutil
import time
import uuid
from datetime import timedelta
from pathlib import Path

from ...domain.errors import InvalidInputError, NotFoundError

_KEY_PATTERN = re.compile(r"^[a-z0-9_\-]+(/[a-z0-9_\-]+)*(\.[a-z0-9]+)?$")
_PRIVATE_DIR_MODE = 0o700
_PRIVATE_FILE_MODE = 0o600


class LocalBlobStorage:
    """Implementação de ``BlobStorage`` em uma pasta local."""

    def __init__(self, root: Path) -> None:
        self._blobs = (root / "blobs").resolve()
        self._temp = (root / "tmp").resolve()
        for directory in (self._blobs, self._temp):
            directory.mkdir(parents=True, exist_ok=True)
            _restrict(directory, _PRIVATE_DIR_MODE)

    def new_temp_path(self, suffix: str) -> Path:
        """Caminho exclusivo na área temporária."""
        if not re.fullmatch(r"\.[a-z0-9]{1,10}", suffix):
            raise InvalidInputError("Sufixo de arquivo temporário inválido.")
        return self._temp / f"{uuid.uuid4().hex}{suffix}"

    def put_file(self, key: str, source: Path) -> None:
        """Move o arquivo para a chave."""
        target = self._resolve(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(source), target)
        _restrict(target, _PRIVATE_FILE_MODE)

    def put_bytes(self, key: str, data: bytes) -> None:
        """Grava os bytes de forma atômica (arquivo temporário + rename)."""
        target = self._resolve(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        staging = self.new_temp_path(".part")
        staging.write_bytes(data)
        _restrict(staging, _PRIVATE_FILE_MODE)
        staging.replace(target)

    def get_bytes(self, key: str) -> bytes:
        """Lê os bytes da chave."""
        return self.local_path(key).read_bytes()

    def local_path(self, key: str) -> Path:
        """Caminho do arquivo da chave."""
        path = self._resolve(key)
        if not path.is_file():
            raise NotFoundError("Arquivo não encontrado no armazenamento.")
        return path

    def exists(self, key: str) -> bool:
        """Indica se a chave existe."""
        return self._resolve(key).is_file()

    def delete_prefix(self, prefix: str) -> None:
        """Apaga a pasta (ou arquivo) do prefixo."""
        path = self._resolve(prefix)
        if path.is_dir():
            shutil.rmtree(path, ignore_errors=True)
        elif path.is_file():
            path.unlink(missing_ok=True)

    def purge_temp(self, older_than: timedelta) -> int:
        """Remove temporários mais antigos que o limite."""
        cutoff = time.time() - older_than.total_seconds()
        removed = 0
        for entry in self._temp.iterdir():
            if entry.is_file() and entry.stat().st_mtime < cutoff:
                entry.unlink(missing_ok=True)
                removed += 1
        return removed

    def _resolve(self, key: str) -> Path:
        if not _KEY_PATTERN.fullmatch(key):
            raise InvalidInputError("Chave de armazenamento inválida.")
        path = (self._blobs / key).resolve()
        if self._blobs not in path.parents:
            raise InvalidInputError("Chave de armazenamento inválida.")
        return path


def _restrict(path: Path, mode: int) -> None:
    """Permissões mínimas (apenas o dono). Sem efeito prático no Windows."""
    if os.name == "posix":
        path.chmod(mode)
