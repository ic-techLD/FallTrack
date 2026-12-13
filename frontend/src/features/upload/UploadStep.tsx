/* Etapa 1: envio do vídeo, validação no servidor e pré-visualização. */

import { useEffect, useRef, useState } from "react";

import { api, errorMessage } from "../../api/client";
import type { UploadHandle } from "../../api/client";
import type { Limits, Video } from "../../api/types";
import { Notice } from "../../components/Notice";
import { PlayerBar } from "../../components/PlayerBar";
import { VideoStage } from "../../components/VideoStage";
import { isTerminal, useJob } from "../../hooks/useJob";
import { formatBytes, formatClock, formatNumber } from "../../lib/format";
import { HistoryPanel } from "../history/HistoryPanel";

interface UploadStepProps {
  video: Video | null;
  onVideo: (video: Video | null) => void;
  onContinue: () => void;
  onOpenAnalysis: (analysisId: string) => void;
}

const ACCEPT = ".mp4,.mov,.webm,.avi,video/mp4,video/quicktime,video/webm,video/x-msvideo";

export function UploadStep({ video, onVideo, onContinue, onOpenAnalysis }: UploadStepProps) {
  const [limits, setLimits] = useState<Limits | null>(null);
  const [progress, setProgress] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);
  const upload = useRef<UploadHandle | null>(null);
  const inputRef = useRef<HTMLInputElement | null>(null);
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const preparing = video?.status === "preparing" ? video.job_id : null;
  const { job } = useJob(preparing);

  useEffect(() => {
    api.limits().then(setLimits, () => setLimits(null));
    return () => upload.current?.abort();
  }, []);

  useEffect(() => {
    if (video && isTerminal(job)) {
      api.getVideo(video.id).then(onVideo, (err: unknown) => setError(errorMessage(err)));
    }
  }, [job, video, onVideo]);

  const send = async (file: File) => {
    setError(null);
    if (limits && file.size > limits.max_upload_mb * 1024 * 1024) {
      setError(`O arquivo passa do limite de ${limits.max_upload_mb} MB.`);
      return;
    }
    onVideo(null);
    setProgress(0);
    upload.current = api.uploadVideo(file, setProgress);
    try {
      onVideo(await upload.current.promise);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setProgress(null);
      upload.current = null;
    }
  };

  const meta = video?.metadata;

  return (
    <div className="grid-2">
      <div className="stack">
        <div>
          <h1 className="section-title">Vídeo da queda</h1>
          <p className="lead">
            Envie um vídeo de até {limits ? formatNumber(limits.max_video_seconds / 60, 0) : "5"}{" "}
            minutos (MP4, MOV, WebM ou AVI). Ele é validado no servidor antes de qualquer
            processamento e fica apenas neste computador.
          </p>
        </div>

        {progress !== null ? (
          <div className="panel stack" aria-live="polite">
            <div className="row row--spread">
              <span>Enviando vídeo</span>
              <span className="mono">{formatNumber(progress * 100, 0)} %</span>
            </div>
            <div
              className="progress"
              role="progressbar"
              aria-valuenow={Math.round(progress * 100)}
              aria-valuemin={0}
              aria-valuemax={100}
            >
              <div className="progress__bar" style={{ width: `${progress * 100}%` }} />
            </div>
            <div className="row">
              <button type="button" className="button" onClick={() => upload.current?.abort()}>
                Cancelar envio
              </button>
            </div>
          </div>
        ) : (
          <label
            className="dropzone"
            data-active={dragging}
            onDragOver={(event) => {
              event.preventDefault();
              setDragging(true);
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={(event) => {
              event.preventDefault();
              setDragging(false);
              const file = event.dataTransfer.files[0];
              if (file) void send(file);
            }}
          >
            <span className="dropzone__title">Arraste o vídeo aqui ou clique para escolher</span>
            <span className="muted">
              Limite de {limits ? `${limits.max_upload_mb} MB` : "tamanho configurado"} por arquivo
            </span>
            <input
              ref={inputRef}
              type="file"
              accept={ACCEPT}
              className="sr-only"
              onChange={(event) => {
                const file = event.currentTarget.files?.[0];
                if (file) void send(file);
                event.currentTarget.value = "";
              }}
            />
          </label>
        )}

        {error ? (
          <Notice tone="error" title="O vídeo não foi aceito">
            {error}
          </Notice>
        ) : null}

        {video?.status === "preparing" ? (
          <div className="panel stack" aria-live="polite">
            <span>Preparando o vídeo para reprodução no navegador</span>
            <div className="progress">
              <div className="progress__bar" style={{ width: `${(job?.progress ?? 0) * 100}%` }} />
            </div>
            <span className="muted">
              O formato original não é reproduzível em todos os navegadores; uma cópia em H.264 está
              sendo gerada. A análise usa sempre o arquivo original.
            </span>
          </div>
        ) : null}

        {video?.status === "failed" ? (
          <Notice tone="error" title="Não foi possível preparar o vídeo">
            {video.error ?? "Tente enviar outro arquivo."}
          </Notice>
        ) : null}

        {video?.status === "ready" && meta ? (
          <div className="stack">
            <VideoStage
              src={video.stream_url}
              width={meta.width}
              height={meta.height}
              label={`Pré-visualização de ${video.display_name}`}
              videoRef={videoRef}
              maxHeightVh={55}
              onError={() => setError("O navegador não conseguiu reproduzir este vídeo.")}
            />
            <PlayerBar videoRef={videoRef} duration={meta.duration_s} fps={meta.fps} />
            <div className="panel">
              <h2 className="panel__title">{video.display_name}</h2>
              <div className="fields mono">
                <span>{formatClock(meta.duration_s)}</span>
                <span>
                  {meta.width} x {meta.height} px
                </span>
                <span>{formatNumber(meta.fps, 2)} FPS</span>
                <span>{meta.codec.toUpperCase()}</span>
                <span>{formatBytes(video.size_bytes)}</span>
              </div>
              {meta.variable_frame_rate ? (
                <p className="field__hint" style={{ marginTop: 8 }}>
                  Taxa de quadros variável detectada: os tempos usados vêm dos carimbos de tempo de
                  cada quadro.
                </p>
              ) : null}
            </div>
            <div className="row">
              <button type="button" className="button button--primary" onClick={onContinue}>
                Configurar análise
              </button>
            </div>
          </div>
        ) : null}
      </div>

      <HistoryPanel onOpen={onOpenAnalysis} />
    </div>
  );
}
