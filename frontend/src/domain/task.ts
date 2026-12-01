import { z } from "zod";

export const taskTypeSchema = z.enum([
  "scan",
  "match",
  "scrape",
  "plan",
  "execute",
  "undo",
  "cleanup",
]);

export const taskStatusSchema = z.enum([
  "pending",
  "running",
  "succeeded",
  "partial",
  "failed",
  "canceled",
  "interrupted",
]);

export type TaskType = z.infer<typeof taskTypeSchema>;
export type TaskStatus = z.infer<typeof taskStatusSchema>;

export const TASK_TYPES = taskTypeSchema.options;
export const TASK_STATUSES = taskStatusSchema.options;

export const taskCountsSchema = z.looseObject({
  done: z.number().int().optional(),
  total: z.number().int().optional(),
  failed: z.number().int().optional(),
  skipped: z.number().int().optional(),
});

export const taskParamsSchema = z.looseObject({
  path: z.string().nullable().optional(),
  sub_path: z.string().nullable().optional(),
  full: z.boolean().optional(),
  mode: z.enum(["rename_in_place", "archive", "strm"]).optional(),
  cleanup: z.boolean().optional(),
  series_id: z.number().int().optional(),
  plan_id: z.number().int().optional(),
  language: z.string().optional(),
  only_failed: z.boolean().optional(),
});

export const taskResultSchema = z.looseObject({
  plan_id: z.number().int().optional(),
  items: z.number().int().optional(),
  message: z.string().optional(),
  status: z.string().optional(),
  succeeded: z.number().int().optional(),
  skipped: z.number().int().optional(),
  failed: z.number().int().optional(),
  scanned_files: z.number().int().optional(),
  indexed: z.number().int().optional(),
  parsed: z.number().int().optional(),
  unrecognized: z.number().int().optional(),
  unchanged: z.number().int().optional(),
  excluded: z.number().int().optional(),
  non_video: z.number().int().optional(),
  series_count: z.number().int().optional(),
  missing: z.number().int().optional(),
  matched: z.number().int().optional(),
  low_confidence: z.number().int().optional(),
  unmatched: z.number().int().optional(),
  provider: z.string().optional(),
  subject_id: z.string().optional(),
  seasons: z.number().int().optional(),
  episodes: z.number().int().optional(),
});

export const taskSummarySchema = z.looseObject({
  id: z.number().int(),
  type: taskTypeSchema,
  status: taskStatusSchema,
  progress: z.number(),
  counts: taskCountsSchema.default({}),
  library_id: z.number().int().nullable().optional(),
  plan_id: z.number().int().nullable().optional(),
  retry_of_task_id: z.number().int().nullable().optional(),
  params: taskParamsSchema.optional(),
  result: taskResultSchema.nullable().optional(),
  error_code: z.string().nullable().optional(),
  error_message: z.string().nullable().optional(),
  cancel_requested: z.boolean().optional(),
  created_at_ms: z.number().int(),
  started_at_ms: z.number().int().nullable().optional(),
  finished_at_ms: z.number().int().nullable().optional(),
});

export const taskDetailSchema = taskSummarySchema.extend({
  library_id: z.number().int().nullable().default(null),
  plan_id: z.number().int().nullable().default(null),
  retry_of_task_id: z.number().int().nullable().default(null),
  params: taskParamsSchema.default({}),
  result: taskResultSchema.nullable().default(null),
  error_code: z.string().nullable().default(null),
  error_message: z.string().nullable().default(null),
  cancel_requested: z.boolean().default(false),
  started_at_ms: z.number().int().nullable().default(null),
  finished_at_ms: z.number().int().nullable().default(null),
});

export const taskLogSchema = z.looseObject({
  id: z.number().int(),
  task_id: z.number().int(),
  level: z.string(),
  message: z.string(),
  detail: z.looseObject({}).default({}),
  created_at_ms: z.number().int(),
});

export const taskLogListSchema = z.array(taskLogSchema);

export type TaskCounts = z.infer<typeof taskCountsSchema>;
export type TaskParams = z.infer<typeof taskParamsSchema>;
export type TaskResult = z.infer<typeof taskResultSchema>;
export type TaskSummary = z.infer<typeof taskSummarySchema>;
export type Task = z.infer<typeof taskDetailSchema>;
export type TaskLog = z.infer<typeof taskLogSchema>;
