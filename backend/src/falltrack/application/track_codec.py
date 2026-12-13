"""Serialização do rastreamento bruto em JSON colunar e compacto."""

from __future__ import annotations

import json
from typing import Any

from ..domain.errors import InvalidInputError
from ..domain.track import Sample, Track

FORMAT_VERSION = 1


def encode_track(track: Track) -> bytes:
    """Converte o rastreamento em bytes JSON."""
    payload = {
        "version": FORMAT_VERSION,
        "fps": track.fps,
        "width": track.width,
        "height": track.height,
        "frame": [s.frame for s in track.samples],
        "t": [s.t for s in track.samples],
        "x": [s.x for s in track.samples],
        "y": [s.y for s in track.samples],
    }
    return json.dumps(payload, separators=(",", ":")).encode("utf-8")


def decode_track(data: bytes) -> Track:
    """Reconstrói o rastreamento a partir dos bytes gravados."""
    try:
        payload: dict[str, Any] = json.loads(data)
        if payload.get("version") != FORMAT_VERSION:
            raise InvalidInputError("Formato de rastreamento desconhecido.")
        samples = tuple(
            Sample(
                frame=int(f),
                t=float(t),
                x=None if x is None else float(x),
                y=None if y is None else float(y),
            )
            for f, t, x, y in zip(
                payload["frame"], payload["t"], payload["x"], payload["y"], strict=True
            )
        )
        return Track(
            samples=samples,
            fps=float(payload["fps"]),
            width=int(payload["width"]),
            height=int(payload["height"]),
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise InvalidInputError("O rastreamento gravado está corrompido.") from exc
