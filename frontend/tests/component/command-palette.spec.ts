import { QueryClient, VueQueryPlugin } from "@tanstack/vue-query";
import { flushPromises, mount } from "@vue/test-utils";
import { createMemoryHistory, createRouter, type Router } from "vue-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AppError } from "@/api/normalize";
import CommandPalette from "@/components/shell/CommandPalette.vue";
import type { Library } from "@/domain/library";
import { i18n } from "@/i18n";

vi.mock("@/api/libraries", () => ({ listLibraries: vi.fn() }));

const librariesApi = await import("@/api/libraries");

const library = {
  id: 7,
  name: "剧集库",
  endpoint_id: 1,
  root_path: "/tv",
  media_type: "tv",
  default_provider: "tmdb",
  provider_fallback: [],
  language: "zh-CN",
  exclusions: {},
  templates: {},
  scan_schedule: null,
  auto_execute: false,
  writable: true,
  effective_writable: true,
  read_only_reason: null,
  stats: { series: 2, episodes: 2, unrecognized: 0, review_pending: 0, missing_files: 0 },
  last_scan_at_ms: null,
  created_at_ms: 1,
  updated_at_ms: 1,
  execution_concurrency: 4,
  write_options: {
    nfo: true,
    images: {
      enabled: true,
      poster: true,
      fanart: true,
      season_poster: true,
      thumb: true,
    },
  },
} satisfies Library;

function makeRouter(): Router {
  return createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/", name: "dashboard", component: { template: "<div />" } },
      { path: "/review", name: "reviewEntry", component: { template: "<div />" } },
      { path: "/plans", name: "plans", component: { template: "<div />" } },
      { path: "/tasks", name: "tasks", component: { template: "<div />" } },
      { path: "/libraries", name: "libraries", component: { template: "<div />" } },
      { path: "/sources", name: "sources", component: { template: "<div />" } },
      { path: "/settings", name: "settings", component: { template: "<div />" } },
      {
        path: "/libraries/:id",
        name: "libraryDetail",
        component: { template: "<div />" },
      },
      {
        path: "/libraries/:id/review",
        name: "review",
        component: { template: "<div />" },
      },
    ],
  });
}

async function mountPalette(path = "/", open = true) {
  const router = makeRouter();
  await router.push(path);
  await router.isReady();
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  const wrapper = mount(CommandPalette, {
    props: { open },
    global: {
      plugins: [i18n, router, [VueQueryPlugin, { queryClient }]],
    },
    attachTo: document.body,
  });
  await flushPromises();
  return { wrapper, router };
}

function paletteText(): string {
  return document.querySelector("[data-testid='command-palette']")?.textContent ?? "";
}

function paletteInput(): HTMLInputElement {
  const input = document.querySelector<HTMLInputElement>("[data-testid='command-input']");
  if (!input) throw new Error("command input missing");
  return input;
}

function typeQuery(value: string): void {
  const input = paletteInput();
  input.value = value;
  input.dispatchEvent(new Event("input", { bubbles: true }));
}

function press(key: string): void {
  paletteInput().dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true }));
}

beforeEach(() => {
  vi.mocked(librariesApi.listLibraries).mockResolvedValue([library]);
});

afterEach(() => {
  document.body.innerHTML = "";
});

describe("CommandPalette", () => {
  it("focuses the input and lists go and library commands", async () => {
    await mountPalette();
    expect(document.activeElement).toBe(paletteInput());
    expect(paletteText()).toContain("仪表盘");
    expect(paletteText()).toContain("设置");
    expect(paletteText()).toContain("剧集库");
  });

  it("filters and runs the highlighted command with Enter", async () => {
    const { wrapper, router } = await mountPalette();
    typeQuery("设置");
    await flushPromises();
    press("Enter");
    await flushPromises();

    expect(router.currentRoute.value.path).toBe("/settings");
    expect(wrapper.emitted("update:open")).toContainEqual([false]);
  });

  it("shows library actions only with a library context", async () => {
    const withContext = await mountPalette("/libraries/7");
    expect(paletteText()).toContain("开始扫描");
    expect(paletteText()).toContain("自动匹配");
    withContext.wrapper.unmount();
    document.body.innerHTML = "";

    await mountPalette("/");
    expect(paletteText()).not.toContain("开始扫描");
  });

  it("shows an empty state when nothing matches", async () => {
    await mountPalette();
    typeQuery("zzz");
    await flushPromises();
    expect(paletteText()).toContain("没有匹配的命令");
  });

  it("closes on Escape", async () => {
    const { wrapper } = await mountPalette();
    press("Escape");
    expect(wrapper.emitted("update:open")).toContainEqual([false]);
  });

  it("moves the highlight with arrow keys and runs it", async () => {
    vi.mocked(librariesApi.listLibraries).mockResolvedValue([]);
    const { router } = await mountPalette();
    press("ArrowDown");
    press("Enter");
    await flushPromises();
    expect(router.currentRoute.value.path).toBe("/review");
  });

  it("keeps navigation commands when libraries fail to load", async () => {
    vi.mocked(librariesApi.listLibraries).mockRejectedValue(
      new AppError(49999, "媒体库读取失败", 500),
    );
    await mountPalette();
    expect(paletteText()).toContain("仪表盘");
    expect(paletteText()).not.toContain("剧集库");
  });
});
