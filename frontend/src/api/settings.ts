import type { components } from "./schema";
import { api } from "./client";
import { parseResponse, request } from "./normalize";
import { settingsSchema, type Settings } from "@/domain/settings";

export type SettingsUpdate = components["schemas"]["SettingsUpdate"];

export async function getSettings(): Promise<Settings> {
  return parseResponse(
    settingsSchema,
    await request<unknown>(api.GET("/api/v1/settings")),
  );
}

export async function updateSettings(body: SettingsUpdate): Promise<Settings> {
  return parseResponse(
    settingsSchema,
    await request<unknown>(api.PATCH("/api/v1/settings", { body })),
  );
}
