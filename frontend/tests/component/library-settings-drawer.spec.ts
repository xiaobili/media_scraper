import { flushPromises, mount } from "@vue/test-utils";
import { nextTick } from "vue";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AppError } from "@/api/normalize";
import LibrarySettingsDrawer from "@/components/libraries/LibrarySettingsDrawer.vue";
import type { Library } from "@/domain/library";
import type { Source } from "@/domain/source";
import { i18n } from "@/i18n";

vi.mock("@/api/libraries", () => ({
  updateLibrary: vi.fn(),
  updateStrmConfig: vi.fn(),
  deleteStrmConfig: vi.fn(),
}));

const librariesApi = await import("@/api/libraries");

function makeLibrary(patch: Partial<Library> = {}): Library {
  return {
    id: 10,
    name: "剧集库",
    endpoint_id: 1,
    root_path: "/srv/media/tv",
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
    stats: { series: 0, episodes: 0, unrecognized: 0, review_pending: 0, missing_files: 0 },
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
    ...patch,
  };
}

function makeSource(id: number, type: "local" | "openlist"): Source {
  return {
    id,
    name: `source-${id}`,
    type,
    base_path: type === "local" ? "/mirror" : null,
    base_url: type === "openlist" ? `http://nas${id}:5244` : null,
    auth_mode: type === "openlist" ? "token" : null,
    username: null,
    capabilities: {
      can_list: true,
      can_write: true,
      can_upload: true,
      driver: type,
      checked_at_ms: 1,
      reason: null,
    },
    writable: true,
    last_checked_at_ms: 1,
    last_error: null,
    created_at_ms: 1,
    updated_at_ms: 1,
  };
}

const sources: Source[] = [
  makeSource(1, "openlist"),
  makeSource(2, "openlist"),
  makeSource(3, "local"),
];

async function mountDrawer(library: Library) {
  const wrapper = mount(LibrarySettingsDrawer, {
    props: { open: true, library, sources },
    global: { plugins: [i18n] },
    attachTo: document.body,
  });
  await nextTick();
  return wrapper;
}

function inputFor(testId: string): HTMLInputElement {
  const input = document.querySelector<HTMLInputElement>(`[data-testid="${testId}"] input`);
  if (!input) throw new Error(`missing input ${testId}`);
  return input;
}

async function setInput(testId: string, value: string): Promise<void> {
  const input = inputFor(testId);
  input.value = value;
  input.dispatchEvent(new Event("input", { bubbles: true }));
  await nextTick();
}

async function save(): Promise<void> {
  const button = document.querySelector<HTMLButtonElement>('[data-testid="settings-save"]');
  if (!button) throw new Error("save button missing");
  button.click();
  await flushPromises();
}

