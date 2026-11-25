export const queryKeys = {
  sources: ["sources"] as const,
  libraries: ["libraries"] as const,
  libraryRoot: ["library"] as const,
  library: (id: number) => ["library", id] as const,
  recentTasks: (libraryId: number) => ["tasks", { library_id: libraryId, page_size: 5 }] as const,
  recentPlans: (libraryId: number) => ["plans", { library_id: libraryId, page_size: 3 }] as const,
};
