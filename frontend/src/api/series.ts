import { z } from "zod";
import type { components } from "./schema";
import { api } from "./client";
import { parseResponse, request } from "./normalize";
import type { PagedData } from "@/domain/page";
import type { Provider } from "@/domain/library";
import {
  candidateSchema,
  mediaFileSchema,
  seriesPageSchema,
  seriesSchema,
  type Candidate,
  type MediaFile,
  type Series,
  type SeriesState,
} from "@/domain/series";
import { taskDetailSchema, type Task } from "@/domain/task";

export type MatchRequest = components["schemas"]["MatchRequest"];
export type ScrapeRequest = components["schemas"]["ScrapeRequest"];

export interface SeriesFilters {
  state?: SeriesState;
  q?: string;
  page?: number;
  page_size?: number;
}

export interface CandidateParams {
  query?: string;
  provider?: Provider;
}

export interface RequestOptions {
  signal?: AbortSignal;
}

const mediaFileListSchema = z.array(mediaFileSchema);
const candidateListSchema = z.array(candidateSchema);

export async function listSeries(
  libraryId: number,
  filters: SeriesFilters = {},
  options: RequestOptions = {},
): Promise<PagedData<Series>> {
  const query: SeriesFilters = {};
  if (filters.state !== undefined) query.state = filters.state;
  if (filters.q !== undefined) query.q = filters.q;
  if (filters.page !== undefined) query.page = filters.page;
  if (filters.page_size !== undefined) query.page_size = filters.page_size;

  return parseResponse(
    seriesPageSchema,
    await request<unknown>(
      api.GET("/api/v1/libraries/{library_id}/series", {
        params: { path: { library_id: libraryId }, query },
        signal: options.signal ?? null,
      }),
    ),
  );
}

export async function getSeries(id: number, options: RequestOptions = {}): Promise<Series> {
  return parseResponse(
    seriesSchema,
    await request<unknown>(
      api.GET("/api/v1/series/{series_id}", {
        params: { path: { series_id: id } },
        signal: options.signal ?? null,
      }),
    ),
  );
}

export async function listSeriesFiles(
  id: number,
  options: RequestOptions = {},
): Promise<MediaFile[]> {
  return parseResponse(
    mediaFileListSchema,
    await request<unknown>(
      api.GET("/api/v1/series/{series_id}/files", {
        params: { path: { series_id: id } },
        signal: options.signal ?? null,
      }),
    ),
  );
}

export async function listCandidates(
  id: number,
  params: CandidateParams = {},
  options: RequestOptions = {},
): Promise<Candidate[]> {
  const query: CandidateParams = {};
  if (params.query !== undefined) query.query = params.query;
  if (params.provider !== undefined) query.provider = params.provider;

  return parseResponse(
    candidateListSchema,
    await request<unknown>(
      api.GET("/api/v1/series/{series_id}/candidates", {
        params: { path: { series_id: id }, query },
        signal: options.signal ?? null,
      }),
    ),
  );
}

export async function matchSeries(id: number, body: MatchRequest): Promise<Series> {
  return parseResponse(
    seriesSchema,
    await request<unknown>(
      api.PATCH("/api/v1/series/{series_id}/match", {
        params: { path: { series_id: id } },
        body,
      }),
    ),
  );
}

export async function clearSeriesMatch(id: number): Promise<Series> {
  return parseResponse(
    seriesSchema,
    await request<unknown>(
      api.DELETE("/api/v1/series/{series_id}/match", {
        params: { path: { series_id: id } },
      }),
    ),
  );
}

export async function ignoreSeries(id: number): Promise<Series> {
  return parseResponse(
    seriesSchema,
    await request<unknown>(
      api.POST("/api/v1/series/{series_id}/ignore", {
        params: { path: { series_id: id } },
      }),
    ),
  );
}

export async function unignoreSeries(id: number): Promise<Series> {
  return parseResponse(
    seriesSchema,
    await request<unknown>(
      api.DELETE("/api/v1/series/{series_id}/ignore", {
        params: { path: { series_id: id } },
      }),
    ),
  );
}

export async function scrapeSeries(id: number, body: ScrapeRequest = {}): Promise<Task> {
  return parseResponse(
    taskDetailSchema,
    await request<unknown>(
      api.POST("/api/v1/series/{series_id}/scrape", {
        params: { path: { series_id: id } },
        body,
      }),
    ),
  );
}

export async function matchLibrary(libraryId: number): Promise<Task> {
  return parseResponse(
    taskDetailSchema,
    await request<unknown>(
      api.POST("/api/v1/libraries/{library_id}/match", {
        params: { path: { library_id: libraryId } },
      }),
    ),
  );
}
