"""Higienização de textos fornecidos pelo usuário (nomes exibidos na interface)."""

from __future__ import annotations

import re
import unicodedata

from ..domain.errors import InvalidInputError

MAX_NAME_LENGTH = 120
DEFAULT_VIDEO_NAME = "video"
_WHITESPACE = re.compile(r"\s+")


def _strip_control(text: str) -> str:
    return "".join(ch for ch in text if not unicodedata.category(ch).startswith("C"))


def sanitize_display_name(raw: str | None) -> str:
    """Nome do arquivo apenas para exibição: sem diretórios nem caracteres de controle.

    Este valor nunca é usado como caminho no disco.
    """
    base = re.split(r"[\\/]", raw or "")[-1]
    cleaned = _WHITESPACE.sub(" ", _strip_control(base)).strip()
    return cleaned[:MAX_NAME_LENGTH] or DEFAULT_VIDEO_NAME


def clean_analysis_name(raw: str) -> str:
    """Nome de análise normalizado; rejeita nomes vazios."""
    cleaned = _WHITESPACE.sub(" ", _strip_control(raw)).strip()
    if not cleaned:
        raise InvalidInputError("Informe um nome para a análise.")
    return cleaned[:MAX_NAME_LENGTH]
