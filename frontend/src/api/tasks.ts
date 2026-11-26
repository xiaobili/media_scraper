import type { components } from "./schema";
import { api } from "./client";
import { parseResponse, request } from "./normalize";
import { pagedSchema, type PagedData } from "@/domain/page";
import {
  taskDetailSchema,
  taskLogListSchema,
  taskSummarySchema,
  type Task,
  type TaskLog,
  type TaskStatus,
  type TaskSummary,
  type TaskType,
} from "@/domain/task";

export type ScanRequest = components["schemas"]["ScanRequest"];

export interface TaskFilters {
  library_id?: number;
  status?: TaskStatus;
  type?: TaskType;
  page?: number;
  page_size?: number;
}

export interface TaskLogParams {
  after_id?: number;
  limit?: number;
}

const taskPageSchema = pagedSchema(taskSummarySchema);

export async function listTasks(params: TaskFilters = {}): Promise<PagedData<TaskSummary>> {
  const query: TaskFilters = {};
  if (params.library_id !== undefined) query.library_id = params.library_id;
  if (params.status !== undefined) query.status = params.status;
  if (params.type !== undefined) query.type = params.type;
  if (params.page !== undefined) query.page = params.page;
  if (params.page_size !== undefined) query.page_size = params.page_size;

  return parseResponse(
    taskPageSchema,
    await request<unknown>(api.GET("/api/v1/tasks", { params: { query } })),
  );
}

export async function getTask(id: number): Promise<Task> {
  return parseResponse(
    taskDetailSchema,
    await request<unknown>(
      api.GET("/api/v1/tasks/{task_id}", { params: { path: { task_id: id } } }),
    ),
  );
}

export async function scanLibrary(libraryId: number, body: ScanRequest): Promise<Task> {
  return parseResponse(
    taskDetailSchema,
    await request<unknown>(
      api.POST("/api/v1/libraries/{library_id}/scan", {
        params: { path: { library_id: libraryId } },
        body,
      }),
    ),
  );
}

export async function cancelTask(id: number): Promise<Task> {
  return parseResponse(
    taskDetailSchema,
    await request<unknown>(
      api.POST("/api/v1/tasks/{task_id}/cancel", {
        params: { path: { task_id: id } },
      }),
    ),
  );
}

export async function retryTask(id: number): Promise<Task> {
  return parseResponse(
    taskDetailSchema,
    await request<unknown>(
      api.POST("/api/v1/tasks/{task_id}/retry", {
        params: { path: { task_id: id } },
      }),
    ),
  );
}

export async function listTaskLogs(id: number, params: TaskLogParams = {}): Promise<TaskLog[]> {
  const query: TaskLogParams = {};
  if (params.after_id !== undefined) query.after_id = params.after_id;
  if (params.limit !== undefined) query.limit = params.limit;

  return parseResponse(
    taskLogListSchema,
    await request<unknown>(
      api.GET("/api/v1/tasks/{task_id}/logs", {
        params: { path: { task_id: id }, query },
      }),
    ),
  );
}
