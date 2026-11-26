import type { LocationQuery, LocationQueryRaw } from "vue-router";
import { planStatusSchema, type PlanStatus } from "@/domain/plan";

export interface PlanListFilters {
  library_id?: number;
  status?: PlanStatus;
  page: number;
  page_size: number;
}

export interface PlanFilterPatch {
  library_id?: number | undefined;
  status?: PlanStatus | undefined;
  page?: number;
  page_size?: number;
}

const PAGE_SIZES = [50, 100, 200] as const;
const STATUSES = planStatusSchema.options;

function firstValue(value: LocationQuery[string] | undefined): string | undefined {
  if (Array.isArray(value)) return value[0] ?? undefined;
  return value ?? undefined;
}

function positiveInteger(value: string | undefined): number | undefined {
  if (value === undefined || value === "") return undefined;
  const parsed = Number(value);
  return Number.isInteger(parsed) && parsed > 0 ? parsed : undefined;
}

function isPlanStatus(value: string): value is PlanStatus {
  return (STATUSES as readonly string[]).includes(value);
}

export function parsePlanFilters(query: LocationQuery): PlanListFilters {
  const statusValue = firstValue(query.status);
  const status = statusValue !== undefined && isPlanStatus(statusValue) ? statusValue : undefined;
  const libraryId = positiveInteger(firstValue(query.library_id));
  const page = positiveInteger(firstValue(query.page)) ?? 1;
  const pageSizeValue = positiveInteger(firstValue(query.page_size));
  const pageSize =
    pageSizeValue !== undefined && (PAGE_SIZES as readonly number[]).includes(pageSizeValue)
      ? pageSizeValue
      : 50;

  const filters: PlanListFilters = { page, page_size: pageSize };
  if (libraryId !== undefined) filters.library_id = libraryId;
  if (status !== undefined) filters.status = status;
  return filters;
}

export function planFilterQuery(filters: PlanListFilters): LocationQueryRaw {
  const query: LocationQueryRaw = {};
  if (filters.library_id !== undefined) query.library_id = filters.library_id;
  if (filters.status !== undefined) query.status = filters.status;
  if (filters.page > 1) query.page = filters.page;
  if (filters.page_size !== 50) query.page_size = filters.page_size;
  return query;
}

export function changePlanFilters(
  filters: PlanListFilters,
  patch: PlanFilterPatch,
): PlanListFilters {
  const next: PlanListFilters = { ...filters };

  if ("library_id" in patch) {
    if (patch.library_id === undefined) delete next.library_id;
    else next.library_id = patch.library_id;
  }
  if ("status" in patch) {
    if (patch.status === undefined) delete next.status;
    else next.status = patch.status;
  }
  if (patch.page !== undefined) next.page = patch.page;
  if (patch.page_size !== undefined) next.page_size = patch.page_size;
  if ("library_id" in patch || "status" in patch) next.page = 1;
  return next;
}
