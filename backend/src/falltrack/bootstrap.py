"""Raiz de composição: liga as implementações concretas às portas da aplicação.

É o único lugar que conhece todas as camadas. Trocar uma implementação (por
exemplo, armazenamento em nuvem) é uma mudança só aqui.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import timedelta

from .application.analyses import AnalysisService
from .application.jobs import JobKind
from .application.ports import BlobStorage, JobQueue
from .application.videos import VideoLimits, VideoService
from .config import Settings
from .infrastructure.detection.preview import OpenCvDetectionPreviewer
from .infrastructure.export.pdf_report import MatplotlibReportRenderer
from .infrastructure.jobs.handlers import JOB_HANDLERS
from .infrastructure.jobs.process_pool import ProcessPoolJobQueue
from .infrastructure.storage.local_blob import LocalBlobStorage
from .infrastructure.storage.sqlite import (
    SqliteAnalysisRepository,
    SqliteDatabase,
    SqliteVideoRepository,
)
from .infrastructure.video.ffprobe import FfprobeProber
from .infrastructure.video.opencv_reader import OpenCvFrameReader

logger = logging.getLogger(__name__)


@dataclass
class Container:
    """Dependências compartilhadas pela aplicação web."""

    settings: Settings
    storage: BlobStorage
    jobs: JobQueue
    videos: VideoService
    analyses: AnalysisService

    def recover(self) -> None:
        """Ajusta o estado deixado por um encerramento anterior."""
        self.analyses.fail_interrupted()
        self.videos.resume_pending()

    def cleanup(self) -> None:
        """Limpeza periódica de temporários, jobs antigos e vídeos sem uso."""
        settings = self.settings
        temp = self.storage.purge_temp(timedelta(hours=settings.temp_file_ttl_hours))
        jobs = self.jobs.purge_finished(timedelta(hours=settings.finished_job_ttl_hours))
        videos = self.videos.purge_orphans(timedelta(hours=settings.orphan_video_ttl_hours))
        self.videos.resume_pending()
        logger.info("cleanup_done", extra={"temp_files": temp, "jobs": jobs, "videos": videos})

    def shutdown(self) -> None:
        """Encerra os processos de trabalho."""
        self.jobs.shutdown()


def build_container(settings: Settings) -> Container:
    """Monta o grafo de dependências."""
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    job_settings = settings.model_dump(mode="json")
    storage = LocalBlobStorage(settings.data_dir)
    database = SqliteDatabase(settings.database_path)
    video_repository = SqliteVideoRepository(database)
    analysis_repository = SqliteAnalysisRepository(database)
    jobs = ProcessPoolJobQueue(
        JOB_HANDLERS,
        max_workers=settings.max_concurrent_jobs,
        max_pending=settings.max_pending_jobs,
        timeout_s=settings.job_timeout_s,
        memory_limit_mb=settings.worker_memory_limit_mb,
        log_level=settings.log_level,
        log_json=settings.log_json,
    )
    videos = VideoService(
        videos=video_repository,
        analyses=analysis_repository,
        storage=storage,
        prober=FfprobeProber(settings.ffprobe_path, settings.ffprobe_timeout_s),
        reader=OpenCvFrameReader(),
        previewer=OpenCvDetectionPreviewer(),
        jobs=jobs,
        limits=VideoLimits(
            max_duration_s=settings.max_video_seconds,
            max_width=settings.max_video_width,
            max_height=settings.max_video_height,
            min_fps=settings.min_video_fps,
            max_fps=settings.max_video_fps,
        ),
        job_settings=job_settings,
    )
    analyses = AnalysisService(
        analyses=analysis_repository,
        videos=videos,
        storage=storage,
        jobs=jobs,
        renderer=MatplotlibReportRenderer(),
        job_settings=job_settings,
    )
    jobs.add_listener(JobKind.TRANSCODE, videos.on_transcode_finished)
    jobs.add_listener(JobKind.TRACKING, analyses.on_tracking_finished)
    return Container(
        settings=settings, storage=storage, jobs=jobs, videos=videos, analyses=analyses
    )
