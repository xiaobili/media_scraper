import { z } from "zod";
import type { components } from "./schema";
import { api } from "./client";
import { parseResponse, request } from "./normalize";

export type BrowseEntry = components["schemas"]["EntryOut"];

export const browseEntrySchema = z.object({
  name: z.string(),
  path: z.string(),
  is_dir: z.boolean(),
});

const browseEntriesSchema = z.array(browseEntrySchema);

export async function listSourceEntries(
  sourceId: number,
  path: string | null,
  dirsOnly = true,
): Promise<BrowseEntry[]> {
  return parseResponse(
    browseEntriesSchema,
    await request<unknown>(
      api.GET("/api/v1/sources/{source_id}/entries", {
        params: {
          path: { source_id: sourceId },
          query: { path, dirs_only: dirsOnly },
        },
      }),
    ),
  );
}

export async function listServerEntries(
  path: string | null,
  dirsOnly = true,
): Promise<BrowseEntry[]> {
  return parseResponse(
    browseEntriesSchema,
    await request<unknown>(
      api.GET("/api/v1/fs/entries", {
        params: { query: { path, dirs_only: dirsOnly } },
      }),
    ),
  );
}
