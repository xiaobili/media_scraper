import { z } from "zod";

export const taskCountsSchema = z.looseObject({
  done: z.number().int().optional(),
  total: z.number().int().optional(),
  failed: z.number().int().optional(),
  skipped: z.number().int().optional(),
});

export const taskSummarySchema = z.looseObject({
  id: z.number().int(),
  type: z.enum(["scan", "match", "scrape", "plan", "execute", "undo", "cleanup"]),
  status: z.enum([
    "pending",
    "running",
    "succeeded",
    "partial",
    "failed",
    "canceled",
    "interrupted",
  ]),
  progress: z.number(),
  counts: taskCountsSchema.default({}),
  error_message: z.string().nullable().optional(),
  created_at_ms: z.number().int(),
});

export type TaskCounts = z.infer<typeof taskCountsSchema>;
export type TaskSummary = z.infer<typeof taskSummarySchema>;
