"""Contratos de entrada e saida da API interna.

Validar aqui significa que os modulos de fisica e visao computacional recebem
sempre dados no formato esperado, e as mensagens de erro chegam prontas para
a interface.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class PointIn(BaseModel):
    x: float
    y: float
    t: Optional[float] = None
    frame: Optional[int] = None
    source: str = "manual"


class ScaleIn(BaseModel):
    reference_pixels: float = Field(gt=0)
    reference_meters: float = Field(gt=0)


class ObjectIn(BaseModel):
    name: Optional[str] = "Objeto"
    mass: Optional[float] = None
    width: Optional[float] = None
    height: Optional[float] = None
    depth: Optional[float] = None
    shape: Optional[str] = "irregular"
    material: Optional[str] = None
    density: Optional[float] = None
    initial_velocity: Optional[float] = None
    initial_height: Optional[float] = None
    initial_angle: Optional[float] = None
    notes: Optional[str] = ""


class SettingsIn(BaseModel):
    gravity: float = 9.81
    use_drag: bool = False
    air_density: float = 1.225
    smooth_points: bool = True
    calibrate_scale_by_gravity: bool = True


class AnalysisRequest(BaseModel):
    points: List[PointIn] = Field(default_factory=list)
    scale: Optional[ScaleIn] = None
    fps: Optional[float] = None
    image_height: Optional[int] = None
    object: ObjectIn = Field(default_factory=ObjectIn)
    settings: SettingsIn = Field(default_factory=SettingsIn)
    media: Dict[str, Any] = Field(default_factory=dict)


class TrackRequest(BaseModel):
    media_id: str
    x: float
    y: float
    w: float = Field(gt=0)
    h: float = Field(gt=0)
    start_frame: int = 0
    end_frame: Optional[int] = None
    step: int = Field(default=1, ge=1, le=10)


class SaveAnalysisRequest(BaseModel):
    title: Optional[str] = None
    media: Dict[str, Any] = Field(default_factory=dict)
    points: List[PointIn] = Field(default_factory=list)
    scale: Optional[ScaleIn] = None
    object: ObjectIn = Field(default_factory=ObjectIn)
    settings: SettingsIn = Field(default_factory=SettingsIn)
    result: Dict[str, Any] = Field(default_factory=dict)


class ChartRequest(BaseModel):
    chart: Dict[str, Any]


class ErrorOut(BaseModel):
    ok: bool = False
    error: str
    hint: Optional[str] = None
