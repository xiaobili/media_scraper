import { QueryClient, VueQueryPlugin } from "@tanstack/vue-query";
import { flushPromises, mount } from "@vue/test-utils";
import { createMemoryHistory, createRouter } from "vue-router";
import { createPinia, setActivePinia } from "pinia";
import type { App } from "vue";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AppError } from "@/api/normalize";
import { queryKeys } from "@/api/query-keys";
import ConfirmDialog from "@/components/base/ConfirmDialog.vue";
import type { Library } from "@/domain/library";
import type { Source } from "@/domain/source";
import { i18n } from "@/i18n";
import LibrariesPage from "@/pages/LibrariesPage.vue";
import { useToastStore } from "@/stores/toast";

vi.mock("@/api/libraries", () => ({
  listLibraries: vi.fn(),
  deleteLibrary: vi.fn(),
}));

vi.mock("@/api/sources", () => ({
  listSources: vi.fn(),
}));

const librariesApi = await import("@/api/libraries");
const sourcesApi = await import("@/api/sources");

const source: Source = {
  id: 1,
  name: "本地 NAS",
  type: "local",
  base_path: "/srv/media",
  base_url: null,
  auth_mode: null,
  username: null,
  capabilities: {
    can_list: true,
    can_write: true,
    can_upload: true,
    driver: "local",
    checked_at_ms: 1,
    reason: null,
  },
  writable: true,
  last_checked_at_ms: 1,
  last_error: null,
  created_at_ms: 1,
  updated_at_ms: 1,
};

const library: Library = {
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
  stats: { series: 5, episodes: 20, unrecognized: 0, review_pending: 0, missing_files: 0 },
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
};

const readOnlyLibrary: Library = {
  ...library,
  id: 11,
  name: "电影库",
  media_type: "movie",
  root_path: "/srv/media/movies",
  effective_writable: false,
  read_only_reason: "驱动只读",
  stats: { series: 0, episodes: 0, unrecognized: 0, review_pending: 0, missing_files: 0 },
  last_scan_at_ms: Date.now() - 5 * 60_000,
};

async function mountPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  const pinia = createPinia();
  setActivePinia(pinia);
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/libraries", name: "libraries", component: { template: "<div />" } },
      { path: "/libraries/new", name: "libraryNew", component: { template: "<div />" } },
      { path: "/libraries/:id", name: "libraryDetail", component: { template: "<div />" } },
    ],
  });
  await router.push("/libraries");
  await router.isReady();
  const queryPlugin = {
    install(app: App) {
      app.use(VueQueryPlugin, { queryClient });
    },
  };
  const wrapper = mount(LibrariesPage, {
    global: { plugins: [i18n, pinia, router, queryPlugin] },
    attachTo: document.body,
  });
  await flushPromises();
  return { wrapper, pinia, router, queryClient };
}

function dialogButtons(text: string): HTMLButtonElement[] {
  const dialog = document.querySelector('[role="alertdialog"]');
  if (!dialog) return [];
  return Array.from(dialog.querySelectorAll("button")).filter((button) =>
    button.textContent?.includes(text),
  );
}

async function typeConfirmation(value: string): Promise<void> {
  const input = document.querySelector<HTMLInputElement>('[role="alertdialog"] input');
  if (!input) throw new Error("confirmation input missing");
  input.value = value;
  input.dispatchEvent(new Event("input", { bubbles: true }));
  await flushPromises();
}

