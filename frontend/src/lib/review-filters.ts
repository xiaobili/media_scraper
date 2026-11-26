import { SERIES_STATES, type SeriesState } from "@/domain/series";

export const REVIEW_STATES = [
  "unmatched",
  "low_confidence",
  "matched",
  "locked",
  "ignored",
] as const satisfies readonly SeriesState[];

export const DEFAULT_REVIEW_STATE: SeriesState = "unmatched";

const PAGE_SIZES = [50, 100, 200] as const;

export interface ReviewFilters {
  state: SeriesState;
  q?: string;
  series?: number;
  page: number;
  page_size: number;
}

function firstString(value: unknown): string | undefined {
  if (typeof value === "string") return value;
  if (Array.isArray(value) && typeof value[0] === "string") return value[0];
  return undefined;
}

function positiveInt(value: unknown): number | undefined {
  const text = firstString(value);
  if (text === undefined) return undefined;
  const parsed = Number(text);
  if (!Number.isInteger(parsed) || parsed < 1) return undefined;
  return parsed;
}

function isSeriesState(value: string): value is SeriesState {
  return (SERIES_STATES as readonly string[]).includes(value);
}

export function parseReviewFilters(query: Record<string, unknown>): ReviewFilters {
  const stateText = firstString(query.state);
  const state =
    stateText !== undefined && isSeriesState(stateText) ? stateText : DEFAULT_REVIEW_STATE;

  const qText = firstString(query.q)?.trim();
  const series = positiveInt(query.series);
  const page = positiveInt(query.page) ?? 1;
  const pageSize = positiveInt(query.page_size);

  const filters: ReviewFilters = {
    state,
    page,
    page_size: pageSize !== undefined && PAGE_SIZES.includes(pageSize as 50 | 100 | 200)
      ? pageSize
      : 50,
  };
  if (qText) filters.q = qText;
  if (series !== undefined) filters.series = series;
  return filters;
}

export function reviewFilterQuery(filters: ReviewFilters): Record<string, string | number> {
  const query: Record<string, string | number> = {
    state: filters.state,
    page: filters.page,
    page_size: filters.page_size,
  };
  if (filters.q) query.q = filters.q;
  if (filters.series !== undefined) query.series = filters.series;
  return query;
}

export function changeReviewFilters(
  filters: ReviewFilters,
  patch: Partial<ReviewFilters>,
): ReviewFilters {
  const next: ReviewFilters = { ...filters, ...patch };

  if (("state" in patch || "q" in patch) && !("series" in patch)) {
    delete next.series;
    next.page = 1;
  }

  if (next.q !== undefined) {
    const trimmed = next.q.trim();
    if (trimmed) next.q = trimmed;
    else delete next.q;
  }

  return next;
}
