import { describe, expect, it, vi } from "vitest";
import { filterCommands, type CommandItem } from "@/lib/commands";

const items: CommandItem[] = [
  { id: "go-settings", label: "设置", group: "go", keywords: ["settings"], run: vi.fn() },
  { id: "lib-1", label: "剧集库", group: "libraries", hint: "电视剧", run: vi.fn() },
  { id: "scan", label: "开始扫描", group: "actions", run: vi.fn() },
];

describe("filterCommands", () => {
  it("returns everything for an empty query", () => {
    expect(filterCommands(items, "  ")).toEqual(items);
  });

  it("matches label, hint and keywords case-insensitively", () => {
    expect(filterCommands(items, "SETTING").map((item) => item.id)).toEqual(["go-settings"]);
    expect(filterCommands(items, "电视剧").map((item) => item.id)).toEqual(["lib-1"]);
    expect(filterCommands(items, "扫描").map((item) => item.id)).toEqual(["scan"]);
  });

  it("returns an empty list when nothing matches", () => {
    expect(filterCommands(items, "不存在")).toEqual([]);
  });
});
