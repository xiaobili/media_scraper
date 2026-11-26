import { api } from "./client";
import { request } from "./normalize";

export type CacheProvider = "tmdb" | "bangumi";

export async function clearProviderCache(provider?: CacheProvider): Promise<number> {
  const result = await request<{ cleared: number }>(
    api.POST("/api/v1/cache/clear", { body: provider ? { provider } : {} }),
  );
  return result.cleared;
}
