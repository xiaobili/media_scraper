import { api } from "./client";
import { normalizeError, parseResponse } from "./normalize";
import { healthStatusSchema, type HealthStatus } from "@/domain/health";

export async function getHealth(): Promise<HealthStatus> {
  try {
    const result = await api.GET("/healthz");
    return parseResponse(healthStatusSchema, result.data ?? result.error);
  } catch (error) {
    throw normalizeError(error);
  }
}
