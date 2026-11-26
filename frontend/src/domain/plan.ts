import { z } from "zod";

export const planModeSchema = z.enum(["rename_in_place", "archive"]);

export const planStatusSchema = z.enum([
  "draft",
  "confirmed",
  "executing",
  "completed",
  "partial",
  "failed",
  "canceled",
  "undoing",
  "undone",
  "partially_undone",
]);

export const planSummarySchema = z.looseObject({
  id: z.number().int(),
  library_id: z.number().int().optional(),
  mode: planModeSchema,
  status: planStatusSchema,
  summary: z
    .looseObject({
      items: z.number().int().optional(),
      rename: z.number().int().optional(),
      archive: z.number().int().optional(),
    })
    .default({}),
  created_at_ms: z.number().int(),
});

export type PlanSummarySummary = z.infer<typeof planSummarySchema>;
