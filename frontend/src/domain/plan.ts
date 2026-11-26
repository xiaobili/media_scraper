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

export const planKindSchema = z.enum(["apply", "undo"]);

export const planActionSchema = z.enum(["rename", "archive", "undo"]);

export const planItemStatusSchema = z.enum(["pending", "skipped", "succeeded", "failed", "undone"]);

export const PLAN_ITEM_STATUSES = planItemStatusSchema.options;

export const planCountsSchema = z.looseObject({
  items: z.number().int().optional(),
  rename: z.number().int().optional(),
  archive: z.number().int().optional(),
});

export const planSidecarFileSchema = z.looseObject({
  dst: z.string(),
  season: z.number().int().nullable().default(null),
  episode_start: z.number().int().nullable().default(null),
  episode_end: z.number().int().nullable().default(null),
});

export const planSidecarImageSchema = z.looseObject({
  kind: z.string(),
  url: z.string(),
  dst: z.string(),
});

export const planSidecarsSchema = z.looseObject({
  episode_nfo: planSidecarFileSchema.nullable().default(null),
  images: z.array(planSidecarImageSchema).default([]),
});

export const planSeriesSidecarKindSchema = z.enum([
  "series_nfo",
  "poster",
  "fanart",
  "season_poster",
]);

export const planSeriesSidecarStatusSchema = z.enum([
  "pending",
  "succeeded",
  "skipped",
  "failed",
]);

export const planSeriesSidecarSchema = z.looseObject({
  id: z.number().int(),
  series_id: z.number().int(),
  series_title: z.string(),
  folder_path: z.string(),
  kind: planSeriesSidecarKindSchema,
  dst: z.string(),
  url: z.string().nullable().default(null),
  season: z.number().int().nullable().default(null),
  status: planSeriesSidecarStatusSchema,
  error_message: z.string().nullable().default(null),
});

export type PlanSeriesSidecar = z.infer<typeof planSeriesSidecarSchema>;

export const planItemSchema = z.looseObject({
  id: z.number().int(),
  media_file_id: z.number().int(),
  series_id: z.number().int().nullable().default(null),
  series_title: z.string().nullable().default(null),
  action: planActionSchema,
  src_path: z.string().nullable().default(null),
  dst_path: z.string().nullable().default(null),
  sidecars: planSidecarsSchema.default({ episode_nfo: null, series_nfo: null, images: [] }),
  status: planItemStatusSchema,
  error_message: z.string().nullable().default(null),
});

export const planSummarySchema = z.looseObject({
  id: z.number().int(),
  library_id: z.number().int(),
  kind: planKindSchema.default("apply"),
  mode: planModeSchema,
  status: planStatusSchema,
  undo_of_plan_id: z.number().int().nullable().default(null),
  summary: planCountsSchema.default({}),
  created_at_ms: z.number().int(),
  confirmed_at_ms: z.number().int().nullable().default(null),
  executed_at_ms: z.number().int().nullable().default(null),
  undone_at_ms: z.number().int().nullable().default(null),
});

export const planDetailSchema = planSummarySchema.extend({
  items: z.array(planItemSchema).default([]),
  series_sidecars: z.array(planSeriesSidecarSchema).default([]),
});

export type PlanMode = z.infer<typeof planModeSchema>;
export type PlanStatus = z.infer<typeof planStatusSchema>;
export type PlanKind = z.infer<typeof planKindSchema>;
export type PlanAction = z.infer<typeof planActionSchema>;
export type PlanItemStatus = z.infer<typeof planItemStatusSchema>;
export type PlanCounts = z.infer<typeof planCountsSchema>;
export type PlanSidecarFile = z.infer<typeof planSidecarFileSchema>;
export type PlanSidecarImage = z.infer<typeof planSidecarImageSchema>;
export type PlanSidecars = z.infer<typeof planSidecarsSchema>;
export type PlanItem = z.infer<typeof planItemSchema>;
export type PlanSummary = z.infer<typeof planSummarySchema>;
export type PlanDetail = z.infer<typeof planDetailSchema>;
