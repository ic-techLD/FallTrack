"""Conversão para H.264/MP4, reproduzível em qualquer navegador."""

from __future__ import annotations

import subprocess
import threading
import time
from pathlib import Path

from ...application.jobs import JobReporter
from ...domain.errors import DomainError, JobTimeoutError, UnsupportedMediaError
from ..security.subprocess_runner import log_tool_failure, start_tool

MICROSECONDS = 1_000_000
WATCH_INTERVAL_S = 0.5
JOIN_TIMEOUT_S = 5.0
MAX_PROGRESS = 0.99


class FfmpegTranscoder:
    """Gera a cópia de reprodução preservando os instantes de cada quadro."""

    def __init__(self, executable: str, timeout_s: float, memory_limit_mb: int | None) -> None:
        self._executable = executable
        self._timeout_s = timeout_s
        self._memory_limit_mb = memory_limit_mb

    def transcode(
        self, source: Path, target: Path, duration_s: float, reporter: JobReporter
    ) -> None:
        """Converte ``source`` em ``target`` relatando progresso e respeitando o cancelamento."""
        args = [
            self._executable,
            "-nostdin",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(source),
            "-map",
            "0:v:0",
            "-an",
            "-vf",
            "scale=trunc(iw/2)*2:trunc(ih/2)*2",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "20",
            "-pix_fmt",
            "yuv420p",
            "-fps_mode",
            "passthrough",
            "-movflags",
            "+faststart",
            "-f",
            "mp4",
            "-progress",
            "pipe:1",
            "-nostats",
            str(target),
        ]
        process = start_tool(args, self._memory_limit_mb)
        stop_reasons: list[DomainError] = []
        done = threading.Event()
        watcher = threading.Thread(
            target=self._watch, args=(process, reporter, stop_reasons, done), daemon=True
        )
        watcher.start()
        try:
            self._follow_progress(process, duration_s, reporter)
            process.wait()
        finally:
            done.set()
            watcher.join(timeout=JOIN_TIMEOUT_S)
        if stop_reasons:
            raise stop_reasons[0]
        if process.returncode != 0:
            stderr = process.stderr.read() if process.stderr is not None else ""
            log_tool_failure("ffmpeg", process.returncode, stderr)
            raise UnsupportedMediaError("Não foi possível converter o vídeo para reprodução.")

    @staticmethod
    def _follow_progress(
        process: subprocess.Popen[str], duration_s: float, reporter: JobReporter
    ) -> None:
        if process.stdout is None:
            return
        for line in process.stdout:
            key, _, value = line.strip().partition("=")
            if key == "out_time_us" and value.isdigit() and duration_s > 0:
                fraction = int(value) / MICROSECONDS / duration_s
                reporter.progress(min(fraction, MAX_PROGRESS), "Preparando o vídeo para reprodução")

    def _watch(
        self,
        process: subprocess.Popen[str],
        reporter: JobReporter,
        stop_reasons: list[DomainError],
        done: threading.Event,
    ) -> None:
        """Encerra o ffmpeg em caso de cancelamento ou tempo excedido."""
        deadline = time.monotonic() + self._timeout_s
        while not done.wait(WATCH_INTERVAL_S):
            try:
                reporter.check()
                if time.monotonic() > deadline:
                    raise JobTimeoutError("A conversão do vídeo excedeu o tempo limite.")
            except DomainError as exc:
                stop_reasons.append(exc)
                process.kill()
                return
