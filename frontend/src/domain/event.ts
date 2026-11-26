import { z } from "zod";
import { planStatusSchema } from "./plan";
import { taskCountsSchema, taskStatusSchema, taskTypeSchema } from "./task";

export const taskProgressEventSchema = z.looseObject({
  task_id: z.number().int(),
  type: taskTypeSchema,
  status: taskStatusSchema,
  progress: z.number(),
  counts: taskCountsSchema.default({}),
  message: z.string().nullable().optional(),
});

export const taskFinishedEventSchema = z.looseObject({
  task_id: z.number().int(),
  type: taskTypeSchema,
  status: taskStatusSchema,
  error: z.string().nullable().default(null),
});

export const planProgressEventSchema = z.looseObject({
  plan_id: z.number().int(),
  status: planStatusSchema,
  done: z.number().int(),
  total: z.number().int(),
  failed: z.number().int(),
});

export const planFinishedEventSchema = z.looseObject({
  plan_id: z.number().int(),
  status: planStatusSchema,
  summary: z.looseObject({}).default({}),
});

export type TaskProgressEvent = z.infer<typeof taskProgressEventSchema>;
export type TaskFinishedEvent = z.infer<typeof taskFinishedEventSchema>;
export type PlanProgressEvent = z.infer<typeof planProgressEventSchema>;
export type PlanFinishedEvent = z.infer<typeof planFinishedEventSchema>;
