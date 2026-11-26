import { seriesStateSchema, type SeriesState } from "@/domain/series";

export const LIBRARY_PAGE_SIZES = [50, 100, 200] as const;
export type LibraryPageSize = (typeof LIBRARY_PAGE_SIZES)[number];

export interface LibrarySeriesFilters {
  state: SeriesState | "all";
  q: string;
  page: number;
  page_size: LibraryPageSize;
  series: number | null;
}

function positiveInt(value: unknown): number | null {
  if (typeof value !== "number" && typeof value !== "string") return null;
  const parsed = Number(value);
  return Number.isInteger(parsed) && parsed > 0 ? parsed : null;
}

export function parseLibrarySeriesFilters(
  query: Record<string, unknown>,
): LibrarySeriesFilters {
  const state =
    typeof query.state === "string" && seriesStateSchema.safeParse(query.state).success
      ? (query.state as SeriesState)
      : "all";
  const q = typeof query.q === "string" ? query.q.trim() : "";
  const page = positiveInt(query.page) ?? 1;
  const size = positiveInt(query.page_size);
  const page_size =
    size !== null && (LIBRARY_PAGE_SIZES as readonly number[]).includes(size)
      ? (size as LibraryPageSize)
      : 50;
  const series = positiveInt(query.series);

  return { state, q, page, page_size, series };
}

export function librarySeriesQuery(
  filters: LibrarySeriesFilters,
): Record<string, string | number> {
  const query: Record<string, string | number> = {};
  if (filters.state !== "all") query.state = filters.state;
  if (filters.q !== "") query.q = filters.q;
  if (filters.page !== 1) query.page = filters.page;
  if (filters.page_size !== 50) query.page_size = filters.page_size;
  if (filters.series !== null) query.series = filters.series;
  return query;
}