describe("LibrarySettingsDrawer", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(librariesApi.updateLibrary).mockResolvedValue(makeLibrary());
    vi.mocked(librariesApi.updateStrmConfig).mockResolvedValue(makeLibrary());
    vi.mocked(librariesApi.deleteStrmConfig).mockResolvedValue(makeLibrary());
  });

  afterEach(() => {
    document.body.innerHTML = "";
  });

  it("prefills the metadata fields", async () => {
    await mountDrawer(makeLibrary({ provider_fallback: ["bangumi", "tmdb"], language: "ja" }));

    expect(inputFor("settings-name").value).toBe("剧集库");
    const provider = document.querySelector<HTMLSelectElement>('[data-testid="settings-provider"]');
    const fallback = document.querySelector<HTMLSelectElement>('[data-testid="settings-fallback"]');
    expect(provider?.value).toBe("tmdb");
    expect(fallback?.value).toBe("bangumi_tmdb");
    expect(inputFor("settings-language").value).toBe("ja");
  });

  it("saves only changed fields", async () => {
    const wrapper = await mountDrawer(makeLibrary());
    await setInput("settings-name", "新名字");
    await save();

    expect(librariesApi.updateLibrary).toHaveBeenCalledWith(10, { name: "新名字" });
    expect(wrapper.emitted("saved")).toHaveLength(1);
  });

  it("saves provider and fallback changes", async () => {
    await mountDrawer(makeLibrary());
    const provider = document.querySelector<HTMLSelectElement>('[data-testid="settings-provider"]');
    const fallback = document.querySelector<HTMLSelectElement>('[data-testid="settings-fallback"]');
    if (!provider || !fallback) throw new Error("selects missing");
    provider.value = "bangumi";
    provider.dispatchEvent(new Event("change", { bubbles: true }));
    fallback.value = "bangumi_tmdb";
    fallback.dispatchEvent(new Event("change", { bubbles: true }));
    await nextTick();
    await save();

    expect(librariesApi.updateLibrary).toHaveBeenCalledWith(10, {
      default_provider: "bangumi",
      provider_fallback: ["bangumi", "tmdb"],
    });
  });

  it("rejects an empty name without calling the API", async () => {
    await mountDrawer(makeLibrary());
    await setInput("settings-name", "   ");
    await save();

    expect(document.body.textContent).toContain("请输入名称。");
    expect(librariesApi.updateLibrary).not.toHaveBeenCalled();
  });

  it("rejects names longer than 128 characters before calling the API", async () => {
    await mountDrawer(makeLibrary());
    await setInput("settings-name", "库".repeat(129));
    await save();

    expect(document.body.textContent).toContain("名称最多 128 个字符。");
    expect(librariesApi.updateLibrary).not.toHaveBeenCalled();
  });

  it("shows an API error and stays open", async () => {
    vi.mocked(librariesApi.updateLibrary).mockRejectedValue(new AppError(40301, "只读媒体库", 403));
    const wrapper = await mountDrawer(makeLibrary());
    await setInput("settings-name", "新名字");
    await save();

    expect(document.body.textContent).toContain("没有权限执行该操作。");
    expect(wrapper.emitted("saved")).toBeUndefined();
  });

  it("prefills execution settings", async () => {
    await mountDrawer(
      makeLibrary({
        execution_concurrency: 8,
        write_options: {
          nfo: false,
          images: {
            enabled: false,
            poster: false,
            fanart: true,
            season_poster: true,
            thumb: true,
          },
        },
      }),
    );

    expect(inputFor("settings-concurrency").value).toBe("8");
    expect(inputFor("settings-write-nfo").checked).toBe(false);
    expect(inputFor("settings-write-images").checked).toBe(false);
    expect(inputFor("settings-write-poster").checked).toBe(false);
    expect(inputFor("settings-write-poster").disabled).toBe(true);
  });

  it("saves concurrency and the full write options when changed", async () => {
    await mountDrawer(makeLibrary());
    await setInput("settings-concurrency", "2");
    inputFor("settings-write-nfo").checked = false;
    inputFor("settings-write-nfo").dispatchEvent(new Event("change", { bubbles: true }));
    await nextTick();
    await save();

    expect(librariesApi.updateLibrary).toHaveBeenCalledWith(10, {
      execution_concurrency: 2,
      write_options: {
        nfo: false,
        images: {
          enabled: true,
          poster: true,
          fanart: true,
          season_poster: true,
          thumb: true,
        },
      },
    });
  });

  it("rejects concurrency outside 1-16 without calling the API", async () => {
    await mountDrawer(makeLibrary());
    await setInput("settings-concurrency", "17");
    await save();

    expect(document.body.textContent).toContain("执行并发必须是 1 到 16 的整数。");
    expect(librariesApi.updateLibrary).not.toHaveBeenCalled();
  });

  it("keeps sub-toggle values when image writing is disabled", async () => {
    await mountDrawer(makeLibrary());
    inputFor("settings-write-images").checked = false;
    inputFor("settings-write-images").dispatchEvent(new Event("change", { bubbles: true }));
    await nextTick();

    expect(inputFor("settings-write-poster").disabled).toBe(true);
    expect(inputFor("settings-write-poster").checked).toBe(true);
  });

  it("saves strm mirror settings", async () => {
    await mountDrawer(makeLibrary());
    const mode = document.querySelector<HTMLInputElement>(
      '[data-testid="settings-strm-mode-openlist"]',
    );
    if (!mode) throw new Error("strm mode missing");
    mode.click();
    await nextTick();
    const endpoint = document.querySelector<HTMLSelectElement>(
      '[data-testid="settings-strm-endpoint"]',
    );
    if (!endpoint) throw new Error("strm endpoint missing");
    endpoint.value = "2";
    endpoint.dispatchEvent(new Event("change", { bubbles: true }));
    await setInput("settings-strm-root", "/strm/tv");
    await save();

    expect(librariesApi.updateStrmConfig).toHaveBeenCalledWith(
      10,
      expect.objectContaining({
        mode: "openlist_mirror",
        endpoint_id: 2,
        root_path: "/strm/tv",
      }),
      false,
    );
  });
});
