"""Exportação tabular (CSV) e completa (JSON) do resultado."""

from __future__ import annotations

import csv
import io
import json
from datetime import datetime
from typing import Any

from .dto import AnalysisResultOut
from .models import AnalysisRecord, VideoRecord

_ROW_FIELDS = (
    "frame",
    "t",
    "status",
    "in_window",
    "outlier",
    "x_px",
    "y_px",
    "x",
    "y",
    "vx",
    "vy",
    "ax",
    "ay",
    "y_fit",
    "residual",
)


def result_to_csv(result: AnalysisResultOut) -> bytes:
    """CSV (separador vírgula, decimal ponto) com uma linha por quadro."""
    unit = result.unit
    header = [
        "frame",
        "t_s",
        "status",
        "in_window",
        "outlier",
        "x_px",
        "y_px",
        f"x_{unit}",
        f"y_{unit}",
        f"vx_{unit}_s",
        f"vy_{unit}_s",
        f"ax_{unit}_s2",
        f"ay_{unit}_s2",
        f"y_fit_{unit}",
        f"residual_{unit}",
    ]
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(header)
    for row in result.rows:
        values = row.model_dump()
        writer.writerow(["" if values[f] is None else _cell(values[f]) for f in _ROW_FIELDS])
    return buffer.getvalue().encode("utf-8")


def analysis_to_json(
    analysis: AnalysisRecord,
    video: VideoRecord,
    result: AnalysisResultOut | None,
    generated_at: datetime,
) -> bytes:
    """JSON com parâmetros usados, metadados do vídeo e resultado completo."""
    payload: dict[str, Any] = {
        "generated_at": generated_at.isoformat(),
        "analysis": {
            "id": analysis.id,
            "name": analysis.name,
            "created_at": analysis.created_at.isoformat(),
            "tracking": analysis.tracking.model_dump(mode="json"),
            "settings": analysis.settings.model_dump(mode="json"),
        },
        "video": {
            "name": video.display_name,
            "duration_s": video.metadata.duration_s,
            "fps": video.metadata.fps,
            "width": video.metadata.width,
            "height": video.metadata.height,
            "codec": video.metadata.codec,
            "variable_frame_rate": video.metadata.variable_frame_rate,
        },
        "result": result.model_dump(mode="json") if result else None,
    }
    return json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")


def _cell(value: object) -> str:
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, float):
        return repr(value)
    return str(value)
