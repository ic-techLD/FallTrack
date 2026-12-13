/* Conversão HSV (convenção do OpenCV: H 0–179, S e V 0–255) para CSS. */

import type { Hsv } from "../api/types";

export function hsvToCss([h, s, v]: Hsv): string {
  const hue = (h * 2) / 60;
  const sat = s / 255;
  const val = v / 255;
  const chroma = val * sat;
  const x = chroma * (1 - Math.abs((hue % 2) - 1));
  const m = val - chroma;
  const sector = Math.floor(hue) % 6;
  const table: [number, number, number][] = [
    [chroma, x, 0],
    [x, chroma, 0],
    [0, chroma, x],
    [0, x, chroma],
    [x, 0, chroma],
    [chroma, 0, x],
  ];
  const [r, g, b] = table[sector] ?? [0, 0, 0];
  const channel = (value: number) => Math.round((value + m) * 255);
  return `rgb(${channel(r)}, ${channel(g)}, ${channel(b)})`;
}

export function hsvCenter(lower: Hsv, upper: Hsv): Hsv {
  const hue =
    lower[0] <= upper[0] ? (lower[0] + upper[0]) / 2 : ((lower[0] + upper[0] + 180) / 2) % 180;
  return [
    Math.round(hue),
    Math.round((lower[1] + upper[1]) / 2),
    Math.round((lower[2] + upper[2]) / 2),
  ];
}
