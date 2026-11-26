import type { PlanFilters } from "@/api/plans";
import type { CandidateParams, SeriesFilters } from "@/api/series";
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
  settings: ["settings"] as const,
  health: ["health"] as const,
  authStatus: ["auth", "status"] as const,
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
  seriesList: (libraryId: number, filters: SeriesFilters = {}) =>
    ["series", libraryId, normalizeFilters(filters)] as const,
  series: (id: number) => ["series", id] as const,
  seriesFiles: (id: number) => ["series", id, "files"] as const,
  seriesCounts: (libraryId: number) => ["series", "counts", libraryId] as const,
  candidates: (id: number, params: CandidateParams = {}) =>
    ["candidates", id, normalizeFilters(params)] as const,
};
