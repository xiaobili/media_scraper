import { z } from "zod";
import type { components } from "./schema";
import { api } from "./client";
import { parseResponse, request } from "./normalize";
import { sourceSchema, type Source, type SourceCreate, type SourceUpdate } from "@/domain/source";

export type SourceTest = components["schemas"]["SourceTestOut"];
export type Preflight = components["schemas"]["PreflightOut"];
export type StrmUrlTest = components["schemas"]["StrmTestOut"];

const sourceListSchema = z.array(sourceSchema);

export async function listSources(): Promise<Source[]> {
  return parseResponse(sourceListSchema, await request<unknown>(api.GET("/api/v1/sources")));
}

export async function getSource(id: number): Promise<Source> {
  return parseResponse(
    sourceSchema,
    await request<unknown>(
      api.GET("/api/v1/sources/{source_id}", { params: { path: { source_id: id } } }),
    ),
  );
}

export async function createSource(body: SourceCreate): Promise<Source> {
  return parseResponse(sourceSchema, await request<unknown>(api.POST("/api/v1/sources", { body })));
}

export async function updateSource(id: number, body: SourceUpdate): Promise<Source> {
  return parseResponse(
    sourceSchema,
    await request<unknown>(
      api.PATCH("/api/v1/sources/{source_id}", {
        params: { path: { source_id: id } },
        body,
      }),
    ),
  );
}

export async function deleteSource(id: number): Promise<void> {
  await request<{ ok: boolean }>(
    api.DELETE("/api/v1/sources/{source_id}", { params: { path: { source_id: id } } }),
  );
}

export function testSource(id: number): Promise<SourceTest> {
  return request<SourceTest>(
    api.POST("/api/v1/sources/{source_id}/test", {
      params: { path: { source_id: id } },
    }),
  );
}

export function preflightSource(id: number, rootPath: string | null): Promise<Preflight> {
  return request<Preflight>(
    api.POST("/api/v1/sources/{source_id}/preflight", {
      params: { path: { source_id: id } },
      body: { root_path: rootPath },
    }),
  );
}

export function testStrmUrl(id: number, path: string): Promise<StrmUrlTest> {
  return request<StrmUrlTest>(
    api.POST("/api/v1/sources/{source_id}/strm-test", {
      params: { path: { source_id: id } },
      body: { path },
    }),
  );
}
