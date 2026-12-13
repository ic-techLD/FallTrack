"""Leitura de metadados com ffprobe."""

from __future__ import annotations

import json
import math
from fractions import Fraction
from pathlib import Path
from typing import Any

from ...application.models import VideoMetadata
from ...domain.errors import UnsupportedMediaError
from ..security.subprocess_runner import log_tool_failure, run_tool

QUARTER_TURN = 90
HALF_TURN = 180
VFR_TOLERANCE = 0.01


class FfprobeProber:
    """Implementação de ``VideoProber`` com ffprobe."""

    def __init__(self, executable: str, timeout_s: float) -> None:
        self._executable = executable
        self._timeout_s = timeout_s

    def probe(self, path: Path) -> VideoMetadata:
        """Lê os metadados do primeiro fluxo de vídeo."""
        result = run_tool(
            [
                self._executable,
                "-v",
                "error",
                "-print_format",
                "json",
                "-show_format",
                "-show_streams",
                str(path),
            ],
            timeout_s=self._timeout_s,
        )
        if result.returncode != 0:
            log_tool_failure("ffprobe", result.returncode, result.stderr)
            raise UnsupportedMediaError("O arquivo não pôde ser lido como vídeo.")
        try:
            data: dict[str, Any] = json.loads(result.stdout)
            return _parse(data)
        except (ValueError, KeyError, TypeError, ZeroDivisionError) as exc:
            raise UnsupportedMediaError("O arquivo não pôde ser lido como vídeo.") from exc


def _parse(data: dict[str, Any]) -> VideoMetadata:
    streams = [
        s
        for s in data.get("streams", [])
        if s.get("codec_type") == "video" and not s.get("disposition", {}).get("attached_pic")
    ]
    if not streams:
        raise UnsupportedMediaError("O arquivo não contém uma trilha de vídeo.")
    stream = streams[0]
    fmt = data.get("format", {})
    avg_rate = _rate(stream.get("avg_frame_rate"))
    base_rate = _rate(stream.get("r_frame_rate"))
    fps = avg_rate or base_rate
    if not fps:
        raise UnsupportedMediaError("Não foi possível determinar a taxa de quadros do vídeo.")
    duration = _float(fmt.get("duration")) or _float(stream.get("duration")) or 0.0
    rotation = _rotation(stream)
    width, height = int(stream["width"]), int(stream["height"])
    if rotation % HALF_TURN == QUARTER_TURN:
        width, height = height, width
    frames = stream.get("nb_frames")
    return VideoMetadata(
        duration_s=duration,
        fps=fps,
        width=width,
        height=height,
        codec=str(stream.get("codec_name", "")),
        container=str(fmt.get("format_name", "")),
        pixel_format=stream.get("pix_fmt"),
        frame_count=int(frames) if frames and str(frames).isdigit() else None,
        rotation=rotation,
        variable_frame_rate=bool(
            avg_rate and base_rate and abs(avg_rate - base_rate) / base_rate > VFR_TOLERANCE
        ),
    )


def _rate(value: object) -> float | None:
    if not value or value == "0/0":
        return None
    rate = float(Fraction(str(value)))
    return rate if math.isfinite(rate) and rate > 0 else None


def _float(value: object) -> float | None:
    try:
        number = float(str(value))
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) and number > 0 else None


def _rotation(stream: dict[str, Any]) -> int:
    for side in stream.get("side_data_list", []) or []:
        if "rotation" in side:
            return int(float(side["rotation"])) % 360
    tag = (stream.get("tags") or {}).get("rotate")
    return int(float(tag)) % 360 if tag else 0
