import { z } from "zod";
import type { components } from "./schema";
import { api } from "./client";
import { parseResponse, request } from "./normalize";
import { librarySchema, type Library, type LibraryCreate } from "@/domain/library";

export type LibraryUpdate = components["schemas"]["LibraryUpdate"];

const libraryListSchema = z.array(librarySchema);

export async function listLibraries(): Promise<Library[]> {
  return parseResponse(libraryListSchema, await request<unknown>(api.GET("/api/v1/libraries")));
}

export async function getLibrary(id: number): Promise<Library> {
  return parseResponse(
    librarySchema,
    await request<unknown>(
      api.GET("/api/v1/libraries/{library_id}", {
        params: { path: { library_id: id } },
      }),
    ),
  );
}

export async function createLibrary(body: LibraryCreate): Promise<Library> {
  return parseResponse(
    librarySchema,
    await request<unknown>(api.POST("/api/v1/libraries", { body })),
  );
}

export async function updateLibrary(id: number, body: LibraryUpdate): Promise<Library> {
  return parseResponse(
    librarySchema,
    await request<unknown>(
      api.PATCH("/api/v1/libraries/{library_id}", {
        params: { path: { library_id: id } },
        body,
      }),
    ),
  );
}

export async function deleteLibrary(id: number): Promise<void> {
  await request<{ ok: boolean }>(
    api.DELETE("/api/v1/libraries/{library_id}", {
      params: { path: { library_id: id } },
    }),
  );
}
