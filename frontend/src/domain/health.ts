import { z } from "zod";

export const healthStatusSchema = z.looseObject({
  status: z.enum(["ok", "degraded"]),
  database: z.enum(["ok", "unavailable"]),
});

export type HealthStatus = z.infer<typeof healthStatusSchema>;
