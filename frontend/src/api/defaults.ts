/* Valores iniciais das configurações (os mesmos padrões do backend). */

import type { AnalysisSettings, ColorDetectorConfig } from "./types";

export const STANDARD_GRAVITY = 9.80665;

export const DEFAULT_COLOR_DETECTOR: ColorDetectorConfig = {
  kind: "color",
  hsv_lower: [5, 120, 90],
  hsv_upper: [25, 255, 255],
  min_area_px: 12,
};

export const DEFAULT_SETTINGS: AnalysisSettings = {
  calibration: { origin: null, vertical_top: null, vertical_bottom: null, scale: null },
  smoothing: { method: "savgol", window: 9, polyorder: 2 },
  fit: {
    model: "free_fall",
    horizontal_degree: 1,
    g_reference: STANDARD_GRAVITY,
    outlier_threshold: 3.5,
    exclude_outliers: false,
    compare_models: true,
  },
  window: null,
  edits: { excluded_frames: [], corrections: [] },
};
