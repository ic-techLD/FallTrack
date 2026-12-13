"""Casos de uso dos vídeos: recebimento, preparação para o navegador e apoio à configuração."""

from __future__ import annotations

import logging
import uuid
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from ..domain.errors import (
    CapacityError,
    ConflictError,
    InvalidInputError,
    NotFoundError,
    UnsupportedMediaError,
)
from .file_signature import SIGNATURE_BYTES, STORED_EXTENSION, format_matches, sniff_container
from .jobs import JobKind, JobOutput, JobState, JobStatus
from .mapping import to_point, to_rect
from .models import ContainerFamily, VideoMetadata, VideoRecord, VideoStatus
from .ports import (
    AnalysisRepository,
    BlobStorage,
    DetectionPreview,
    DetectionPreviewer,
    FrameReader,
    JobQueue,
    ObjectSuggestion,
    VideoProber,
    VideoRepository,
)
from .schemas import DetectorConfig, PointIn, RectIn
from .text import sanitize_display_name
from .validation import validate_point, validate_time

logger = logging.getLogger(__name__)

VIDEO_PREFIX = "videos"
PLAYBACK_FILE = "playback.mp4"
DURATION_TOLERANCE_S = 0.5
BROWSER_CODECS: Mapping[ContainerFamily, frozenset[str]] = {
    ContainerFamily.MP4: frozenset({"h264"}),
    ContainerFamily.WEBM: frozenset({"vp8", "vp9", "av1"}),
    ContainerFamily.AVI: frozenset(),
}
BROWSER_PIXEL_FORMATS = frozenset({"yuv420p", "yuvj420p"})


def utc_now() -> datetime:
    """Relógio padrão (UTC)."""
    return datetime.now(UTC)


@dataclass(frozen=True, slots=True)
class VideoLimits:
    """Limites aceitos para um vídeo."""

    max_duration_s: float
    max_width: int
    max_height: int
    min_fps: float
    max_fps: float


@dataclass(frozen=True, slots=True)
class PlaybackFile:
    """Arquivo reproduzível no navegador."""

    path: Path
    media_type: str


