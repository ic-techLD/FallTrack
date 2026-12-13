/* Primitivas de desenho sobre o vídeo, em coordenadas de pixel do vídeo. */

import type { Point } from "../api/types";

export interface StageDraw {
  ctx: CanvasRenderingContext2D;
  /* Pixels de vídeo por pixel CSS do canvas. */
  scale: number;
  toCanvas: (p: Point) => Point;
  time: number;
}

export function drawMarker(stage: StageDraw, p: Point, color: string, radius = 5): void {
  const c = stage.toCanvas(p);
  stage.ctx.beginPath();
  stage.ctx.arc(c.x, c.y, radius, 0, Math.PI * 2);
  stage.ctx.lineWidth = 2;
  stage.ctx.strokeStyle = color;
  stage.ctx.stroke();
}

export function drawCross(stage: StageDraw, p: Point, color: string, size = 8): void {
  const c = stage.toCanvas(p);
  const { ctx } = stage;
  ctx.beginPath();
  ctx.moveTo(c.x - size, c.y);
  ctx.lineTo(c.x + size, c.y);
  ctx.moveTo(c.x, c.y - size);
  ctx.lineTo(c.x, c.y + size);
  ctx.lineWidth = 1.5;
  ctx.strokeStyle = color;
  ctx.stroke();
}

export function drawLabel(stage: StageDraw, p: Point, text: string, color: string): void {
  const c = stage.toCanvas(p);
  const { ctx } = stage;
  ctx.font = '12px "IBM Plex Mono", monospace';
  const metrics = ctx.measureText(text);
  ctx.fillStyle = "rgba(0, 0, 0, 0.65)";
  ctx.fillRect(c.x + 8, c.y - 18, metrics.width + 8, 18);
  ctx.fillStyle = color;
  ctx.fillText(text, c.x + 12, c.y - 5);
}

export function drawSegment(stage: StageDraw, a: Point, b: Point, color: string, dashed = false) {
  const ca = stage.toCanvas(a);
  const cb = stage.toCanvas(b);
  const { ctx } = stage;
  ctx.save();
  ctx.setLineDash(dashed ? [6, 4] : []);
  ctx.beginPath();
  ctx.moveTo(ca.x, ca.y);
  ctx.lineTo(cb.x, cb.y);
  ctx.lineWidth = 2;
  ctx.strokeStyle = color;
  ctx.stroke();
  ctx.restore();
}
