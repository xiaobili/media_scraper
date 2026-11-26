import type { PlanFilters } from "@/api/plans";
import type { TaskFilters } from "@/api/tasks";

function normalizeFilters(filters: object): Record<string, unknown> {
  const normalized: Record<string, unknown> = {};
  const values = filters as Record<string, unknown>;
  for (const key of Object.keys(values).sort()) {
    const value = values[key];
    if (value !== undefined) normalized[key] = value;
  }
  return normalized;
}

export const queryKeys = {
  sources: ["sources"] as const,
  libraries: ["libraries"] as const,
  libraryRoot: ["library"] as const,
  library: (id: number) => ["library", id] as const,
  recentTasks: (libraryId: number) => ["tasks", { library_id: libraryId, page_size: 5 }] as const,
  recentPlans: (libraryId: number) => ["plans", { library_id: libraryId, page_size: 3 }] as const,
  tasksRoot: ["tasks"] as const,
  tasks: (filters: TaskFilters = {}) => ["tasks", normalizeFilters(filters)] as const,
  task: (id: number) => ["task", id] as const,
  taskLogs: (id: number) => ["taskLogs", id] as const,
  plansRoot: ["plans"] as const,
  plans: (filters: PlanFilters = {}) => ["plans", normalizeFilters(filters)] as const,
  planRoot: ["plan"] as const,
  plan: (id: number) => ["plan", id] as const,
  seriesRoot: ["series"] as const,
};
