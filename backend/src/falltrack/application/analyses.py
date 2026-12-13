"""Casos de uso das análises: criar, rastrear, recalcular, exportar e gerenciar o histórico."""

from __future__ import annotations

import logging
import uuid
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal

from ..domain.analysis import run_analysis
from ..domain.errors import CapacityError, ConflictError, DomainError, NotFoundError
from .dto import AnalysisResultOut, result_to_dto
from .exports import analysis_to_json, result_to_csv
from .jobs import JobKind, JobOutput, JobState, JobStatus
from .mapping import build_calibration, build_edits, build_options
from .models import AnalysisRecord, AnalysisStatus, VideoRecord, VideoStatus
from .ports import AnalysisRepository, BlobStorage, JobQueue, ReportData, ReportRenderer
from .schemas import AnalysisSettings, EditsConfig, TrackingConfig
from .text import clean_analysis_name
from .track_codec import decode_track
from .validation import validate_settings, validate_tracking
from .videos import VideoService, utc_now

logger = logging.getLogger(__name__)

ANALYSIS_PREFIX = "analyses"
TRACK_FILE = "track.json"
INTERRUPTED_MESSAGE = "O processamento foi interrompido. Processe o vídeo novamente."
ExportFormat = Literal["csv", "json", "pdf"]


@dataclass(frozen=True, slots=True)
class ExportFile:
    """Arquivo exportado."""

    content: bytes
    media_type: str
    filename: str


@dataclass(frozen=True, slots=True)
class AnalysisView:
    """Análise com o resultado calculado (ou o motivo de não haver resultado)."""

    record: AnalysisRecord
    video: VideoRecord
    result: AnalysisResultOut | None
    result_error: str | None


