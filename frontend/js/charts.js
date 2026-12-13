/* Graficos desenhados em canvas puro.

   O Python ja devolve as series prontas (pares x,y). Aqui so ha desenho:
   escala dos eixos, grade, linhas e legenda. Manter isso sem biblioteca
   externa deixa o app funcionando offline, que e o cenario normal de uma
   aula ou de um experimento em campo. */

import { h } from "./ui.js";

const PALETTE = ["#1b4fa8", "#e0641c", "#1b7f5a"];
const PAD = { top: 14, right: 12, bottom: 30, left: 46 };

function bounds(series) {
  let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
  series.forEach((s) => s.points.forEach((p) => {
    if (p.x < minX) minX = p.x;
    if (p.x > maxX) maxX = p.x;
    if (p.y < minY) minY = p.y;
    if (p.y > maxY) maxY = p.y;
  }));
  if (!Number.isFinite(minX)) return { minX: 0, maxX: 1, minY: 0, maxY: 1 };
  if (maxX - minX < 1e-9) { maxX += 0.5; minX -= 0.5; }
  const span = maxY - minY;
  if (span < 1e-9) { maxY += 0.5; minY -= 0.5; }
  else { maxY += span * 0.08; minY -= span * 0.08; }
  return { minX, maxX, minY, maxY };
}

function niceTick(range, target = 4) {
  const raw = range / target;
  const mag = Math.pow(10, Math.floor(Math.log10(Math.abs(raw) || 1)));
  const norm = raw / mag;
  const step = norm >= 5 ? 5 : norm >= 2 ? 2 : 1;
  return step * mag;
}

export function drawChart(canvas, chart) {
  const ctx = canvas.getContext("2d");
  const rect = canvas.getBoundingClientRect();
  const dpr = window.devicePixelRatio || 1;
  canvas.width = Math.round(rect.width * dpr);
  canvas.height = Math.round(rect.height * dpr);
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, rect.width, rect.height);

  const series = (chart.series || []).filter((s) => s.points && s.points.length);
  if (!series.length) return;

  const { minX, maxX, minY, maxY } = bounds(series);
  const w = rect.width - PAD.left - PAD.right;
  const hgt = rect.height - PAD.top - PAD.bottom;
  const sx = (x) => PAD.left + ((x - minX) / (maxX - minX)) * w;
  const sy = (y) => PAD.top + hgt - ((y - minY) / (maxY - minY)) * hgt;

  // grade e rotulos
  ctx.font = "10px -apple-system, system-ui, sans-serif";
  ctx.fillStyle = "#5d6d79";
  ctx.strokeStyle = "#dbe3ea";
  ctx.lineWidth = 1;

  const stepY = niceTick(maxY - minY);
  for (let v = Math.ceil(minY / stepY) * stepY; v <= maxY; v += stepY) {
    const y = Math.round(sy(v)) + 0.5;
    ctx.beginPath(); ctx.moveTo(PAD.left, y); ctx.lineTo(rect.width - PAD.right, y); ctx.stroke();
    ctx.textAlign = "right"; ctx.textBaseline = "middle";
    ctx.fillText(formatTick(v), PAD.left - 6, y);
  }

  const stepX = niceTick(maxX - minX);
  for (let v = Math.ceil(minX / stepX) * stepX; v <= maxX; v += stepX) {
    const x = Math.round(sx(v)) + 0.5;
    ctx.beginPath(); ctx.moveTo(x, PAD.top); ctx.lineTo(x, PAD.top + hgt); ctx.stroke();
    ctx.textAlign = "center"; ctx.textBaseline = "top";
    ctx.fillText(formatTick(v), x, PAD.top + hgt + 7);
  }

  // eixo zero destacado
  if (minY < 0 && maxY > 0) {
    ctx.strokeStyle = "#c9d5de";
    ctx.lineWidth = 1.4;
    const y = Math.round(sy(0)) + 0.5;
    ctx.beginPath(); ctx.moveTo(PAD.left, y); ctx.lineTo(rect.width - PAD.right, y); ctx.stroke();
  }

  // series
  series.forEach((s, i) => {
    const color = PALETTE[i % PALETTE.length];
    ctx.save();
    ctx.strokeStyle = color;
    ctx.fillStyle = color;
    ctx.lineWidth = 2;
    if (s.dashed) ctx.setLineDash([6, 5]);
    ctx.beginPath();
    s.points.forEach((p, j) => {
      const x = sx(p.x), y = sy(p.y);
      j === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
    });
    ctx.stroke();
    if (!s.dashed && s.points.length <= 40) {
      s.points.forEach((p) => {
        ctx.beginPath(); ctx.arc(sx(p.x), sy(p.y), 2.6, 0, Math.PI * 2); ctx.fill();
      });
    }
    ctx.restore();
  });
}

function formatTick(v) {
  const abs = Math.abs(v);
  if (abs >= 1000 || (abs < 0.01 && abs > 0)) return v.toExponential(1);
  return Number(v.toFixed(abs < 1 ? 2 : 1)).toLocaleString("pt-BR");
}

export function chartCard(chart) {
  const canvas = h("canvas");
  const card = h("div", { class: "card chart" },
    h("h2", {}, chart.title),
    h("p", { style: "font-size:12px" }, `${chart.x_label} · ${chart.y_label}`),
    canvas,
    h("div", { class: "legend" },
      ...(chart.series || []).map((s, i) => h("span", {},
        h("i", { style: `background:${PALETTE[i % PALETTE.length]}` }), s.name)),
    ),
  );
  requestAnimationFrame(() => drawChart(canvas, chart));
  window.addEventListener("resize", () => drawChart(canvas, chart));
  return card;
}
