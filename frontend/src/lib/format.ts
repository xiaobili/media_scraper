export type RelativeTime =
  | { key: "relative.justNow" }
  | { key: "relative.minutes" | "relative.hours" | "relative.days"; count: number }
  | { key: "relative.date"; ms: number }
  | { key: "relative.never" };

const MINUTE_MS = 60_000;
const HOUR_MS = 3_600_000;
const DAY_MS = 86_400_000;

export function relativeTime(ms: number | null, now = Date.now()): RelativeTime {
  if (!ms) return { key: "relative.never" };
  const diff = Math.max(0, now - ms);
  if (diff < MINUTE_MS) return { key: "relative.justNow" };
  if (diff < HOUR_MS) return { key: "relative.minutes", count: Math.floor(diff / MINUTE_MS) };
  if (diff < DAY_MS) return { key: "relative.hours", count: Math.floor(diff / HOUR_MS) };
  if (diff < 7 * DAY_MS) return { key: "relative.days", count: Math.floor(diff / DAY_MS) };
  return { key: "relative.date", ms };
}

export function formatDateTime(ms: number): string {
  return new Intl.DateTimeFormat("zh-CN", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(ms);
}

export function formatCount(value: number): string {
  return new Intl.NumberFormat("zh-CN").format(value);
}

export function formatConfidence(value: number | null | undefined): string {
  return typeof value === "number" ? value.toFixed(2) : "—";
}

const BYTE_UNITS = ["B", "KB", "MB", "GB", "TB"] as const;

export function formatBytes(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes < 0) return "—";
  let value = bytes;
  let unit = 0;
  while (value >= 1024 && unit < BYTE_UNITS.length - 1) {
    value /= 1024;
    unit += 1;
  }
  return unit === 0 ? `${Math.round(value)} B` : `${value.toFixed(1)} ${BYTE_UNITS[unit]}`;
}

export function middleTruncate(path: string, max = 48): string {
  if (path.length <= max) return path;
  const headLength = Math.max(1, Math.floor(max * 0.4));
  const tailLength = Math.max(1, Math.floor(max * 0.5));
  return `${path.slice(0, headLength)}…${path.slice(-tailLength)}`;
}
