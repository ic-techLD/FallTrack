/* Etapa 2: intervalo, região de interesse, objeto, calibração e amostragem. */

import { useEffect, useMemo, useRef, useState } from "react";

import { api, errorMessage } from "../../api/client";
import { DEFAULT_COLOR_DETECTOR, DEFAULT_SETTINGS } from "../../api/defaults";
import type {
  Analysis,
  CalibrationConfig,
  DetectionPreview,
  DetectorConfig,
  Point,
  Rect,
  TrackingConfig,
  Video,
} from "../../api/types";
import { NumberField, SelectField, TextField } from "../../components/Field";
import { Notice } from "../../components/Notice";
import { PlayerBar } from "../../components/PlayerBar";
import { drawCross, drawMarker } from "../../components/draw";
import type { StageDraw } from "../../components/draw";
import { VideoStage } from "../../components/VideoStage";
import { useCalibrationTool } from "../../hooks/useCalibrationTool";
import { formatClock, formatNumber } from "../../lib/format";
import { rectFromPoints, roundPoint } from "../../lib/geometry";
import { CalibrationPanel } from "./CalibrationPanel";
import { DetectorPanel } from "./DetectorPanel";
import { OVERLAY, drawCalibration } from "./overlay";

interface SetupStepProps {
  video: Video;
  analysis: Analysis | null;
  onStarted: (analysis: Analysis) => void;
}

type ObjectTool = "roi" | "pick";
const MIN_ROI = 8;
const PICK_RADIUS = 8;
const DOWNSCALE_OPTIONS = ["1", "0.75", "0.5", "0.35", "0.25"] as const;

function baseName(name: string): string {
  return name.replace(/\.[^.]+$/, "") || "Análise";
}

