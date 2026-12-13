/* Geometria auxiliar em pixels do vídeo. */

import type { Point, Rect } from "../api/types";

export function clamp(value: number, min: number, max: number): number {
  return Math.min(max, Math.max(min, value));
}

export function distance(a: Point, b: Point): number {
  return Math.hypot(b.x - a.x, b.y - a.y);
}

export function rectFromPoints(a: Point, b: Point, width: number, height: number): Rect {
  const x0 = Math.round(clamp(Math.min(a.x, b.x), 0, width));
  const y0 = Math.round(clamp(Math.min(a.y, b.y), 0, height));
  const x1 = Math.round(clamp(Math.max(a.x, b.x), 0, width));
  const y1 = Math.round(clamp(Math.max(a.y, b.y), 0, height));
  return { x: x0, y: y0, width: x1 - x0, height: y1 - y0 };
}

export function roundPoint(p: Point): Point {
  return { x: Math.round(p.x * 10) / 10, y: Math.round(p.y * 10) / 10 };
}

/* Índice da linha cujo tempo é o mais próximo de t (lista ordenada por tempo). */
export function nearestIndex(times: number[], t: number): number {
  if (times.length === 0) return -1;
  let lo = 0;
  let hi = times.length - 1;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if ((times[mid] ?? 0) < t) lo = mid + 1;
    else hi = mid;
  }
  const prev = lo - 1;
  if (prev >= 0 && Math.abs((times[prev] ?? 0) - t) <= Math.abs((times[lo] ?? 0) - t)) return prev;
  return lo;
}
