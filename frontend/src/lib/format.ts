/* Formatação de números, unidades e datas em pt-BR. */

const formatters = new Map<number, Intl.NumberFormat>();

function formatter(decimals: number): Intl.NumberFormat {
  let nf = formatters.get(decimals);
  if (!nf) {
    nf = new Intl.NumberFormat("pt-BR", {
      minimumFractionDigits: decimals,
      maximumFractionDigits: decimals,
    });
    formatters.set(decimals, nf);
  }
  return nf;
}

export const EMPTY = "—";

export function formatNumber(value: number | null | undefined, decimals = 3): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return EMPTY;
  return formatter(decimals).format(value);
}

export function formatQuantity(
  value: number | null | undefined,
  unit: string,
  decimals = 3,
): string {
  const text = formatNumber(value, decimals);
  return text === EMPTY || !unit ? text : `${text} ${unit}`;
}

export function formatWithError(
  value: number | null | undefined,
  error: number | null | undefined,
  unit: string,
  decimals = 3,
): string {
  const main = formatNumber(value, decimals);
  if (main === EMPTY) return EMPTY;
  const err = error === null || error === undefined ? "" : ` ± ${formatNumber(error, decimals)}`;
  return `${main}${err}${unit ? ` ${unit}` : ""}`;
}

export function formatPercent(fraction: number | null | undefined, decimals = 1): string {
  if (fraction === null || fraction === undefined || !Number.isFinite(fraction)) return EMPTY;
  return `${formatter(decimals).format(fraction * 100)} %`;
}

export function formatClock(seconds: number): string {
  if (!Number.isFinite(seconds)) return EMPTY;
  const minutes = Math.floor(seconds / 60);
  const rest = seconds - minutes * 60;
  return `${String(minutes).padStart(2, "0")}:${formatter(3).format(rest).padStart(6, "0")}`;
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024 * 1024) return `${formatNumber(bytes / 1024, 0)} KB`;
  if (bytes < 1024 ** 3) return `${formatNumber(bytes / 1024 ** 2, 1)} MB`;
  return `${formatNumber(bytes / 1024 ** 3, 2)} GB`;
}

export function formatDate(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return EMPTY;
  return date.toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" });
}
