"""Entrega de arquivos com suporte a requisições parciais (HTTP Range).

Necessário para o navegador navegar livremente pelo vídeo.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from pathlib import Path

from fastapi.responses import FileResponse, Response, StreamingResponse

CHUNK_BYTES = 256 * 1024
_RANGE_PATTERN = re.compile(r"bytes=(\d*)-(\d*)")


def ranged_file_response(path: Path, media_type: str, range_header: str | None) -> Response:
    """Resposta completa (200) ou parcial (206) conforme o cabeçalho Range."""
    size = path.stat().st_size
    if not range_header:
        return FileResponse(path, media_type=media_type, headers={"Accept-Ranges": "bytes"})
    bounds = _parse_range(range_header.strip(), size)
    if bounds is None:
        return Response(status_code=416, headers={"Content-Range": f"bytes */{size}"})
    start, end = bounds
    length = end - start + 1
    return StreamingResponse(
        _read_slice(path, start, length),
        status_code=206,
        media_type=media_type,
        headers={
            "Content-Range": f"bytes {start}-{end}/{size}",
            "Accept-Ranges": "bytes",
            "Content-Length": str(length),
        },
    )


def _parse_range(header: str, size: int) -> tuple[int, int] | None:
    match = _RANGE_PATTERN.fullmatch(header)
    if match is None or size == 0:
        return None
    first, last = match.groups()
    if not first and not last:
        return None
    if not first:
        start = max(0, size - int(last))
        end = size - 1
    else:
        start = int(first)
        end = min(int(last), size - 1) if last else size - 1
    if start > end or start >= size:
        return None
    return start, end


def _read_slice(path: Path, start: int, length: int) -> Iterator[bytes]:
    with path.open("rb") as handle:
        handle.seek(start)
        remaining = length
        while remaining > 0:
            chunk = handle.read(min(CHUNK_BYTES, remaining))
            if not chunk:
                break
            remaining -= len(chunk)
            yield chunk
