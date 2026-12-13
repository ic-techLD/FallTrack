"""Identificação do tipo real do arquivo pela assinatura (magic bytes).

A extensão e o ``Content-Type`` enviados pelo cliente são ignorados.
"""

from __future__ import annotations

from .models import ContainerFamily

SIGNATURE_BYTES = 16
_EBML_MAGIC = b"\x1a\x45\xdf\xa3"
_RIFF_MAGIC = b"RIFF"
_AVI_MAGIC = b"AVI "
_ISO_BMFF_ATOMS = frozenset({b"ftyp", b"moov", b"mdat", b"wide", b"free", b"skip", b"pnot"})

STORED_EXTENSION = {
    ContainerFamily.MP4: "mp4",
    ContainerFamily.WEBM: "webm",
    ContainerFamily.AVI: "avi",
}

_FFPROBE_FORMATS = {
    ContainerFamily.MP4: frozenset({"mov", "mp4"}),
    ContainerFamily.WEBM: frozenset({"matroska", "webm"}),
    ContainerFamily.AVI: frozenset({"avi"}),
}


def sniff_container(head: bytes) -> ContainerFamily | None:
    """Identifica MP4/MOV, WebM/Matroska ou AVI pelos primeiros bytes."""
    if len(head) >= 12 and head[:4] == _RIFF_MAGIC and head[8:12] == _AVI_MAGIC:
        return ContainerFamily.AVI
    if head[:4] == _EBML_MAGIC:
        return ContainerFamily.WEBM
    if len(head) >= 8 and head[4:8] in _ISO_BMFF_ATOMS:
        return ContainerFamily.MP4
    return None


def format_matches(family: ContainerFamily, ffprobe_format: str) -> bool:
    """Confere se o formato detectado pelo ffprobe é coerente com a assinatura."""
    names = {name.strip() for name in ffprobe_format.split(",")}
    return bool(names & _FFPROBE_FORMATS[family])
