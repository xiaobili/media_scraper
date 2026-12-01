import { z } from "zod";
import type { components } from "./schema";
import { api } from "./client";
import { parseResponse, request } from "./normalize";
import {
  librarySchema,
  libraryStrmConfigSchema,
  type Library,
  type LibraryCreate,
  type LibraryStrmConfig,
  type StrmWriteOptions,
} from "@/domain/library";
import { taskDetailSchema, type Task } from "@/domain/task";

export type LibraryUpdate = components["schemas"]["LibraryUpdate"];
export type StrmConfigInput = {
  mode: "local_mirror" | "openlist_mirror";
  endpoint_id: number;
  root_path: string;
  write_options?: Partial<StrmWriteOptions>;
};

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

export async function deleteLibrary(
  id: number,
  options: { keepOldArtifacts?: boolean } = {},
): Promise<void> {
  await request<{ ok: boolean }>(
    api.DELETE("/api/v1/libraries/{library_id}", {
      params: {
        path: { library_id: id },
        query: { keep_old_artifacts: options.keepOldArtifacts ?? false },
      },
    }),
  );
}

export async function getStrmConfig(
  libraryId: number,
): Promise<LibraryStrmConfig | null> {
  return parseResponse(
    libraryStrmConfigSchema.nullable(),
    await request<unknown>(
      api.GET("/api/v1/libraries/{library_id}/strm", {
        params: { path: { library_id: libraryId } },
      }),
    ),
  );
}

export async function updateStrmConfig(
  libraryId: number,
  config: StrmConfigInput,
  keepOldArtifacts = false,
): Promise<Library> {
  return parseResponse(
    librarySchema,
    await request<unknown>(
      api.PUT("/api/v1/libraries/{library_id}/strm", {
        params: { path: { library_id: libraryId } },
        body: {
          config: {
            ...config,
            write_options: config.write_options ?? {},
          },
          keep_old_artifacts: keepOldArtifacts,
        },
      }),
    ),
  );
}

export async function deleteStrmConfig(
  libraryId: number,
  keepOldArtifacts = false,
): Promise<Library> {
  return parseResponse(
    librarySchema,
    await request<unknown>(
      api.DELETE("/api/v1/libraries/{library_id}/strm", {
        params: {
          path: { library_id: libraryId },
          query: { keep_old_artifacts: keepOldArtifacts },
        },
      }),
    ),
  );
}

export async function createStrmPlan(
  libraryId: number,
  seriesIds?: number[],
): Promise<Task> {
  const body: { series_ids?: number[] } = {};
  if (seriesIds !== undefined) body.series_ids = seriesIds;
  return parseResponse(
    taskDetailSchema,
    await request<unknown>(
      api.POST("/api/v1/libraries/{library_id}/strm-plans", {
        params: { path: { library_id: libraryId } },
        body,
      }),
    ),
  );
}

export async function createStrmCleanupPlan(libraryId: number): Promise<Task> {
  return parseResponse(
    taskDetailSchema,
    await request<unknown>(
      api.POST("/api/v1/libraries/{library_id}/strm/cleanup-plans", {
        params: { path: { library_id: libraryId } },
      }),
    ),
  );
}
