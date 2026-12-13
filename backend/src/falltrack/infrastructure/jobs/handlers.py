"""Funções executadas nos processos de trabalho.

Cada handler reconstrói as dependências a partir das configurações enviadas no
payload (o processo de trabalho não compartilha memória com a API).
"""

from __future__ import annotations

from collections.abc import Mapping

from ...application.jobs import JobHandler, JobKind, JobOutput, JobPayload, JobReporter
from ...application.mapping import to_rect
from ...application.schemas import TemplateDetectorConfig, TrackingConfig
from ...application.track_codec import encode_track
from ...application.tracking import track_frames
from ...config import Settings
from ...domain.geometry import Point2D
from ..detection.factory import OpenCvDetectorFactory
from ..storage.local_blob import LocalBlobStorage
from ..video.ffmpeg import FfmpegTranscoder
from ..video.opencv_reader import OpenCvFrameReader


def run_transcode(payload: JobPayload, reporter: JobReporter) -> JobOutput:
    """Converte o vídeo original em MP4/H.264 para o navegador."""
    settings = Settings.model_validate(payload["settings"])
    storage = LocalBlobStorage(settings.data_dir)
    source = storage.local_path(str(payload["source_key"]))
    staging = storage.new_temp_path(".mp4")
    transcoder = FfmpegTranscoder(
        settings.ffmpeg_path, settings.transcode_timeout_s, settings.worker_memory_limit_mb
    )
    try:
        transcoder.transcode(source, staging, float(payload["duration_s"]), reporter)
        storage.put_file(str(payload["target_key"]), staging)
    finally:
        staging.unlink(missing_ok=True)
    reporter.progress(1.0, "Vídeo pronto")
    return {"playback_key": str(payload["target_key"])}


def run_tracking(payload: JobPayload, reporter: JobReporter) -> JobOutput:
    """Rastreia o objeto no intervalo escolhido e grava as posições brutas."""
    settings = Settings.model_validate(payload["settings"])
    tracking = TrackingConfig.model_validate(payload["tracking"])
    storage = LocalBlobStorage(settings.data_dir)
    fps = float(payload["fps"])
    frames = OpenCvFrameReader().iterate(
        storage.local_path(str(payload["video_key"])),
        tracking.start_s,
        tracking.end_s,
        tracking.stride,
        to_rect(tracking.roi),
        tracking.downscale,
    )
    detector = OpenCvDetectorFactory().create(tracking.detector, tracking.downscale)
    seed = None
    if isinstance(tracking.detector, TemplateDetectorConfig):
        seed = Point2D(tracking.detector.seed.x, tracking.detector.seed.y)
    expected = max(1, int((tracking.end_s - tracking.start_s) * fps / tracking.stride))
    track = track_frames(
        frames,
        detector,
        seed,
        expected,
        fps / tracking.stride,
        int(payload["width"]),
        int(payload["height"]),
        reporter,
    )
    reporter.progress(0.995, "Gravando o resultado")
    storage.put_bytes(str(payload["track_key"]), encode_track(track))
    reporter.progress(1.0, "Rastreamento concluído")
    detected = sum(1 for s in track.samples if s.detected)
    return {"track_key": str(payload["track_key"]), "frames": len(track), "detected": detected}


JOB_HANDLERS: Mapping[JobKind, JobHandler] = {
    JobKind.TRANSCODE: run_transcode,
    JobKind.TRACKING: run_tracking,
}
