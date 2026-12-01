import { describe, expect, it } from "vitest";
import {
  planActionSchema,
  planDetailSchema,
  planItemSchema,
  planKindSchema,
  planModeSchema,
} from "@/domain/plan";

const item = {
  id: 1,
  media_file_id: 4,
  action: "archive",
  status: "pending",
  src_path: "/tv/a.mkv",
  dst_path: "/tv/A (2020)/Season 01/a.mkv",
};

const detail = {
  id: 42,
  library_id: 3,
  mode: "archive",
  status: "draft",
  created_at_ms: 1,
};

describe("plan schemas", () => {
  it("fills defaults for a plan item with missing optional fields", () => {
    const parsed = planItemSchema.parse(item);
    expect(parsed).toMatchObject({
      series_id: null,
      series_title: null,
      error_message: null,
      sidecars: { episode_nfo: null, series_nfo: null, images: [] },
    });
  });

  it("keeps unknown sidecar fields without crashing", () => {
    const parsed = planItemSchema.parse({
      ...item,
      sidecars: {
        unexpected: { shape: true },
        images: [{ kind: "poster", url: "u", dst: "/p.jpg" }],
      },
    });
    expect(parsed.sidecars.episode_nfo).toBeNull();
    expect(parsed.sidecars.images).toHaveLength(1);
  });

  it("fills defaults for a plan detail with missing optional fields", () => {
    const parsed = planDetailSchema.parse(detail);
    expect(parsed).toMatchObject({
      kind: "apply",
      undo_of_plan_id: null,
      confirmed_at_ms: null,
      executed_at_ms: null,
      undone_at_ms: null,
      summary: {},
      items: [],
    });
  });

  it("rejects unknown plan status", () => {
    expect(() => planDetailSchema.parse({ ...detail, status: "unknown" })).toThrow();
  });

  it("parses strm plan values and sidecars", () => {
    expect(planKindSchema.parse("strm")).toBe("strm");
    expect(planModeSchema.parse("local_mirror")).toBe("local_mirror");
    expect(planActionSchema.parse("strm")).toBe("strm");

    const parsed = planItemSchema.parse({
      ...item,
      action: "strm",
      sidecars: {
        strm: {
          url: "http://nas:5244/d/a.mkv",
          changes: [
            {
              kind: "strm",
              change: "create",
              dst: "/mirror/a.strm",
              content: "http://nas:5244/d/a.mkv\n",
            },
          ],
        },
      },
    });

    expect(parsed.action).toBe("strm");
    expect(parsed.sidecars.strm?.changes[0]).toMatchObject({
      kind: "strm",
      change: "create",
      status: "pending",
    });
  });
});