export function SetupStep({ video, analysis, onStarted }: SetupStepProps) {
  const meta = video.metadata;
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const initial = analysis?.tracking;

  const [name, setName] = useState(analysis?.name ?? baseName(video.display_name));
  const [startS, setStartS] = useState(initial?.start_s ?? 0);
  const [endS, setEndS] = useState(initial?.end_s ?? meta.duration_s);
  const [roi, setRoi] = useState<Rect | null>(initial?.roi ?? null);
  const [detector, setDetector] = useState<DetectorConfig>(
    initial?.detector ?? DEFAULT_COLOR_DETECTOR,
  );
  const [seedChosen, setSeedChosen] = useState(initial?.detector.kind === "template");
  const [stride, setStride] = useState(initial?.stride ?? 1);
  const [downscale, setDownscale] = useState(initial?.downscale ?? (meta.width > 1920 ? 0.5 : 1));
  const [calibration, setCalibration] = useState<CalibrationConfig>(
    analysis?.settings.calibration ?? DEFAULT_SETTINGS.calibration,
  );
  const [objectTool, setObjectTool] = useState<ObjectTool | null>(null);
  const [drag, setDrag] = useState<{ from: Point; to: Point } | null>(null);
  const [preview, setPreview] = useState<DetectionPreview | null>(null);
  const [maskImage, setMaskImage] = useState<HTMLImageElement | null>(null);
  const [previewing, setPreviewing] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const calibrationTool = useCalibrationTool(calibration, setCalibration);

  useEffect(() => {
    if (!preview?.mask_png) {
      setMaskImage(null);
      return;
    }
    const image = new Image();
    image.onload = () => setMaskImage(image);
    image.src = `data:image/png;base64,${preview.mask_png}`;
  }, [preview]);

  const currentTime = () => videoRef.current?.currentTime ?? 0;

  const activate = (tool: ObjectTool | null) => {
    calibrationTool.setTool(null);
    setObjectTool(tool);
  };

  const runPreview = async (config: DetectorConfig = detector) => {
    setPreviewing(true);
    setError(null);
    try {
      setPreview(await api.previewDetection(video.id, currentTime(), config, roi));
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setPreviewing(false);
    }
  };

  const pickObject = async (p: Point) => {
    setObjectTool(null);
    const t = currentTime();
    try {
      const suggestion = await api.suggestObject(video.id, t, roundPoint(p), PICK_RADIUS);
      if (detector.kind === "template") {
        setDetector(suggestion.template);
        setSeedChosen(true);
        setStartS(Math.min(t, endS - 1 / meta.fps));
        setPreview(null);
      } else {
        setDetector(suggestion.color);
        await runPreview(suggestion.color);
      }
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  const onPointerDown = (p: Point) => {
    if (calibrationTool.handleClick(p)) return;
    if (objectTool === "roi") setDrag({ from: p, to: p });
    else if (objectTool === "pick") void pickObject(p);
  };

  const onPointerUp = (p: Point) => {
    if (objectTool !== "roi" || !drag) return;
    const rect = rectFromPoints(drag.from, p, meta.width, meta.height);
    setDrag(null);
    setObjectTool(null);
    if (rect.width >= MIN_ROI && rect.height >= MIN_ROI) {
      setRoi(rect);
      setPreview(null);
    }
  };

  const draw = (stage: StageDraw) => {
    const { ctx } = stage;
    const shownRoi = drag ? rectFromPoints(drag.from, drag.to, meta.width, meta.height) : roi;
    if (maskImage) {
      const end = stage.toCanvas({ x: meta.width, y: meta.height });
      ctx.drawImage(maskImage, 0, 0, end.x, end.y);
    }
    if (shownRoi) {
      const a = stage.toCanvas({ x: shownRoi.x, y: shownRoi.y });
      const b = stage.toCanvas({ x: shownRoi.x + shownRoi.width, y: shownRoi.y + shownRoi.height });
      const full = stage.toCanvas({ x: meta.width, y: meta.height });
      ctx.save();
      ctx.fillStyle = "rgba(0, 0, 0, 0.45)";
      ctx.beginPath();
      ctx.rect(0, 0, full.x, full.y);
      ctx.rect(a.x, a.y, b.x - a.x, b.y - a.y);
      ctx.fill("evenodd");
      ctx.setLineDash([6, 4]);
      ctx.strokeStyle = OVERLAY.object;
      ctx.lineWidth = 1.5;
      ctx.strokeRect(a.x, a.y, b.x - a.x, b.y - a.y);
      ctx.restore();
    }
    if (detector.kind === "template" && seedChosen) {
      drawCross(stage, detector.seed, OVERLAY.object, 10);
    }
    if (preview?.detection) drawMarker(stage, preview.detection, OVERLAY.object, 9);
    drawCalibration(stage, calibration, calibrationTool.pending);
  };

  const expectedFrames = Math.max(0, Math.floor(((endS - startS) * meta.fps) / stride));
  const validation = useMemo(() => {
    if (endS <= startS) return "O fim do intervalo deve ser maior que o início.";
    if (endS > meta.duration_s + 1 / meta.fps) return "O fim passa da duração do vídeo.";
    if (expectedFrames < 4) return "O intervalo é curto demais para a amostragem escolhida.";
    if (detector.kind === "template" && !seedChosen) {
      return "Clique sobre o objeto para criar o modelo de rastreamento.";
    }
    if (!name.trim()) return "Informe um nome para a análise.";
    return null;
  }, [endS, startS, meta, expectedFrames, detector.kind, seedChosen, name]);

  const start = async () => {
    if (validation) return;
    setSubmitting(true);
    setError(null);
    const tracking: TrackingConfig = {
      start_s: startS,
      end_s: Math.min(endS, meta.duration_s),
      roi,
      stride,
      downscale,
      detector,
    };
    try {
      if (analysis) {
        const restarted = await api.retrack(analysis.id, tracking);
        await api.saveSettings(analysis.id, {
          ...restarted.settings,
          calibration,
        });
        if (restarted.name !== name.trim()) await api.renameAnalysis(analysis.id, name.trim());
        onStarted({ ...restarted, settings: { ...restarted.settings, calibration } });
      } else {
        onStarted(
          await api.createAnalysis(video.id, name.trim(), tracking, {
            ...DEFAULT_SETTINGS,
            calibration,
          }),
        );
      }
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  const activeCursor = objectTool || calibrationTool.tool ? "crosshair" : "default";

  return (
    <div className="grid-setup">
      <div className="stack">
        <div>
          <h1 className="section-title">Calibração e objeto</h1>
          <p className="lead">
            Navegue até o início da queda, desenhe a região de interesse, escolha o objeto e marque
            a referência de escala. Tudo pode ser ajustado de novo depois, exceto o que exige
            reprocessar o vídeo (intervalo, região, detector e amostragem).
          </p>
        </div>
        <div className="toolbar" role="toolbar" aria-label="Ferramentas sobre o vídeo">
          <button
            type="button"
            className="button button--small"
            aria-pressed={objectTool === "roi"}
            onClick={() => activate(objectTool === "roi" ? null : "roi")}
          >
            {objectTool === "roi" ? "Arraste sobre o vídeo" : "Desenhar região de interesse"}
          </button>
          {roi ? (
            <button
              type="button"
              className="button button--small button--ghost"
              onClick={() => {
                setRoi(null);
                setPreview(null);
              }}
            >
              Remover região
            </button>
          ) : null}
          {preview ? (
            <button
              type="button"
              className="button button--small button--ghost"
              onClick={() => setPreview(null)}
            >
              Ocultar máscara
            </button>
          ) : null}
        </div>
        <VideoStage
          src={video.stream_url}
          width={meta.width}
          height={meta.height}
          label={`Vídeo ${video.display_name}`}
          videoRef={videoRef}
          draw={draw}
          cursor={activeCursor}
          onPointerDown={onPointerDown}
          onPointerMove={(p) => drag && setDrag({ ...drag, to: p })}
          onPointerUp={onPointerUp}
        />
        <PlayerBar videoRef={videoRef} duration={meta.duration_s} fps={meta.fps} />
        {preview?.note ? <p className="field__hint">{preview.note}</p> : null}
        {preview && !preview.detection && !preview.note ? (
          <Notice tone="info" title="Nenhum objeto encontrado neste quadro">
            Ajuste a faixa de cor, a área mínima ou a região de interesse.
          </Notice>
        ) : null}
        {error ? <Notice tone="error" title={error} /> : null}
      </div>

      <div className="stack">
        <section className="panel stack" aria-labelledby="interval-title">
          <h2 id="interval-title" className="panel__title">
            Intervalo analisado
          </h2>
          <div className="fields">
            <NumberField
              label="Início (s)"
              value={Math.round(startS * 1000) / 1000}
              min={0}
              max={meta.duration_s}
              step={1 / meta.fps}
              onChange={setStartS}
            />
            <NumberField
              label="Fim (s)"
              value={Math.round(endS * 1000) / 1000}
              min={0}
              max={meta.duration_s}
              step={1 / meta.fps}
              onChange={setEndS}
            />
          </div>
          <div className="row">
            <button
              type="button"
              className="button button--small"
              onClick={() => setStartS(currentTime())}
            >
              Início no tempo atual
            </button>
            <button
              type="button"
              className="button button--small"
              onClick={() => setEndS(currentTime())}
            >
              Fim no tempo atual
            </button>
          </div>
          <span className="field__hint mono">
            {formatClock(startS)} a {formatClock(endS)}, cerca de {expectedFrames} quadros
          </span>
        </section>

        <DetectorPanel
          detector={detector}
          seedChosen={seedChosen}
          picking={objectTool === "pick"}
          previewing={previewing}
          frameCenter={{ x: meta.width / 2, y: meta.height / 2 }}
          onChange={(next) => {
            setDetector(next);
            if (next.kind !== detector.kind) {
              setSeedChosen(false);
              setPreview(null);
            }
          }}
          onPick={() => activate(objectTool === "pick" ? null : "pick")}
          onPreview={() => void runPreview()}
        />

        <CalibrationPanel
          calibration={calibration}
          onChange={setCalibration}
          activeTool={calibrationTool.tool}
          onTool={(tool) => {
            setObjectTool(null);
            calibrationTool.setTool(tool);
          }}
          width={meta.width}
          height={meta.height}
        />

        <section className="panel stack" aria-labelledby="sampling-title">
          <h2 id="sampling-title" className="panel__title">
            Amostragem
          </h2>
          <div className="fields">
            <NumberField
              label="Usar 1 a cada N quadros"
              value={stride}
              min={1}
              max={30}
              onChange={(v) => setStride(Math.min(30, Math.max(1, Math.round(v))))}
            />
            <SelectField
              label="Resolução de análise"
              value={String(downscale) as (typeof DOWNSCALE_OPTIONS)[number]}
              options={DOWNSCALE_OPTIONS.map((option) => ({
                value: option,
                label: `${formatNumber(Number(option) * 100, 0)} %`,
              }))}
              onChange={(value) => setDownscale(Number(value))}
            />
          </div>
          <span className="field__hint mono">
            FPS efetivo: {formatNumber(meta.fps / stride, 2)}
          </span>
        </section>

        <section className="panel stack">
          <TextField label="Nome da análise" value={name} onChange={setName} />
          {validation ? <span className="field__hint">{validation}</span> : null}
          <button
            type="button"
            className="button button--primary"
            disabled={Boolean(validation) || submitting}
            onClick={() => void start()}
          >
            {submitting ? "Iniciando" : analysis ? "Processar novamente" : "Processar vídeo"}
          </button>
        </section>
      </div>
    </div>
  );
}
