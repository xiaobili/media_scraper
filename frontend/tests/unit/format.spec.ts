import { describe, expect, it } from "vitest";
import {
  formatBytes,
  formatConfidence,
  formatCount,
  formatDateTime,
  middleTruncate,
  relativeTime,
} from "@/lib/format";

const now = Date.UTC(2026, 10, 26, 12, 0, 0);

describe("relativeTime", () => {
  it("returns the just-now key under a minute", () => {
    expect(relativeTime(now - 30_000, now)).toEqual({ key: "relative.justNow" });
  });

  it("returns minute, hour and day keys", () => {
    expect(relativeTime(now - 5 * 60_000, now)).toEqual({
      key: "relative.minutes",
      count: 5,
    });
    expect(relativeTime(now - 2 * 3_600_000, now)).toEqual({
      key: "relative.hours",
      count: 2,
    });
    expect(relativeTime(now - 3 * 86_400_000, now)).toEqual({
      key: "relative.days",
      count: 3,
    });
  });

  it("returns a date key for older timestamps", () => {
    const old = now - 30 * 86_400_000;
    expect(relativeTime(old, now)).toEqual({ key: "relative.date", ms: old });
  });

  it("returns never for null or zero", () => {
    expect(relativeTime(null, now)).toEqual({ key: "relative.never" });
    expect(relativeTime(0, now)).toEqual({ key: "relative.never" });
  });
});

describe("middleTruncate", () => {
  it("keeps the start and the extension", () => {
    const result = middleTruncate("/a/very/long/file.mkv", 20);
    expect(result).toContain("…");
    expect(result.endsWith(".mkv")).toBe(true);
    expect(result.startsWith("/a/")).toBe(true);
  });

  it("returns short paths unchanged", () => {
    expect(middleTruncate("/a/b.mkv", 20)).toBe("/a/b.mkv");
  });
});

describe("formatting", () => {
  it("formats counts with the Chinese locale", () => {
    expect(formatCount(51204)).toBe(new Intl.NumberFormat("zh-CN").format(51204));
  });

  it("formats dates with the Chinese locale", () => {
    expect(formatDateTime(now)).toBe(
      new Intl.DateTimeFormat("zh-CN", { dateStyle: "medium", timeStyle: "short" }).format(now),
    );
  });

  it("formats confidence and file sizes honestly", () => {
    expect(formatConfidence(0.8)).toBe("0.80");
    expect(formatConfidence(null)).toBe("—");
    expect(formatBytes(0)).toBe("0 B");
    expect(formatBytes(1024)).toBe("1.0 KB");
    expect(formatBytes(1536)).toBe("1.5 KB");
    expect(formatBytes(1024 * 1024)).toBe("1.0 MB");
  });
});