class AnalysisService:
    """Orquestra análises sobre vídeos já recebidos."""

    def __init__(
        self,
        *,
        analyses: AnalysisRepository,
        videos: VideoService,
        storage: BlobStorage,
        jobs: JobQueue,
        renderer: ReportRenderer,
        job_settings: Mapping[str, Any],
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self._analyses = analyses
        self._videos = videos
        self._storage = storage
        self._jobs = jobs
        self._renderer = renderer
        self._job_settings = dict(job_settings)
        self._clock = clock

    def create(
        self,
        video_id: str,
        owner_id: str,
        name: str,
        tracking: TrackingConfig,
        settings: AnalysisSettings | None,
    ) -> AnalysisRecord:
        """Cria a análise e inicia o rastreamento em segundo plano."""
        video = self._videos.get(video_id, owner_id)
        if video.status is not VideoStatus.READY:
            raise ConflictError("O vídeo ainda não está pronto para análise.")
        validate_tracking(tracking, video.metadata)
        settings = settings or AnalysisSettings()
        validate_settings(settings, video.metadata)
        now = self._clock()
        record = AnalysisRecord(
            id=uuid.uuid4().hex,
            owner_id=owner_id,
            video_id=video.id,
            name=clean_analysis_name(name),
            status=AnalysisStatus.TRACKING,
            tracking=tracking,
            settings=settings,
            created_at=now,
            updated_at=now,
        )
        self._analyses.add(record)
        try:
            self._start_tracking(record, video)
        except CapacityError:
            self._analyses.delete(record.id)
            raise
        return record

    def retrack(self, analysis_id: str, owner_id: str, tracking: TrackingConfig) -> AnalysisRecord:
        """Processa o vídeo de novo com outra configuração de rastreamento."""
        record = self.get(analysis_id, owner_id)
        if record.status is AnalysisStatus.TRACKING:
            raise ConflictError("Esta análise já está em processamento.")
        video = self._videos.get(record.video_id, owner_id)
        validate_tracking(tracking, video.metadata)
        record.tracking = tracking
        record.settings = record.settings.model_copy(
            update={"edits": EditsConfig(), "window": None}
        )
        record.status = AnalysisStatus.TRACKING
        record.error = None
        record.updated_at = self._clock()
        self._start_tracking(record, video)
        return record

    def get(self, analysis_id: str, owner_id: str) -> AnalysisRecord:
        """Busca uma análise do usuário."""
        record = self._analyses.get(analysis_id)
        if record is None or record.owner_id != owner_id:
            raise NotFoundError("Análise não encontrada.")
        return record

    def video_of(self, record: AnalysisRecord) -> VideoRecord:
        """Vídeo associado à análise."""
        return self._videos.get(record.video_id, record.owner_id)

    def list(self, owner_id: str) -> list[tuple[AnalysisRecord, VideoRecord | None]]:
        """Histórico do usuário, mais recentes primeiro."""
        items: list[tuple[AnalysisRecord, VideoRecord | None]] = []
        for record in self._analyses.list_for_owner(owner_id):
            try:
                video: VideoRecord | None = self.video_of(record)
            except NotFoundError:
                video = None
            items.append((record, video))
        return items

    def rename(self, analysis_id: str, owner_id: str, name: str) -> AnalysisRecord:
        """Renomeia a análise."""
        record = self.get(analysis_id, owner_id)
        record.name = clean_analysis_name(name)
        record.updated_at = self._clock()
        self._analyses.save_name(record.id, record.name, record.updated_at)
        return record

    def delete(self, analysis_id: str, owner_id: str) -> None:
        """Apaga a análise, seus arquivos e o vídeo se ele ficar sem uso."""
        record = self.get(analysis_id, owner_id)
        if record.job_id is not None and record.status is AnalysisStatus.TRACKING:
            self._jobs.cancel(record.job_id)
        self._storage.delete_prefix(f"{ANALYSIS_PREFIX}/{record.id}")
        self._analyses.delete(record.id)
        self._videos.delete_if_unused(record.video_id)
        logger.info("analysis_deleted", extra={"analysis_id": record.id})

    def view(self, analysis_id: str, owner_id: str) -> AnalysisView:
        """Análise com o resultado calculado a partir das configurações salvas."""
        record = self.get(analysis_id, owner_id)
        video = self.video_of(record)
        result, error = self._safe_compute(record, record.settings)
        return AnalysisView(record=record, video=video, result=result, result_error=error)

    def update_settings(
        self, analysis_id: str, owner_id: str, settings: AnalysisSettings
    ) -> AnalysisView:
        """Recalcula com novas configurações e as salva (sem reprocessar o vídeo)."""
        record = self.get(analysis_id, owner_id)
        video = self.video_of(record)
        validate_settings(settings, video.metadata)
        result = self._compute(record, settings) if record.status is AnalysisStatus.READY else None
        record.settings = settings
        record.updated_at = self._clock()
        self._analyses.save_settings(record.id, settings, record.updated_at)
        return AnalysisView(record=record, video=video, result=result, result_error=None)

    def export(self, analysis_id: str, owner_id: str, fmt: ExportFormat) -> ExportFile:
        """Exporta o resultado em CSV, JSON ou PDF."""
        view = self.view(analysis_id, owner_id)
        stem = f"falltrack-{view.record.id[:8]}"
        if fmt == "json":
            content = analysis_to_json(view.record, view.video, view.result, self._clock())
            return ExportFile(content, "application/json", f"{stem}.json")
        if view.result is None:
            raise ConflictError(view.result_error or "A análise ainda não tem resultado.")
        if fmt == "csv":
            return ExportFile(result_to_csv(view.result), "text/csv; charset=utf-8", f"{stem}.csv")
        report = ReportData(
            analysis_name=view.record.name,
            video_name=view.video.display_name,
            generated_at=self._clock(),
            metadata=view.video.metadata,
            settings=view.record.settings,
            result=view.result,
        )
        return ExportFile(self._renderer.render_pdf(report), "application/pdf", f"{stem}.pdf")

    def on_tracking_finished(self, status: JobStatus, output: JobOutput | None) -> None:
        """Atualiza a análise quando o rastreamento termina."""
        record = self._analyses.get(status.subject_id)
        if record is None or record.job_id != status.id:
            return
        if status.state is JobState.SUCCEEDED and output is not None:
            record.track_key = str(output["track_key"])
            record.status = AnalysisStatus.READY
            record.error = None
        elif status.state is JobState.CANCELLED:
            record.status = AnalysisStatus.CANCELLED
            record.error = "Processamento cancelado."
        else:
            record.status = AnalysisStatus.FAILED
            record.error = status.error or "O processamento falhou."
        record.updated_at = self._clock()
        self._analyses.update(record)

    def fail_interrupted(self) -> None:
        """Marca como falhas as análises cujo job se perdeu (servidor reiniciado)."""
        for record in self._analyses.list_by_status(AnalysisStatus.TRACKING.value):
            if record.job_id is None or self._jobs.get(record.job_id) is None:
                record.status = AnalysisStatus.FAILED
                record.error = INTERRUPTED_MESSAGE
                record.updated_at = self._clock()
                self._analyses.update(record)

    def _start_tracking(self, record: AnalysisRecord, video: VideoRecord) -> None:
        payload = {
            "settings": self._job_settings,
            "video_key": video.original_key,
            "track_key": f"{ANALYSIS_PREFIX}/{record.id}/{TRACK_FILE}",
            "tracking": record.tracking.model_dump(mode="json"),
            "fps": video.metadata.fps,
            "width": video.metadata.width,
            "height": video.metadata.height,
        }
        status = self._jobs.submit(JobKind.TRACKING, payload, record.id)
        record.job_id = status.id
        self._analyses.update(record)

    def _compute(self, record: AnalysisRecord, settings: AnalysisSettings) -> AnalysisResultOut:
        if record.track_key is None:
            raise ConflictError("A análise ainda não tem rastreamento.")
        track = decode_track(self._storage.get_bytes(record.track_key))
        result = run_analysis(
            track,
            build_calibration(settings.calibration, track),
            build_edits(settings.edits),
            build_options(settings),
        )
        return result_to_dto(result)

    def _safe_compute(
        self, record: AnalysisRecord, settings: AnalysisSettings
    ) -> tuple[AnalysisResultOut | None, str | None]:
        if record.status is not AnalysisStatus.READY:
            return None, record.error
        try:
            return self._compute(record, settings), None
        except DomainError as exc:
            return None, exc.message
