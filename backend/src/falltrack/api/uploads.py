"""Recebimento do upload em streaming, com limite de tamanho aplicado durante a leitura.

O corpo da requisição é o próprio arquivo (``application/octet-stream``). Ele é
gravado em blocos na área temporária e a gravação é abortada assim que passa
do limite: o arquivo nunca é carregado inteiro na memória.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import Request

from ..application.ports import BlobStorage
from ..domain.errors import InvalidInputError, PayloadTooLargeError, UnsupportedMediaError

BYTES_PER_MEGABYTE = 1024 * 1024
# Tipo "não simples": força preflight CORS e impede envio por outros sites.
UPLOAD_CONTENT_TYPE = "application/octet-stream"


async def receive_upload(request: Request, storage: BlobStorage, max_bytes: int) -> Path:
    """Grava o corpo da requisição em um arquivo temporário e devolve o caminho."""
    too_large = PayloadTooLargeError(
        f"O arquivo passa do limite de {max_bytes // BYTES_PER_MEGABYTE} MB."
    )
    content_type = request.headers.get("content-type", "").split(";")[0].strip().lower()
    if content_type != UPLOAD_CONTENT_TYPE:
        raise UnsupportedMediaError("Envie o vídeo com Content-Type application/octet-stream.")
    declared = request.headers.get("content-length")
    if declared is not None:
        if not declared.isdigit():
            raise InvalidInputError("Cabeçalho Content-Length inválido.")
        if int(declared) > max_bytes:
            raise too_large
    path = storage.new_temp_path(".upload")
    received = 0
    try:
        with path.open("wb") as handle:
            async for chunk in request.stream():
                received += len(chunk)
                if received > max_bytes:
                    raise too_large
                handle.write(chunk)
        if received == 0:
            raise InvalidInputError("O arquivo enviado está vazio.")
    except BaseException:
        path.unlink(missing_ok=True)
        raise
    return path