class VideoService:
    """Recebe, valida, guarda e prepara vídeos."""

    def __init__(
        self,
        *,
        videos: VideoRepository,
        analyses: AnalysisRepository,
        storage: BlobStorage,
        prober: VideoProber,
        reader: FrameReader,
        previewer: DetectionPreviewer,
        jobs: JobQueue,
        limits: VideoLimits,
        job_settings: Mapping[str, Any],
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self._videos = videos
        self._analyses = analyses
        self._storage = storage
        self._prober = prober
        self._reader = reader
        self._previewer = previewer
        self._jobs = jobs
        self._limits = limits
        self._job_settings = dict(job_settings)
        self._clock = clock

    def ingest(self, staged: Path, raw_name: str | None, owner_id: str) -> VideoRecord:
        """Valida um upload já gravado na área temporária e o incorpora."""
        try:
            family = self._sniff(staged)
            metadata = self._prober.probe(staged)
            self._validate(family, metadata)
            video_id = uuid.uuid4().hex
            original_key = f"{VIDEO_PREFIX}/{video_id}/original.{STORED_EXTENSION[family]}"
            size = staged.stat().st_size
            self._storage.put_file(original_key, staged)
        finally:
            staged.unlink(missing_ok=True)

        playable = _is_browser_playable(family, metadata)
        record = VideoRecord(
            id=video_id,
            owner_id=owner_id,
            display_name=sanitize_display_name(raw_name),
            family=family,
            original_key=original_key,
            playback_key=original_key if playable else None,
            size_bytes=size,
            metadata=metadata,
            status=VideoStatus.READY if playable else VideoStatus.PREPARING,
            created_at=self._clock(),
        )
        self._videos.add(record)
        logger.info(
            "video_ingested",
            extra={"video_id": video_id, "size_bytes": size, "needs_transcode": not playable},
        )
        if not playable:
            self._start_transcode(record)
        return record

    def get(self, video_id: str, owner_id: str) -> VideoRecord:
        """Busca um vídeo do usuário."""
        record = self._videos.get(video_id)
        if record is None or record.owner_id != owner_id:
            raise NotFoundError("Vídeo não encontrado.")
        return record

    def playback(self, video_id: str, owner_id: str) -> PlaybackFile:
        """Arquivo que o navegador consegue reproduzir."""
        record = self.get(video_id, owner_id)
        if record.status is not VideoStatus.READY or record.playback_key is None:
            raise ConflictError("O vídeo ainda está sendo preparado para reprodução.")
        media_type = "video/webm" if record.playback_key.endswith(".webm") else "video/mp4"
        return PlaybackFile(self._storage.local_path(record.playback_key), media_type)

    def preview_detection(
        self, video_id: str, owner_id: str, t_s: float, config: DetectorConfig, roi: RectIn | None
    ) -> DetectionPreview:
        """Máscara e posição detectada no quadro do instante ``t_s``."""
        record = self.get(video_id, owner_id)
        validate_time(t_s, record.metadata)
        rect = to_rect(roi)
        if rect is not None and not rect.fits_inside(record.metadata.width, record.metadata.height):
            raise InvalidInputError("A região de interesse sai do quadro do vídeo.")
        image = self._reader.read_at(self._storage.local_path(record.original_key), t_s)
        return self._previewer.preview(image, config, rect)

    def suggest_object(
        self, video_id: str, owner_id: str, t_s: float, point: PointIn, radius: int
    ) -> ObjectSuggestion:
        """Sugere configuração de detecção a partir de um clique sobre o objeto."""
        record = self.get(video_id, owner_id)
        validate_time(t_s, record.metadata)
        validate_point(point, record.metadata, "O ponto escolhido")
        image = self._reader.read_at(self._storage.local_path(record.original_key), t_s)
        return self._previewer.suggest(image, to_point(point), radius)

    def delete_if_unused(self, video_id: str) -> None:
        """Apaga o vídeo quando nenhuma análise o usa mais."""
        record = self._videos.get(video_id)
        if record is not None and self._analyses.count_for_video(video_id) == 0:
            self._delete(record)

    def delete(self, video_id: str, owner_id: str) -> None:
        """Apaga um vídeo sem análises."""
        record = self.get(video_id, owner_id)
        if self._analyses.count_for_video(video_id) > 0:
            raise ConflictError("Este vídeo é usado por análises salvas. Apague-as primeiro.")
        self._delete(record)

    def on_transcode_finished(self, status: JobStatus, output: JobOutput | None) -> None:
        """Atualiza o vídeo quando a preparação termina."""
        record = self._videos.get(status.subject_id)
        if record is None:
            return
        if status.state is JobState.SUCCEEDED and output is not None:
            record.playback_key = str(output["playback_key"])
            record.status = VideoStatus.READY
            record.error = None
        else:
            record.status = VideoStatus.FAILED
            record.error = status.error or "A preparação do vídeo foi interrompida."
        self._videos.update(record)

    def resume_pending(self) -> None:
        """Reenfileira preparações perdidas (reinício do servidor ou fila cheia)."""
        for record in self._videos.list_by_status(VideoStatus.PREPARING):
            if record.job_id is None or self._jobs.get(record.job_id) is None:
                self._start_transcode(record)

    def purge_orphans(self, older_than: timedelta) -> int:
        """Apaga vídeos antigos que nunca viraram análise."""
        removed = 0
        for record in self._videos.list_created_before(self._clock() - older_than):
            if (
                record.status is not VideoStatus.PREPARING
                and self._analyses.count_for_video(record.id) == 0
            ):
                self._delete(record)
                removed += 1
        return removed

    def _start_transcode(self, record: VideoRecord) -> None:
        payload = {
            "settings": self._job_settings,
            "source_key": record.original_key,
            "target_key": f"{VIDEO_PREFIX}/{record.id}/{PLAYBACK_FILE}",
            "duration_s": record.metadata.duration_s,
        }
        try:
            status = self._jobs.submit(JobKind.TRANSCODE, payload, record.id)
        except CapacityError:
            logger.warning("transcode_deferred", extra={"video_id": record.id})
            record.job_id = None
        else:
            record.job_id = status.id
        self._videos.update(record)

    def _delete(self, record: VideoRecord) -> None:
        if record.job_id is not None:
            self._jobs.cancel(record.job_id)
        self._storage.delete_prefix(f"{VIDEO_PREFIX}/{record.id}")
        self._videos.delete(record.id)
        logger.info("video_deleted", extra={"video_id": record.id})

    @staticmethod
    def _sniff(path: Path) -> ContainerFamily:
        with path.open("rb") as handle:
            family = sniff_container(handle.read(SIGNATURE_BYTES))
        if family is None:
            raise UnsupportedMediaError(
                "O arquivo não é um vídeo aceito. Envie MP4, MOV, WebM ou AVI."
            )
        return family

    def _validate(self, family: ContainerFamily, metadata: VideoMetadata) -> None:
        limits = self._limits
        if not format_matches(family, metadata.container):
            raise UnsupportedMediaError("O conteúdo do arquivo não corresponde a um vídeo aceito.")
        if metadata.duration_s <= 0:
            raise UnsupportedMediaError("Não foi possível determinar a duração do vídeo.")
        if metadata.duration_s > limits.max_duration_s + DURATION_TOLERANCE_S:
            raise UnsupportedMediaError(
                f"O vídeo tem {metadata.duration_s:.0f} s. O limite é "
                f"{limits.max_duration_s:.0f} s; recorte o trecho da queda e envie de novo."
            )
        if metadata.width > limits.max_width or metadata.height > limits.max_height:
            raise UnsupportedMediaError(
                f"Resolução acima do limite ({limits.max_width} x {limits.max_height})."
            )
        if not limits.min_fps <= metadata.fps <= limits.max_fps:
            raise UnsupportedMediaError("Taxa de quadros fora da faixa aceita.")


def _is_browser_playable(family: ContainerFamily, metadata: VideoMetadata) -> bool:
    codec_ok = metadata.codec in BROWSER_CODECS[family]
    pixel_ok = family is ContainerFamily.WEBM or metadata.pixel_format in BROWSER_PIXEL_FORMATS
    return codec_ok and pixel_ok