describe("LibrariesPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(librariesApi.listLibraries).mockResolvedValue([library, readOnlyLibrary]);
    vi.mocked(sourcesApi.listSources).mockResolvedValue([source]);
    vi.mocked(librariesApi.deleteLibrary).mockResolvedValue(undefined);
  });

  afterEach(() => {
    document.body.innerHTML = "";
  });

  it("renders labeled library cards with paths, source names and read-only reasons", async () => {
    const longRootPath = "/srv/media/television/archived/collections/series-with-a-long-root-path";
    vi.mocked(librariesApi.listLibraries).mockResolvedValue([
      { ...library, root_path: longRootPath },
      readOnlyLibrary,
    ]);
    const { wrapper } = await mountPage();

    expect(wrapper.get("table").classes()).toEqual(
      expect.arrayContaining(["table", "table-sm"]),
    );
    const card = wrapper.get('[data-testid="library-row-10"]');
    expect(card.element.tagName).toBe("TR");
    expect(card.text()).toContain("剧集库");
    expect(card.text()).toContain("5 剧集");
    expect(card.text()).toContain("电视剧");
    expect(card.text()).toContain("本地 NAS");
    expect(card.get('[data-testid="path-text"]').attributes("title")).toBe(longRootPath);
    expect(card.get('[data-testid="path-copy"]').attributes("aria-label")).toBe(
      `复制 ${longRootPath}`,
    );
    expect(card.text()).toContain("可写");

    const readOnlyCard = wrapper.get('[data-testid="library-row-11"]');
    expect(readOnlyCard.text()).toContain("只读");
    expect(readOnlyCard.get('[data-tone="warning"]').attributes("title")).toBe("驱动只读");
    expect(readOnlyCard.text()).toContain("5 分钟前");
  });

  it("shows an empty state and navigates to the wizard", async () => {
    vi.mocked(librariesApi.listLibraries).mockResolvedValue([]);
    const { wrapper, router } = await mountPage();

    expect(wrapper.text()).toContain("还没有媒体库");
    await wrapper.get('[data-testid="library-create"]').trigger("click");
    await flushPromises();
    expect(router.currentRoute.value.name).toBe("libraryNew");
  });

  it("navigates to a library detail", async () => {
    const { wrapper, router } = await mountPage();

    await wrapper.get('[data-testid="library-view-10"]').trigger("click");
    await flushPromises();
    expect(router.currentRoute.value.name).toBe("libraryDetail");
    expect(router.currentRoute.value.params.id).toBe("10");
  });

  it("does not navigate when Enter activates a row action button", async () => {
    const { wrapper, router } = await mountPage();

    const deleteButton = wrapper.get('[data-testid="library-delete-11"]');
    await deleteButton.trigger("keydown.enter");
    await deleteButton.trigger("click");
    await flushPromises();

    expect(router.currentRoute.value.name).toBe("libraries");
    expect(wrapper.findComponent(ConfirmDialog).props("open")).toBe(true);
  });

  it("deletes a library without requiring a name when it has no series", async () => {
    const { wrapper, pinia, queryClient } = await mountPage();
    queryClient.setQueryData(queryKeys.library(11), readOnlyLibrary);
    await wrapper.get('[data-testid="library-delete-11"]').trigger("click");
    await flushPromises();

    const confirm = dialogButtons("删除")[0]!;
    expect(confirm.disabled).toBe(false);
    confirm.click();
    await flushPromises();

    expect(librariesApi.deleteLibrary).toHaveBeenCalledWith(11);
    expect(queryClient.getQueryState(queryKeys.library(11))).toBeUndefined();
    expect(wrapper.findComponent(ConfirmDialog).props("open")).toBe(false);
    const toast = useToastStore(pinia);
    expect(toast.toasts.map((item) => item.message)).toContain("媒体库已删除");
  });

  it("requires the library name before deleting a library with series", async () => {
    const { wrapper } = await mountPage();
    await wrapper.get('[data-testid="library-delete-10"]').trigger("click");
    await flushPromises();

    expect(dialogButtons("删除")[0]!.disabled).toBe(true);
    await typeConfirmation("剧集库");
    expect(dialogButtons("删除")[0]!.disabled).toBe(false);

    dialogButtons("删除")[0]!.click();
    await flushPromises();
    expect(librariesApi.deleteLibrary).toHaveBeenCalledWith(10);
  });

  it("shows a dash for source names when the sources query fails", async () => {
    vi.mocked(sourcesApi.listSources).mockRejectedValue(new AppError(50002, "媒体源操作失败", 502));
    const { wrapper } = await mountPage();

    expect(wrapper.text()).toContain("剧集库");
    expect(wrapper.text()).toContain("—");
  });

  it("shows an error state and retries the libraries query", async () => {
    vi.mocked(librariesApi.listLibraries).mockRejectedValue(
      new AppError(50002, "媒体库读取失败", 502),
    );
    const { wrapper } = await mountPage();

    expect(wrapper.text()).toContain("媒体库读取失败");
    const retry = wrapper.findAll("button").find((button) => button.text() === "重试");
    expect(retry).toBeTruthy();
    await retry!.trigger("click");
    await flushPromises();
    expect(librariesApi.listLibraries).toHaveBeenCalledTimes(2);
  });

  it("keeps the dialog open and shows a delete error", async () => {
    vi.mocked(librariesApi.deleteLibrary).mockRejectedValue(
      new AppError(40901, "媒体库仍被引用", 409),
    );
    const { wrapper } = await mountPage();
    await wrapper.get('[data-testid="library-delete-11"]').trigger("click");
    await flushPromises();

    dialogButtons("删除")[0]!.click();
    await flushPromises();

    expect(document.body.textContent).toContain("媒体库仍被引用");
    expect(wrapper.findComponent(ConfirmDialog).props("open")).toBe(true);
  });
});
