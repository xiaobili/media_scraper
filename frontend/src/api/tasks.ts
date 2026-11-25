import { api } from "./client";
import { parseResponse, request } from "./normalize";
import { pagedSchema, type PagedData } from "@/domain/page";
import { taskSummarySchema, type TaskSummary } from "@/domain/task";

export interface TaskFilters {
  library_id?: number;
  page_size?: number;
}

const taskPageSchema = pagedSchema(taskSummarySchema);

export async function listTasks(params: TaskFilters = {}): Promise<PagedData<TaskSummary>> {
  const query: TaskFilters = {};
  if (params.library_id !== undefined) query.library_id = params.library_id;
  if (params.page_size !== undefined) query.page_size = params.page_size;

  return parseResponse(
    taskPageSchema,
    await request<unknown>(api.GET("/api/v1/tasks", { params: { query } })),
  );
}
