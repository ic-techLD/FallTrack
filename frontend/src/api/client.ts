/* Cliente da API local. Todo erro vira ApiError com mensagem em português. */

import type {
  Analysis,
  AnalysisListItem,
  AnalysisSettings,
  AnalysisView,
  DetectionPreview,
  DetectorConfig,
  Job,
  Limits,
  ObjectSuggestion,
  Point,
  Rect,
  TrackingConfig,
  Video,
} from "./types";

const BASE = "/api/v1";
const NETWORK_MESSAGE =
  "Não foi possível falar com o servidor local. Verifique se ele está em execução.";

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: { field: string; message: string }[];

  constructor(
    message: string,
    status: number,
    code: string,
    details: { field: string; message: string }[] = [],
  ) {
    super(message);
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

interface ErrorBody {
  error?: {
    code?: string;
    message?: string;
    details?: { field: string; message: string }[] | null;
  };
}

function toApiError(status: number, body: unknown): ApiError {
  const error = (body as ErrorBody | null)?.error;
  return new ApiError(
    error?.message ?? "A requisição falhou.",
    status,
    error?.code ?? "unknown",
    error?.details ?? [],
  );
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  headers.set("Accept", "application/json");
  if (typeof init.body === "string") headers.set("Content-Type", "application/json");
  let response: Response;
  try {
    response = await fetch(BASE + path, { ...init, headers });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw new ApiError(NETWORK_MESSAGE, 0, "network");
  }
  if (response.status === 204) return undefined as T;
  const body: unknown = await response.json().catch(() => null);
  if (!response.ok) throw toApiError(response.status, body);
  return body as T;
}

const json = (value: unknown): string => JSON.stringify(value);

export interface UploadHandle {
  promise: Promise<Video>;
  abort: () => void;
}

/* XMLHttpRequest permite acompanhar o progresso do envio, o que fetch não permite. */
function uploadVideo(file: File, onProgress: (fraction: number) => void): UploadHandle {
  const xhr = new XMLHttpRequest();
  const promise = new Promise<Video>((resolve, reject) => {
    xhr.open("POST", `${BASE}/videos`);
    xhr.setRequestHeader("Content-Type", "application/octet-stream");
    xhr.setRequestHeader("X-Filename", encodeURIComponent(file.name));
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) onProgress(event.loaded / event.total);
    };
    xhr.onload = () => {
      let body: unknown = null;
      try {
        body = JSON.parse(xhr.responseText);
      } catch {
        body = null;
      }
      if (xhr.status >= 200 && xhr.status < 300) resolve(body as Video);
      else reject(toApiError(xhr.status, body));
    };
    xhr.onerror = () => reject(new ApiError(NETWORK_MESSAGE, 0, "network"));
    xhr.onabort = () => reject(new ApiError("Envio cancelado.", 0, "aborted"));
    xhr.send(file);
  });
  return { promise, abort: () => xhr.abort() };
}

export const api = {
  limits: () => request<Limits>("/limits"),
  uploadVideo,
  getVideo: (id: string) => request<Video>(`/videos/${id}`),
  previewDetection: (id: string, tS: number, detector: DetectorConfig, roi: Rect | null) =>
    request<DetectionPreview>(`/videos/${id}/preview`, {
      method: "POST",
      body: json({ t_s: tS, detector, roi }),
    }),
  suggestObject: (id: string, tS: number, point: Point, radius: number) =>
    request<ObjectSuggestion>(`/videos/${id}/suggest`, {
      method: "POST",
      body: json({ t_s: tS, point, radius }),
    }),
  createAnalysis: (
    videoId: string,
    name: string,
    tracking: TrackingConfig,
    settings: AnalysisSettings,
  ) =>
    request<Analysis>("/analyses", {
      method: "POST",
      body: json({ video_id: videoId, name, tracking, settings }),
    }),
  retrack: (id: string, tracking: TrackingConfig) =>
    request<Analysis>(`/analyses/${id}/track`, { method: "POST", body: json({ tracking }) }),
  listAnalyses: () => request<AnalysisListItem[]>("/analyses"),
  getAnalysis: (id: string) => request<Analysis>(`/analyses/${id}`),
  renameAnalysis: (id: string, name: string) =>
    request<Analysis>(`/analyses/${id}`, { method: "PATCH", body: json({ name }) }),
  deleteAnalysis: (id: string) => request<undefined>(`/analyses/${id}`, { method: "DELETE" }),
  getResult: (id: string, signal?: AbortSignal) =>
    request<AnalysisView>(`/analyses/${id}/result`, { signal }),
  saveSettings: (id: string, settings: AnalysisSettings, signal?: AbortSignal) =>
    request<AnalysisView>(`/analyses/${id}/settings`, {
      method: "PUT",
      body: json(settings),
      signal,
    }),
  getJob: (id: string) => request<Job>(`/jobs/${id}`),
  cancelJob: (id: string) => request<Job>(`/jobs/${id}/cancel`, { method: "POST" }),
  jobEventsUrl: (id: string) => `${BASE}/jobs/${id}/events`,
  exportUrl: (id: string, format: "csv" | "json" | "pdf") =>
    `${BASE}/analyses/${id}/export/${format}`,
};

export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "Ocorreu um erro inesperado.";
}
