import type { Series } from "@/domain/series";

export function sortSeriesForReview(series: Series[]): Series[] {
  const lowConfidence = series
    .filter((item) => item.match_state === "low_confidence")
    .sort((a, b) => {
      const left = a.confidence;
      const right = b.confidence;
      if (left === null && right === null) return a.id - b.id;
      if (left === null) return 1;
      if (right === null) return -1;
      return left - right || a.id - b.id;
    });

  const rest = series
    .filter((item) => item.match_state !== "low_confidence")
    .sort(
      (a, b) =>
        a.parsed_title.localeCompare(b.parsed_title, "zh-CN") || a.id - b.id,
    );

  return [...lowConfidence, ...rest];
}

export function seriesDisplayTitle(series: Series): string {
  const title = series.title?.trim();
  return title || series.parsed_title;
}

function pad(value: number): string {
  return String(value).padStart(2, "0");
}

export function episodeCode(
  seasonNumber: number,
  episodeNumber: number,
  episodeEnd?: number | null,
): string {
  const start = `S${pad(seasonNumber)}E${pad(episodeNumber)}`;
  if (episodeEnd !== null && episodeEnd !== undefined && episodeEnd > episodeNumber) {
    return `${start}-E${pad(episodeEnd)}`;
  }
  return start;
}

export function nextSeriesId(
  ids: number[],
  currentId: number | null,
  direction: 1 | -1,
): number | null {
  if (ids.length === 0) return null;
  if (currentId === null) return ids[0]!;

  const index = ids.indexOf(currentId);
  if (index === -1) return ids[0]!;

  const next = index + direction;
  if (next < 0 || next >= ids.length) return currentId;
  return ids[next]!;
}

export function isEditableTarget(target: EventTarget | null): boolean {
  if (target === null || typeof HTMLElement === "undefined") return false;
  if (!(target instanceof HTMLElement)) return false;
  if (target.isContentEditable) return true;
  return target.tagName === "INPUT" || target.tagName === "SELECT" || target.tagName === "TEXTAREA";
}
