import { describe, expect, it } from "vitest";
import {
  confidenceLabelKey,
  confidenceTone,
  indexStateLabelKey,
  mediaTypeLabelKey,
  parseStateLabelKey,
  planActionLabelKey,
  planItemStatusLabelKey,
  planKindLabelKey,
  planModeLabelKey,
  planStatusLabelKey,
  providerLabelKey,
  seriesStateLabelKey,
  sourceTypeLabelKey,
  taskStatusLabelKey,
  taskTypeLabelKey,
  toneForPlanItemStatus,
  toneForPlanStatus,
  toneForSeriesState,
  toneForTaskStatus,
} from "@/lib/labels";
import { sourceStatus, type SourceLike } from "@/domain/source-status";

const baseSource: SourceLike = {
  writable: true,
  last_checked_at_ms: 1,
  last_error: null,
  capabilities: { can_list: true, can_write: true, reason: null },
};

describe("label keys", () => {
  it("maps domain values to i18n keys", () => {
    expect(mediaTypeLabelKey("anime")).toBe("mediaType.anime");
    expect(sourceTypeLabelKey("openlist")).toBe("source.typeOpenlist");
    expect(providerLabelKey("tmdb")).toBe("provider.tmdb");
    expect(taskTypeLabelKey("scan")).toBe("taskType.scan");
    expect(taskStatusLabelKey("failed")).toBe("taskStatus.failed");
    expect(planStatusLabelKey("completed")).toBe("planStatus.completed");
  });
});

describe("tone mapping", () => {
  it("maps task statuses to semantic tones", () => {
    expect(toneForTaskStatus("pending")).toBe("muted");
    expect(toneForTaskStatus("running")).toBe("info");
    expect(toneForTaskStatus("succeeded")).toBe("success");
    expect(toneForTaskStatus("partial")).toBe("warning");
    expect(toneForTaskStatus("failed")).toBe("danger");
    expect(toneForTaskStatus("interrupted")).toBe("warning");
  });

  it("maps plan statuses to semantic tones", () => {
    expect(toneForPlanStatus("draft")).toBe("muted");
    expect(toneForPlanStatus("confirmed")).toBe("info");
    expect(toneForPlanStatus("completed")).toBe("success");
    expect(toneForPlanStatus("partial")).toBe("warning");
    expect(toneForPlanStatus("failed")).toBe("danger");
    expect(toneForPlanStatus("partially_undone")).toBe("warning");
  });
});

describe("review label mapping", () => {
  it("maps series states, confidence and file states", () => {
    expect(seriesStateLabelKey("low_confidence")).toBe("seriesState.low_confidence");
    expect(toneForSeriesState("unmatched")).toBe("danger");
    expect(toneForSeriesState("low_confidence")).toBe("warning");
    expect(toneForSeriesState("matched")).toBe("success");
    expect(toneForSeriesState("locked")).toBe("info");
    expect(toneForSeriesState("ignored")).toBe("muted");
    expect(confidenceTone(0.85)).toBe("success");
    expect(confidenceTone(0.6)).toBe("warning");
    expect(confidenceTone(0.59)).toBe("danger");
    expect(confidenceTone(null)).toBe("muted");
    expect(confidenceLabelKey(0.9)).toBe("confidence.high");
    expect(parseStateLabelKey("unrecognized")).toBe("parseState.unrecognized");
    expect(parseStateLabelKey("mystery")).toBe("parseState.unknown");
    expect(indexStateLabelKey("missing")).toBe("indexState.missing");
  });
});

describe("plan label mapping", () => {
  it("maps plan kinds, modes, actions and item statuses", () => {
    expect(planKindLabelKey("apply")).toBe("plan.kind.apply");
    expect(planModeLabelKey("archive")).toBe("planMode.archive");
    expect(planActionLabelKey("rename")).toBe("plan.action.rename");
    expect(planItemStatusLabelKey("skipped")).toBe("plan.itemStatus.skipped");
    expect(toneForPlanItemStatus("succeeded")).toBe("success");
    expect(toneForPlanItemStatus("failed")).toBe("danger");
    expect(toneForPlanItemStatus("skipped")).toBe("warning");
    expect(toneForPlanItemStatus("pending")).toBe("muted");
    expect(toneForPlanItemStatus("undone")).toBe("muted");
  });
});

describe("sourceStatus", () => {
  it("reports a connection error when listing is unavailable", () => {
    expect(
      sourceStatus({
        ...baseSource,
        last_error: "boom",
        writable: false,
        capabilities: { can_list: false, can_write: true, reason: null },
      }),
    ).toEqual({
      state: "error",
      labelKey: "source.status.error",
      detail: "boom",
    });
  });

  it("keeps a readable source read-only when only the preflight failed", () => {
    expect(
      sourceStatus({
        ...baseSource,
        writable: false,
        last_error: "read-only",
        capabilities: { can_list: true, can_write: false, reason: "read-only" },
      }),
    ).toEqual({
      state: "readOnly",
      labelKey: "source.status.readOnly",
      detail: "read-only",
    });
  });

  it("reports read-only when a connection test clears the write capability", () => {
    expect(
      sourceStatus({
        ...baseSource,
        writable: true,
        capabilities: { ...baseSource.capabilities, can_write: false },
      }),
    ).toEqual({ state: "readOnly", labelKey: "source.status.readOnly" });
  });

  it("reports writable", () => {
    expect(sourceStatus(baseSource)).toEqual({
      state: "writable",
      labelKey: "source.status.writable",
    });
  });

  it("reports untested when never checked", () => {
    expect(sourceStatus({ ...baseSource, writable: false, last_checked_at_ms: null })).toEqual({
      state: "untested",
      labelKey: "source.status.untested",
    });
  });

  it("reports read-only with the capability reason", () => {
    expect(
      sourceStatus({
        ...baseSource,
        writable: false,
        capabilities: { can_list: true, can_write: false, reason: "read-only" },
      }),
    ).toEqual({ state: "readOnly", labelKey: "source.status.readOnly", detail: "read-only" });
  });
});
