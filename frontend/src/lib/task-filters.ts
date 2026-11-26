import type { LocationQuery, LocationQueryRaw } from "vue-router";
import { TASK_STATUSES, TASK_TYPES, type TaskStatus, type TaskType } from "@/domain/task";

export interface TaskListFilters {
  status?: TaskStatus;
  type?: TaskType;
  library_id?: number;
  page: number;
  page_size: number;
}

const PAGE_SIZES = [50, 100, 200] as const;

function firstValue(value: LocationQuery[string] | undefined): string | undefined {
  if (Array.isArray(value)) return value[0] ?? undefined;
  return value ?? undefined;
}

function positiveInteger(value: string | undefined): number | undefined {
  if (value === undefined || value === "") return undefined;
  const parsed = Number(value);
  return Number.isInteger(parsed) && parsed > 0 ? parsed : undefined;
}

export function parseTaskFilters(query: LocationQuery): TaskListFilters {
  const statusValue = firstValue(query.status);
  const typeValue = firstValue(query.type);
  const status =
    statusValue !== undefined && (TASK_STATUSES as readonly string[]).includes(statusValue)
      ? (statusValue as TaskStatus)
      : undefined;
  const type =
    typeValue !== undefined && (TASK_TYPES as readonly string[]).includes(typeValue)
      ? (typeValue as TaskType)
      : undefined;
  const libraryId = positiveInteger(firstValue(query.library_id));
  const page = positiveInteger(firstValue(query.page)) ?? 1;
  const pageSizeValue = positiveInteger(firstValue(query.page_size));
  const pageSize =
    pageSizeValue !== undefined && (PAGE_SIZES as readonly number[]).includes(pageSizeValue)
      ? pageSizeValue
      : 50;

  const filters: TaskListFilters = { page, page_size: pageSize };
  if (status !== undefined) filters.status = status;
  if (type !== undefined) filters.type = type;
  if (libraryId !== undefined) filters.library_id = libraryId;
  return filters;
}

export function taskFilterQuery(filters: TaskListFilters): LocationQueryRaw {
  const query: LocationQueryRaw = {};
  if (filters.status !== undefined) query.status = filters.status;
  if (filters.type !== undefined) query.type = filters.type;
  if (filters.library_id !== undefined) query.library_id = filters.library_id;
  if (filters.page > 1) query.page = filters.page;
  if (filters.page_size !== 50) query.page_size = filters.page_size;
  return query;
}
