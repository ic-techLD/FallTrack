/* Etapa 4: resultados interativos. Toda mudança recalcula no servidor sem reprocessar o vídeo. */

import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { ApiError, api, errorMessage } from "../../api/client";
import type { AnalysisSettings, AnalysisView, Point, Row } from "../../api/types";
import { Loading, Notice } from "../../components/Notice";
import { useCalibrationTool } from "../../hooks/useCalibrationTool";
import { formatNumber } from "../../lib/format";
import { nearestIndex, roundPoint } from "../../lib/geometry";
import { CalibrationPanel } from "../setup/CalibrationPanel";
import { ChartsPanel } from "./ChartsPanel";
import { ControlsPanel } from "./ControlsPanel";
import { FrameTable } from "./FrameTable";
import { ResultsPlayer } from "./ResultsPlayer";
import { MetricCards, SummaryPanel } from "./SummaryPanel";

interface ResultsStepProps {
  analysisId: string;
  onReprocess: (view: AnalysisView) => void;
}

const SAVE_DELAY_MS = 350;
const HOVER_SEEK_MS = 60;

export function ResultsStep({ analysisId, onReprocess }: ResultsStepProps) {
  const [view, setView] = useState<AnalysisView | null>(null);
  const [settings, setSettings] = useState<AnalysisSettings | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [time, setTime] = useState(0);
  const [correcting, setCorrecting] = useState(false);
  const [syncHover, setSyncHover] = useState(true);
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const saveTimer = useRef<number | undefined>(undefined);
  const inflight = useRef<AbortController | null>(null);
  const lastHover = useRef(0);

  useEffect(() => {
    const controller = new AbortController();
    api.getResult(analysisId, controller.signal).then(
      (loaded) => {
        setView(loaded);
        setSettings(loaded.analysis.settings);
      },
      (err: unknown) => {
        if (!controller.signal.aborted) setLoadError(errorMessage(err));
      },
    );
    return () => {
      controller.abort();
      inflight.current?.abort();
      window.clearTimeout(saveTimer.current);
    };
  }, [analysisId]);

  const update = useCallback(
    (next: AnalysisSettings) => {
      setSettings(next);
      window.clearTimeout(saveTimer.current);
      saveTimer.current = window.setTimeout(() => {
        inflight.current?.abort();
        const controller = new AbortController();
        inflight.current = controller;
        setSaving(true);
        api.saveSettings(analysisId, next, controller.signal).then(
          (saved) => {
            setView(saved);
            setSaveError(null);
            setSaving(false);
          },
          (err: unknown) => {
            if (controller.signal.aborted) return;
            setSaving(false);
            setSaveError(err instanceof ApiError ? err.message : errorMessage(err));
          },
        );
      }, SAVE_DELAY_MS);
    },
    [analysisId],
  );

  const calibrationTool = useCalibrationTool(
    settings?.calibration ?? {
      origin: null,
      vertical_top: null,
      vertical_bottom: null,
      scale: null,
    },
    (calibration) => settings && update({ ...settings, calibration }),
  );

  const result = view?.result ?? null;
  const rows = useMemo(() => result?.rows ?? [], [result]);
  const times = useMemo(() => rows.map((r) => r.t), [rows]);
  const fps = view?.analysis.video.metadata.fps ?? 30;
  const currentIndex = nearestIndex(times, time);
  const currentRow: Row | null =
    currentIndex >= 0 && Math.abs((rows[currentIndex]?.t ?? Infinity) - time) <= 1 / fps
      ? (rows[currentIndex] ?? null)
      : null;
  const excluded = useMemo(() => new Set(settings?.edits.excluded_frames ?? []), [settings]);

  const seek = useCallback(
    (t: number) => {
      const video = videoRef.current;
      if (!video) return;
      video.pause();
      video.currentTime = t + 0.25 / fps;
    },
    [fps],
  );

  if (loadError) {
    return (
      <Notice tone="error" title="Não foi possível abrir a análise">
        {loadError}
      </Notice>
    );
  }
  if (!view || !settings) return <Loading label="Calculando resultados" />;

  const analysis = view.analysis;

  const toggleExclude = (frame: number) => {
    const set = new Set(settings.edits.excluded_frames);
    if (set.has(frame)) set.delete(frame);
    else set.add(frame);
    update({
      ...settings,
      edits: { ...settings.edits, excluded_frames: [...set].sort((a, b) => a - b) },
    });
  };

  const correct = (p: Point) => {
    if (!currentRow) return;
    const point = roundPoint(p);
    const corrections = settings.edits.corrections.filter((c) => c.frame !== currentRow.frame);
    corrections.push({ frame: currentRow.frame, x: point.x, y: point.y });
    update({ ...settings, edits: { ...settings.edits, corrections } });
    setCorrecting(false);
  };

  const removeCorrection = (frame: number) =>
    update({
      ...settings,
      edits: {
        ...settings.edits,
        corrections: settings.edits.corrections.filter((c) => c.frame !== frame),
      },
    });

  const onVideoClick = (p: Point) => {
    if (calibrationTool.handleClick(p)) return;
    if (correcting) correct(p);
  };

  const hover = (t: number) => {
    if (!syncHover) return;
    const now = performance.now();
    if (now - lastHover.current < HOVER_SEEK_MS) return;
    lastHover.current = now;
    seek(t);
  };

  const selectFrame = (frame: number) => {
    const row = rows.find((r) => r.frame === frame);
    if (row) seek(row.t);
  };

  const hasCorrection = currentRow
    ? settings.edits.corrections.some((c) => c.frame === currentRow.frame)
    : false;

  return (
    <div className="stack">
      <div className="row row--spread">
        <div>
          <h1 className="section-title">{analysis.name}</h1>
          <p className="muted">
            {analysis.video.display_name} · intervalo {formatNumber(analysis.tracking.start_s, 2)} s
            a {formatNumber(analysis.tracking.end_s, 2)} s
          </p>
        </div>
        <div className="row">
          <span className="field__hint" aria-live="polite">
            {saving ? "Recalculando" : saveError ? "" : "Resultados atualizados"}
          </span>
          <a className="button" href={api.exportUrl(analysis.id, "csv")} download>
            CSV
          </a>
          <a className="button" href={api.exportUrl(analysis.id, "json")} download>
            JSON
          </a>
          <a className="button" href={api.exportUrl(analysis.id, "pdf")} download>
            Relatório PDF
          </a>
          <button
            type="button"
            className="button button--ghost"
            onClick={() => onReprocess({ ...view, analysis: { ...view.analysis, settings } })}
          >
            Reprocessar vídeo
          </button>
        </div>
      </div>

      {saveError ? (
        <Notice tone="error" title="As últimas alterações não foram aplicadas">
          {saveError}
        </Notice>
      ) : null}
      {view.result_error && !result ? (
        <Notice tone="error" title="Não foi possível calcular">
          {view.result_error}
        </Notice>
      ) : null}

      {result ? <MetricCards result={result} /> : null}

      <div className="grid-2">
        <div className="stack">
          <div className="toolbar" role="toolbar" aria-label="Edição sobre o vídeo">
            <button
              type="button"
              className="button button--small"
              aria-pressed={correcting}
              disabled={!currentRow}
              onClick={() => {
                calibrationTool.setTool(null);
                setCorrecting(!correcting);
              }}
            >
              {correcting ? "Clique na posição correta" : "Corrigir ponto deste quadro"}
            </button>
            <button
              type="button"
              className="button button--small"
              disabled={!currentRow || currentRow.status === "missing"}
              onClick={() => currentRow && toggleExclude(currentRow.frame)}
            >
              {currentRow && excluded.has(currentRow.frame) ? "Incluir ponto" : "Excluir ponto"}
            </button>
            {hasCorrection && currentRow ? (
              <button
                type="button"
                className="button button--small button--ghost"
                onClick={() => removeCorrection(currentRow.frame)}
              >
                Remover correção
              </button>
            ) : null}
            <label className="check" style={{ marginLeft: "auto" }}>
              <input
                type="checkbox"
                checked={syncHover}
                onChange={(e) => setSyncHover(e.currentTarget.checked)}
              />
              Vídeo segue o cursor do gráfico
            </label>
          </div>
          <ResultsPlayer
            video={analysis.video}
            result={result}
            calibration={settings.calibration}
            pendingCalibration={calibrationTool.pending}
            currentRow={currentRow}
            videoRef={videoRef}
            cursor={correcting || calibrationTool.tool ? "crosshair" : "default"}
            onClick={onVideoClick}
            onTime={setTime}
          />
          <p className="field__hint mono" aria-live="polite">
            {currentRow
              ? `quadro ${currentRow.frame} · t = ${formatNumber(currentRow.t, 4)} s · y = ${formatNumber(currentRow.y, 4)} ${result?.unit ?? ""}`
              : "sem amostra neste instante"}
          </p>
        </div>
        {result ? (
          <ChartsPanel
            result={result}
            currentTime={time}
            onHoverTime={hover}
            onSelectWindow={(start_s, end_s) => update({ ...settings, window: { start_s, end_s } })}
            onClickFrame={selectFrame}
          />
        ) : (
          <Notice title="Sem resultado para exibir">
            Verifique os avisos acima ou reprocesse o vídeo com outra configuração.
          </Notice>
        )}
      </div>

      <div className="grid-2">
        {result ? <SummaryPanel result={result} /> : <div />}
        <div className="stack">
          <ControlsPanel settings={settings} result={result} onChange={update} />
          <CalibrationPanel
            calibration={settings.calibration}
            onChange={(calibration) => update({ ...settings, calibration })}
            activeTool={calibrationTool.tool}
            onTool={(tool) => {
              setCorrecting(false);
              calibrationTool.setTool(tool);
            }}
            width={analysis.video.metadata.width}
            height={analysis.video.metadata.height}
          />
        </div>
      </div>

      {result ? (
        <FrameTable
          rows={rows}
          unit={result.unit}
          currentFrame={currentRow?.frame ?? null}
          excluded={excluded}
          onSelect={(row) => seek(row.t)}
          onToggleExclude={toggleExclude}
        />
      ) : null}
    </div>
  );
}
