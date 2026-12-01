import { api } from "./client";
import { parseResponse, request } from "./normalize";
import { pagedSchema, type PagedData } from "@/domain/page";
import {
  planDetailSchema,
  planSummarySchema,
  type PlanCreateMode,
  type PlanDetail,
  type PlanSummary,
} from "@/domain/plan";
import { taskDetailSchema, type Task } from "@/domain/task";
import type { PlanStatus } from "@/lib/labels";

export interface PlanFilters {
  library_id?: number;
  status?: PlanStatus;
  page?: number;
  page_size?: number;
}

export interface RequestOptions {
  signal?: AbortSignal;
}

const planPageSchema = pagedSchema(planSummarySchema);

export async function listPlanSummaries(
  params: PlanFilters = {},
  options: RequestOptions = {},
): Promise<PagedData<PlanSummary>> {
  const query: PlanFilters = {};
  if (params.library_id !== undefined) query.library_id = params.library_id;
  if (params.status !== undefined) query.status = params.status;
  if (params.page !== undefined) query.page = params.page;
  if (params.page_size !== undefined) query.page_size = params.page_size;

  return parseResponse(
    planPageSchema,
    await request<unknown>(
      api.GET("/api/v1/plans", {
        params: { query },
        signal: options.signal ?? null,
      }),
    ),
  );
}

export async function getPlan(id: number, options: RequestOptions = {}): Promise<PlanDetail> {
  return parseResponse(
    planDetailSchema,
    await request<unknown>(
      api.GET("/api/v1/plans/{plan_id}", {
        params: { path: { plan_id: id } },
        signal: options.signal ?? null,
      }),
    ),
  );
}

export async function createPlan(
  libraryId: number,
  mode: PlanCreateMode,
  seriesIds?: number[],
): Promise<Task> {
  const body: { mode: PlanCreateMode; series_ids?: number[] } = { mode };
  if (seriesIds !== undefined) body.series_ids = seriesIds;
  return parseResponse(
    taskDetailSchema,
    await request<unknown>(
      api.POST("/api/v1/libraries/{library_id}/plans", {
        params: { path: { library_id: libraryId } },
        body,
      }),
    ),
  );
}

export async function confirmPlan(id: number): Promise<PlanDetail> {
  return parseResponse(
    planDetailSchema,
    await request<unknown>(
      api.POST("/api/v1/plans/{plan_id}/confirm", {
        params: { path: { plan_id: id } },
      }),
    ),
  );
}

export async function executePlan(id: number): Promise<Task> {
  return parseResponse(
    taskDetailSchema,
    await request<unknown>(
      api.POST("/api/v1/plans/{plan_id}/execute", {
        params: { path: { plan_id: id } },
      }),
    ),
  );
}

export async function undoPlan(id: number): Promise<Task> {
  return parseResponse(
    taskDetailSchema,
    await request<unknown>(
      api.POST("/api/v1/plans/{plan_id}/undo", {
        params: { path: { plan_id: id } },
      }),
    ),
  );
}

export async function retryFailedPlanItems(id: number): Promise<Task> {
  return parseResponse(
    taskDetailSchema,
    await request<unknown>(
      api.POST("/api/v1/plans/{plan_id}/retry-failed", {
        params: { path: { plan_id: id } },
      }),
    ),
  );
}
