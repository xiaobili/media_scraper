import { api } from "./client";
import { parseResponse, request } from "./normalize";
import { pagedSchema, type PagedData } from "@/domain/page";
import { planSummarySchema, type PlanSummarySummary } from "@/domain/plan";

export interface PlanFilters {
  library_id?: number;
  page_size?: number;
}

const planPageSchema = pagedSchema(planSummarySchema);

export async function listPlanSummaries(
  params: PlanFilters = {},
): Promise<PagedData<PlanSummarySummary>> {
  const query: PlanFilters = {};
  if (params.library_id !== undefined) query.library_id = params.library_id;
  if (params.page_size !== undefined) query.page_size = params.page_size;

  return parseResponse(
    planPageSchema,
    await request<unknown>(api.GET("/api/v1/plans", { params: { query } })),
  );
}
