/* Desenho da calibração sobre o vídeo (compartilhado entre configuração e resultados). */

import type { CalibrationConfig, Point } from "../../api/types";
import { drawCross, drawLabel, drawMarker, drawSegment } from "../../components/draw";
import type { StageDraw } from "../../components/draw";
import { formatNumber } from "../../lib/format";

export const OVERLAY = {
  object: "#ff8a4c",
  calibration: "#f5f5f0",
  fit: "#ffd166",
  muted: "rgba(245, 245, 240, 0.55)",
  danger: "#ff6b5e",
};

export function drawCalibration(
  stage: StageDraw,
  calibration: CalibrationConfig,
  pending: Point[],
): void {
  const { scale, origin, vertical_top: top, vertical_bottom: bottom } = calibration;
  if (scale) {
    drawSegment(stage, scale.start, scale.end, OVERLAY.calibration);
    drawMarker(stage, scale.start, OVERLAY.calibration, 4);
    drawMarker(stage, scale.end, OVERLAY.calibration, 4);
    drawLabel(
      stage,
      scale.end,
      `${formatNumber(scale.distance, 3)} ${scale.unit}`,
      OVERLAY.calibration,
    );
  }
  if (top && bottom) {
    drawSegment(stage, top, bottom, OVERLAY.calibration, true);
    drawLabel(stage, bottom, "vertical", OVERLAY.calibration);
  }
  if (origin) {
    drawCross(stage, origin, OVERLAY.calibration, 10);
    drawLabel(stage, origin, "origem", OVERLAY.calibration);
  }
  pending.forEach((p) => drawMarker(stage, p, OVERLAY.object, 4));
}
