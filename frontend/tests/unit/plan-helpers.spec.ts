import { describe, expect, it } from "vitest";
import {
  filterPlanItems,
  pathBasename,
  planActionAvailability,
  planItemCounts,
  planSeriesOptions,
  planSidecarCounts,
} from "@/lib/plan";

const plan = (status: string, kind = "apply") => ({ status, kind }) as never;

describe("planActionAvailability", () => {
  it("allows confirmation for drafts even when read-only", () => {
    expect(planActionAvailability(plan("draft"), { readOnly: true })).toMatchObject({
      canConfirm: true,
      canExecute: false,
      canUndo: false,
      primary: "confirm",
    });
  });

  it("requires a confirmed plan before execute", () => {
    expect(planActionAvailability(plan("confirmed"), { readOnly: false })).toMatchObject({
      canConfirm: false,
      canExecute: true,
      canRetryFailed: false,
      canUndo: false,
      primary: "execute",
    });
    expect(planActionAvailability(plan("confirmed"), { readOnly: true }).primary).toBeNull();
  });

  it("uses retry-failed as the primary action for partial and failed plans", () => {
    for (const status of ["partial", "failed"] as const) {
      expect(planActionAvailability(plan(status), { readOnly: false })).toMatchObject({
        canExecute: false,
        canRetryFailed: true,
        primary: "retryFailed",
      });
    }
  });

  it("allows undo for completed and partial plans only", () => {
    expect(planActionAvailability(plan("completed"), { readOnly: false })).toMatchObject({
      canUndo: true,
      primary: "undo",
    });
    expect(planActionAvailability(plan("partial"), { readOnly: false }).canUndo).toBe(true);
    expect(planActionAvailability(plan("failed"), { readOnly: false }).canUndo).toBe(false);
    expect(planActionAvailability(plan("completed"), { readOnly: true }).canUndo).toBe(false);
  });

  it("never exposes actions for undo plans or terminal running states", () => {
    for (const status of ["draft", "completed", "undoing", "undone"]) {
      const result = planActionAvailability(plan(status, "undo"), { readOnly: false });
      expect(result).toMatchObject({
        canConfirm: false,
        canExecute: false,
        canRetryFailed: false,
        canUndo: false,
        primary: null,
      });
    }
  });
});

const items = [
  {
    id: 1,
    series_id: 7,
    series_title: "Show",
    action: "archive",
    status: "succeeded",
    src_path: "/tv/Show.S01E01.mkv",
    dst_path: "/tv/Show/Season 01/Show.S01E01.mkv",
    sidecars: {
      episode_nfo: { dst: "/tv/Show/Season 01/Show.S01E01.nfo" },
      images: [],
    },
  },
  {
    id: 2,
    series_id: 7,
    series_title: "Show",
    action: "archive",
    status: "failed",
    src_path: "/tv/Show.S01E02.mkv",
    dst_path: null,
    sidecars: {
      episode_nfo: null,
      images: [],
    },
  },
  {
    id: 3,
    series_id: null,
    series_title: null,
    action: "rename",
    status: "skipped",
    src_path: null,
    dst_path: null,
    sidecars: { episode_nfo: null, images: [] },
  },
] as never;

const seriesSidecars = [
  {
    id: 1,
    series_id: 7,
    series_title: "Show",
    folder_path: "/tv/Show",
    kind: "series_nfo",
    dst: "/tv/Show/tvshow.nfo",
    status: "pending",
  },
  {
    id: 2,
    series_id: 7,
    series_title: "Show",
    folder_path: "/tv/Show",
    kind: "poster",
    dst: "/tv/Show/poster.jpg",
    url: "u",
    status: "pending",
  },
] as never;

describe("plan ledger helpers", () => {
  it("combines status, action and series filters", () => {
    expect(filterPlanItems(items, { status: "succeeded" })).toHaveLength(1);
    expect(filterPlanItems(items, { action: "rename" })).toHaveLength(1);
    expect(filterPlanItems(items, { seriesId: 7 })).toHaveLength(2);
    expect(filterPlanItems(items, { status: "failed", seriesId: 7 })).toHaveLength(1);
    expect(filterPlanItems(items, { seriesId: 99 })).toHaveLength(0);
  });

  it("builds exact series options and counts", () => {
    expect(planSeriesOptions(items)).toEqual([{ id: 7, title: "Show" }]);
    expect(planItemCounts(items)).toEqual({
      pending: 0,
      skipped: 1,
      succeeded: 1,
      failed: 1,
      undone: 0,
    });
    expect(planSidecarCounts({ items, series_sidecars: seriesSidecars })).toEqual({
      nfo: 2,
      images: 1,
    });
  });

  it("extracts basenames and tolerates null paths", () => {
    expect(pathBasename("/tv/Show/tvshow.nfo")).toBe("tvshow.nfo");
    expect(pathBasename(null)).toBe("");
    expect(pathBasename("/")).toBe("");
  });
});
