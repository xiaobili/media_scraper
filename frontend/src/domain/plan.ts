import { z } from "zod";

export const planSummarySchema = z.looseObject({
  id: z.number().int(),
  mode: z.enum(["rename_in_place", "archive"]),
  status: z.enum([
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
  ]),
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
