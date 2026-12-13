/* Vídeo com a trajetória medida e o modelo ajustado sobrepostos. */

import type { RefObject } from "react";

import type { AnalysisResult, CalibrationConfig, Point, Row, Video } from "../../api/types";
import { PlayerBar } from "../../components/PlayerBar";
import { drawMarker } from "../../components/draw";
import type { StageDraw } from "../../components/draw";
import { VideoStage } from "../../components/VideoStage";
import { OVERLAY, drawCalibration } from "../setup/overlay";

interface ResultsPlayerProps {
  video: Video;
  result: AnalysisResult | null;
  calibration: CalibrationConfig;
  pendingCalibration: Point[];
  currentRow: Row | null;
  videoRef: RefObject<HTMLVideoElement | null>;
  cursor: string;
  onClick: (p: Point) => void;
  onTime: (t: number) => void;
}

function isUsed(row: Row): boolean {
  return row.in_window && (row.status === "detected" || row.status === "corrected");
}

function drawTrack(stage: StageDraw, rows: Row[], time: number): void {
  const { ctx } = stage;
  for (const row of rows) {
    if (row.x_px === null || row.y_px === null) continue;
    const c = stage.toCanvas({ x: row.x_px, y: row.y_px });
    const past = row.t <= time + 1e-6;
    ctx.beginPath();
    ctx.arc(c.x, c.y, row.status === "corrected" ? 3.5 : 2.5, 0, Math.PI * 2);
    if (row.status === "excluded") {
      ctx.strokeStyle = OVERLAY.muted;
      ctx.lineWidth = 1;
      ctx.stroke();
      continue;
    }
    ctx.fillStyle = isUsed(row) ? OVERLAY.object : OVERLAY.muted;
    ctx.globalAlpha = past ? 1 : 0.35;
    ctx.fill();
    ctx.globalAlpha = 1;
    if (row.outlier) drawMarker(stage, { x: row.x_px, y: row.y_px }, OVERLAY.danger, 6);
    if (row.status === "corrected")
      drawMarker(stage, { x: row.x_px, y: row.y_px }, OVERLAY.calibration, 5);
  }
}

function drawCurve(stage: StageDraw, result: AnalysisResult): void {
  const curve = result.curve;
  if (!curve) return;
  const { ctx } = stage;
  ctx.save();
  ctx.beginPath();
  let started = false;
  curve.x_px.forEach((x, i) => {
    const y = curve.y_px[i];
    if (x === null || y === null || y === undefined) return;
    const c = stage.toCanvas({ x, y });
    if (started) ctx.lineTo(c.x, c.y);
    else ctx.moveTo(c.x, c.y);
    started = true;
  });
  ctx.strokeStyle = OVERLAY.fit;
  ctx.lineWidth = 1.5;
  ctx.setLineDash([5, 4]);
  ctx.stroke();
  ctx.restore();
}

export function ResultsPlayer({
  video,
  result,
  calibration,
  pendingCalibration,
  currentRow,
  videoRef,
  cursor,
  onClick,
  onTime,
}: ResultsPlayerProps) {
  const meta = video.metadata;
  const draw = (stage: StageDraw) => {
    if (result) {
      drawCurve(stage, result);
      drawTrack(stage, result.rows, stage.time);
    }
    drawCalibration(stage, calibration, pendingCalibration);
    if (currentRow?.x_px != null && currentRow.y_px != null) {
      drawMarker(stage, { x: currentRow.x_px, y: currentRow.y_px }, OVERLAY.calibration, 9);
    }
  };

  return (
    <div className="stack">
      <VideoStage
        src={video.stream_url}
        width={meta.width}
        height={meta.height}
        label={`Vídeo ${video.display_name} com a trajetória sobreposta`}
        videoRef={videoRef}
        draw={draw}
        cursor={cursor}
        maxHeightVh={60}
        onPointerDown={onClick}
        onTime={onTime}
      />
      <PlayerBar videoRef={videoRef} duration={meta.duration_s} fps={meta.fps} />
    </div>
  );
}
