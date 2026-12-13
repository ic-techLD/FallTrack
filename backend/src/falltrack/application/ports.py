"""Portas (interfaces) que a infraestrutura implementa.

Trocar disco local por armazenamento em nuvem, ou a fila em processo por
Redis/Celery, significa escrever outra implementação destes protocolos, sem
mexer nos casos de uso.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Protocol

import numpy as np
import numpy.typing as npt

from ..domain.geometry import Point2D, Rect
from .dto import AnalysisResultOut
from .jobs import JobKind, JobListener, JobPayload, JobStatus
from .models import AnalysisRecord, VideoMetadata, VideoRecord, VideoStatus
from .schemas import (
    AnalysisSettings,
    ColorDetectorConfig,
    DetectorConfig,
    TemplateDetectorConfig,
)

Image = npt.NDArray[np.uint8]


@dataclass(frozen=True, slots=True)
class Frame:
    """Quadro já recortado (ROI) e reduzido; ``offset``/``scale`` mapeiam para o original."""

    index: int
    t: float
    image: Image
    offset_x: int
    offset_y: int
    scale: float


@dataclass(frozen=True, slots=True)
class Detection:
    """Objeto encontrado, em coordenadas da imagem analisada."""

    x: float
    y: float
    area: float
    score: float


@dataclass(frozen=True, slots=True)
class DetectionPreview:
    """Pré-visualização da detecção em um quadro (coordenadas do quadro original)."""

    mask_png: bytes | None
    detection: Detection | None
    note: str | None


@dataclass(frozen=True, slots=True)
class ObjectSuggestion:
    """Configurações sugeridas a partir de um clique sobre o objeto."""

    color: ColorDetectorConfig
    template: TemplateDetectorConfig


@dataclass(frozen=True, slots=True)
class ReportData:
    """Dados para o relatório em PDF."""

    analysis_name: str
    video_name: str
    generated_at: datetime
    metadata: VideoMetadata
    settings: AnalysisSettings
    result: AnalysisResultOut


class BlobStorage(Protocol):
    """Armazenamento de arquivos por chave (ex.: ``videos/<id>/original.mp4``)."""

    def new_temp_path(self, suffix: str) -> Path:
        """Caminho novo e exclusivo na área temporária."""

    def put_file(self, key: str, source: Path) -> None:
        """Move um arquivo local para a chave."""

    def put_bytes(self, key: str, data: bytes) -> None:
        """Grava bytes na chave."""

    def get_bytes(self, key: str) -> bytes:
        """Lê os bytes da chave."""

    def local_path(self, key: str) -> Path:
        """Caminho local legível para a chave (em nuvem: cópia em cache)."""

    def exists(self, key: str) -> bool:
        """Indica se a chave existe."""

    def delete_prefix(self, prefix: str) -> None:
        """Apaga tudo sob o prefixo."""

    def purge_temp(self, older_than: timedelta) -> int:
        """Remove temporários antigos e devolve quantos foram apagados."""


class VideoProber(Protocol):
    """Leitura de metadados de vídeo (ffprobe)."""

    def probe(self, path: Path) -> VideoMetadata:
        """Lê e valida minimamente os metadados."""


class FrameReader(Protocol):
    """Leitura de quadros em streaming."""

    def read_at(self, path: Path, t_s: float) -> Image:
        """Lê o quadro completo mais próximo de ``t_s``."""

    def iterate(
        self,
        path: Path,
        start_s: float,
        end_s: float,
        stride: int,
        roi: Rect | None,
        downscale: float,
    ) -> Iterator[Frame]:
        """Percorre os quadros do intervalo sem carregar o vídeo na memória."""


class Detector(Protocol):
    """Detector de objeto plugável."""

    def prepare(self, image: Image, seed: Point2D | None) -> None:
        """Inicializa com o primeiro quadro (e o clique, se houver)."""

    def detect(self, image: Image) -> Detection | None:
        """Procura o objeto no quadro."""


class DetectorFactory(Protocol):
    """Cria detectores a partir da configuração."""

    def create(self, config: DetectorConfig, scale: float) -> Detector:
        """``scale`` é o fator de redução aplicado aos quadros."""


class DetectionPreviewer(Protocol):
    """Ferramentas de apoio à configuração do detector."""

    def preview(self, image: Image, config: DetectorConfig, roi: Rect | None) -> DetectionPreview:
        """Máscara e detecção em um quadro."""

    def suggest(self, image: Image, point: Point2D, radius: int) -> ObjectSuggestion:
        """Sugere faixa de cor e modelo a partir de um clique."""


class VideoRepository(Protocol):
    """Persistência dos vídeos."""

    def add(self, record: VideoRecord) -> None: ...
    def get(self, video_id: str) -> VideoRecord | None: ...
    def update(self, record: VideoRecord) -> None: ...
    def delete(self, video_id: str) -> None: ...
    def list_by_status(self, status: VideoStatus) -> list[VideoRecord]: ...
    def list_created_before(self, moment: datetime) -> list[VideoRecord]: ...


class AnalysisRepository(Protocol):
    """Persistência das análises."""

    def add(self, record: AnalysisRecord) -> None: ...
    def get(self, analysis_id: str) -> AnalysisRecord | None: ...
    def update(self, record: AnalysisRecord) -> None: ...
    def delete(self, analysis_id: str) -> None: ...
    def list_for_owner(self, owner_id: str) -> list[AnalysisRecord]: ...
    def count_for_video(self, video_id: str) -> int: ...
    def save_settings(
        self, analysis_id: str, settings: AnalysisSettings, updated_at: datetime
    ) -> None: ...
    def save_name(self, analysis_id: str, name: str, updated_at: datetime) -> None: ...
    def list_by_status(self, status: str) -> list[AnalysisRecord]: ...


class JobQueue(Protocol):
    """Fila de jobs em segundo plano."""

    def submit(self, kind: JobKind, payload: JobPayload, subject_id: str) -> JobStatus:
        """Enfileira um job. Levanta ``CapacityError`` se a fila estiver cheia."""

    def get(self, job_id: str) -> JobStatus | None:
        """Estado atual do job."""

    def cancel(self, job_id: str) -> bool:
        """Pede o cancelamento. Devolve falso se o job já terminou."""

    def add_listener(self, kind: JobKind, listener: JobListener) -> None:
        """Registra uma função chamada quando um job do tipo termina."""

    def purge_finished(self, older_than: timedelta) -> int:
        """Esquece jobs terminados há mais tempo que o limite."""

    def shutdown(self) -> None:
        """Encerra os trabalhadores."""


class ReportRenderer(Protocol):
    """Geração do relatório em PDF."""

    def render_pdf(self, report: ReportData) -> bytes:
        """Devolve o PDF pronto."""
