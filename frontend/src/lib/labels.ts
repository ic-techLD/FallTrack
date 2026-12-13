/* Rótulos em português para valores vindos da API. */

import type { AnalysisStatus, JobState, PointStatus } from "../api/types";

export const MODEL_LABELS: Record<string, string> = {
  free_fall: "Queda livre",
  linear_drag: "Arrasto linear (k·v)",
  quadratic_drag: "Arrasto quadrático (c·v²)",
  uniform: "Uniforme",
  uniform_acceleration: "Uniformemente variado",
};

export const PARAMETER_LABELS: Record<string, string> = {
  y0: "Posição inicial y₀",
  v0: "Velocidade inicial v₀",
  a: "Aceleração a",
  g: "Gravidade g",
  k: "Coeficiente de arrasto k",
  c: "Coeficiente de arrasto c",
  v_terminal: "Velocidade terminal",
  x0: "Posição inicial x₀",
  vx: "Velocidade horizontal",
  ax: "Aceleração horizontal",
};

export const POINT_STATUS_LABELS: Record<PointStatus, string> = {
  detected: "detectado",
  missing: "ausente",
  excluded: "excluído",
  corrected: "corrigido",
};

export const ANALYSIS_STATUS_LABELS: Record<AnalysisStatus, string> = {
  tracking: "processando",
  ready: "pronta",
  failed: "falhou",
  cancelled: "cancelada",
};

export const JOB_STATE_LABELS: Record<JobState, string> = {
  queued: "Na fila",
  running: "Em andamento",
  succeeded: "Concluído",
  failed: "Falhou",
  cancelled: "Cancelado",
};

export const DETECTOR_LABELS = {
  color: "Faixa de cor",
  background: "Subtração de fundo",
  template: "Modelo (clique no objeto)",
} as const;

export function label(map: Record<string, string>, key: string): string {
  return map[key] ?? key;
}
