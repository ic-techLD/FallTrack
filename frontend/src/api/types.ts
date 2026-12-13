/* Tipos espelhando os contratos da API v1 (backend/src/falltrack/api/v1/schemas.py). */

export interface Point {
  x: number;
  y: number;
}

export interface Rect {
  x: number;
  y: number;
  width: number;
  height: number;
}

export type JobState = "queued" | "running" | "succeeded" | "failed" | "cancelled";

export interface Job {
  id: string;
  kind: "transcode" | "tracking";
  subject_id: string;
  state: JobState;
  progress: number;
  message: string;
  error: string | null;
  created_at: string;
  finished_at: string | null;
}

export interface VideoMetadata {
  duration_s: number;
  fps: number;
  width: number;
  height: number;
  codec: string;
  container: string;
  pixel_format: string | null;
  frame_count: number | null;
  rotation: number;
  variable_frame_rate: boolean;
}

export interface Video {
  id: string;
  display_name: string;
  status: "preparing" | "ready" | "failed";
  size_bytes: number;
  metadata: VideoMetadata;
  job_id: string | null;
  error: string | null;
  created_at: string;
  stream_url: string;
}

export type Hsv = [number, number, number];

export interface ColorDetectorConfig {
  kind: "color";
  hsv_lower: Hsv;
  hsv_upper: Hsv;
  min_area_px: number;
}

export interface BackgroundDetectorConfig {
  kind: "background";
  history: number;
  var_threshold: number;
  min_area_px: number;
}

export interface TemplateDetectorConfig {
  kind: "template";
  seed: Point;
  template_size: number;
  search_margin: number;
  min_score: number;
}

export type DetectorConfig =
  ColorDetectorConfig | BackgroundDetectorConfig | TemplateDetectorConfig;

export interface TrackingConfig {
  start_s: number;
  end_s: number;
  roi: Rect | null;
  stride: number;
  downscale: number;
  detector: DetectorConfig;
}

export interface ScaleConfig {
  start: Point;
  end: Point;
  distance: number;
  unit: "m" | "cm";
}

export interface CalibrationConfig {
  origin: Point | null;
  vertical_top: Point | null;
  vertical_bottom: Point | null;
  scale: ScaleConfig | null;
}

export interface SmoothingConfig {
  method: "none" | "savgol";
  window: number;
  polyorder: number;
}

export type ModelName = "free_fall" | "linear_drag" | "quadratic_drag";

export interface FitConfig {
  model: ModelName;
  horizontal_degree: 1 | 2;
  g_reference: number;
  outlier_threshold: number;
  exclude_outliers: boolean;
  compare_models: boolean;
}

export interface WindowConfig {
  start_s: number;
  end_s: number;
}

export interface Correction {
  frame: number;
  x: number;
  y: number;
}

export interface EditsConfig {
  excluded_frames: number[];
  corrections: Correction[];
}

export interface AnalysisSettings {
  calibration: CalibrationConfig;
  smoothing: SmoothingConfig;
  fit: FitConfig;
  window: WindowConfig | null;
  edits: EditsConfig;
}

export type AnalysisStatus = "tracking" | "ready" | "failed" | "cancelled";

export interface Analysis {
  id: string;
  name: string;
  status: AnalysisStatus;
  video: Video;
  job_id: string | null;
  error: string | null;
  created_at: string;
  updated_at: string;
  tracking: TrackingConfig;
  settings: AnalysisSettings;
}

export interface AnalysisListItem {
  id: string;
  name: string;
  status: AnalysisStatus;
  created_at: string;
  updated_at: string;
  video_name: string | null;
  duration_s: number | null;
}

export interface Parameter {
  name: string;
  value: number | null;
  stderr: number | null;
  unit: string;
}

export interface Metrics {
  r_squared: number | null;
  rmse: number | null;
  aic: number | null;
  bic: number | null;
  n: number;
  n_params: number;
}

export interface Fit {
  model: string;
  parameters: Parameter[];
  acceleration: Parameter | null;
  metrics: Metrics;
}

export type PointStatus = "detected" | "missing" | "excluded" | "corrected";

export interface Row {
  frame: number;
  t: number;
  status: PointStatus;
  in_window: boolean;
  outlier: boolean;
  x_px: number | null;
  y_px: number | null;
  x: number | null;
  y: number | null;
  vx: number | null;
  vy: number | null;
  ax: number | null;
  ay: number | null;
  y_fit: number | null;
  residual: number | null;
}

export interface Gravity {
  estimate: number | null;
  stderr: number | null;
  reference: number;
  relative_error: number | null;
  z_score: number | null;
}

export interface Fall {
  window_start: number;
  window_end: number;
  release_time: number | null;
  release_extrapolated: boolean;
  fall_time: number | null;
  fall_height: number | null;
  impact_speed: number | null;
  impact_velocity_y: number | null;
}

export interface Curve {
  t: number[];
  x: (number | null)[];
  y: (number | null)[];
  vy: (number | null)[];
  ay: (number | null)[];
  x_px: (number | null)[];
  y_px: (number | null)[];
}

export interface Counts {
  total: number;
  detected: number;
  missing: number;
  excluded: number;
  corrected: number;
  in_window: number;
  used: number;
  outliers: number;
}

export interface AnalysisResult {
  unit: string;
  is_metric: boolean;
  tilt_deg: number;
  window: WindowConfig;
  rows: Row[];
  vertical_fit: Fit | null;
  horizontal_fit: Fit | null;
  comparisons: Fit[];
  gravity: Gravity | null;
  fall: Fall | null;
  curve: Curve | null;
  counts: Counts;
  warnings: string[];
  fit_error: string | null;
}

export interface AnalysisView {
  analysis: Analysis;
  result: AnalysisResult | null;
  result_error: string | null;
}

export interface Limits {
  max_upload_mb: number;
  max_video_seconds: number;
  max_video_width: number;
  max_video_height: number;
  accepted_formats: string[];
}

export interface DetectionPreview {
  mask_png: string | null;
  detection: { x: number; y: number; area: number; score: number } | null;
  note: string | null;
}

export interface ObjectSuggestion {
  color: ColorDetectorConfig;
  template: TemplateDetectorConfig;
}
