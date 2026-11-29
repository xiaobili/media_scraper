import { QueryClient, VueQueryPlugin } from "@tanstack/vue-query";
import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import type { App } from "vue";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AppError } from "@/api/normalize";
import { queryKeys } from "@/api/query-keys";
import ConfirmDialog from "@/components/base/ConfirmDialog.vue";
import PreflightDialog from "@/components/sources/PreflightDialog.vue";
import SourceFormDrawer from "@/components/sources/SourceFormDrawer.vue";
import type { Library } from "@/domain/library";
import type { Source } from "@/domain/source";
import { i18n } from "@/i18n";
import SourcesPage from "@/pages/SourcesPage.vue";
import { useToastStore } from "@/stores/toast";

vi.mock("@/api/sources", () => ({
  listSources: vi.fn(),
  createSource: vi.fn(),
  updateSource: vi.fn(),
  deleteSource: vi.fn(),
  testSource: vi.fn(),
  preflightSource: vi.fn(),
}));

vi.mock("@/api/libraries", () => ({
  listLibraries: vi.fn(),
}));

const sourcesApi = await import("@/api/sources");
const librariesApi = await import("@/api/libraries");

const localSource: Source = {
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
    checked_at_ms: Date.now() - 5 * 60_000,
    reason: null,
  },
  writable: true,
  last_checked_at_ms: Date.now() - 5 * 60_000,
  last_error: null,
  created_at_ms: 1,
  updated_at_ms: 1,
};

const openlistSource: Source = {
  ...localSource,
  id: 2,
  name: "OpenList 主",
  type: "openlist",
  base_path: null,
  base_url: "http://127.0.0.1:5244",
  capabilities: {
    ...localSource.capabilities,
    driver: "openlist",
  },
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
};

async function mountPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  const pinia = createPinia();
  setActivePinia(pinia);
  const queryPlugin = {
    install(app: App) {
      app.use(VueQueryPlugin, { queryClient });
    },
  };
  const wrapper = mount(SourcesPage, {
    global: { plugins: [i18n, pinia, queryPlugin] },
    attachTo: document.body,
  });
  await flushPromises();
  return { wrapper, pinia, queryClient };
}

function dialogButtons(text: string): HTMLButtonElement[] {
  const dialog = document.querySelector('[role="alertdialog"]');
  if (!dialog) return [];
  return Array.from(dialog.querySelectorAll("button")).filter((button) =>
    button.textContent?.includes(text),
  );
}

describe("SourcesPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(sourcesApi.listSources).mockResolvedValue([localSource, openlistSource]);
    vi.mocked(librariesApi.listLibraries).mockResolvedValue([library]);
    vi.mocked(sourcesApi.testSource).mockResolvedValue({
      ok: true,
      message: "本地目录可访问",
      capabilities: localSource.capabilities,
    });
    vi.mocked(sourcesApi.deleteSource).mockResolvedValue(undefined);
  });

  afterEach(() => {
    document.body.innerHTML = "";
  });

  it("renders labeled source cards with paths, capabilities and status", async () => {
    const longEndpoint = "https://media.example/library/with/a/long/endpoint/address";
    vi.mocked(sourcesApi.listSources).mockResolvedValue([
      { ...openlistSource, base_url: longEndpoint },
      localSource,
    ]);
    const { wrapper } = await mountPage();

    expect(wrapper.find("table").exists()).toBe(false);
    const card = wrapper.get('[data-testid="source-card-2"]');
    expect(card.text()).toContain("OpenList 主");
    expect(card.text()).toContain("类型");
    expect(card.text()).toContain("OpenList");
    expect(card.text()).toContain("地址");
    expect(card.get('[data-testid="path-text"]').attributes("title")).toBe(longEndpoint);
    expect(card.get('[data-testid="path-copy"]').attributes("aria-label")).toBe(
      `复制 ${longEndpoint}`,
    );
    expect(card.text()).toContain("能力");
    expect(card.text()).toContain("列出");
    expect(card.text()).toContain("上传");
    expect(card.findAll(".source-status")).toHaveLength(1);
    expect(card.get('.source-status [data-tone="success"]').text()).toContain("可写");
    expect(card.text()).toContain("最后检测");
    expect(card.text()).toContain("5 分钟前");
  });

  it("shows an empty state with an add action", async () => {
    vi.mocked(sourcesApi.listSources).mockResolvedValue([]);
    vi.mocked(librariesApi.listLibraries).mockResolvedValue([]);
    const { wrapper } = await mountPage();

    expect(wrapper.text()).toContain("还没有媒体源端点");
    expect(wrapper.get('[data-testid="source-add"]')).toBeTruthy();
  });

  it("opens the create drawer and tests the saved source", async () => {
    const { wrapper, pinia } = await mountPage();
    await wrapper.get('[data-testid="source-add"]').trigger("click");

    const drawer = wrapper.findComponent(SourceFormDrawer);
    expect(drawer.props("open")).toBe(true);
    drawer.vm.$emit("saved", localSource);
    await flushPromises();

    expect(sourcesApi.testSource).toHaveBeenCalledWith(1);
    const toast = useToastStore(pinia);
    expect(toast.toasts.map((item) => item.message)).toContain("媒体源端点已创建");
    expect(toast.toasts.map((item) => item.message)).toContain("本地目录可访问");
  });

  it("passes the edited source into the drawer", async () => {
    const { wrapper } = await mountPage();
    await wrapper.get('[data-testid="source-edit-1"]').trigger("click");

    const drawer = wrapper.findComponent(SourceFormDrawer);
    expect(drawer.props("open")).toBe(true);
    expect(drawer.props("source")).toMatchObject({ id: 1, name: "本地 NAS" });
  });

  it("tests a single source and shows the result", async () => {
    const { wrapper, pinia } = await mountPage();
    await wrapper.get('[data-testid="source-test-1"]').trigger("click");
    await flushPromises();

    expect(sourcesApi.testSource).toHaveBeenCalledWith(1);
    const toast = useToastStore(pinia);
    expect(toast.toasts.map((item) => item.message)).toContain("本地目录可访问");
  });

  it("refreshes every source status serially", async () => {
    const { wrapper, pinia } = await mountPage();
    await wrapper.get('[data-testid="source-refresh"]').trigger("click");
    await flushPromises();

    expect(sourcesApi.testSource).toHaveBeenCalledTimes(2);
    expect(sourcesApi.testSource).toHaveBeenNthCalledWith(1, 1);
    expect(sourcesApi.testSource).toHaveBeenNthCalledWith(2, 2);
    const toast = useToastStore(pinia);
    expect(toast.toasts.map((item) => item.message)).toContain("状态已刷新");
  });

  it("counts connection failures returned as ok:false in the refresh summary", async () => {
    vi.mocked(sourcesApi.testSource)
      .mockResolvedValueOnce({
        ok: false,
        message: "基础目录不存在、不是目录或不可读",
        capabilities: { ...localSource.capabilities, can_list: false },
      })
      .mockResolvedValueOnce({
        ok: true,
        message: "OpenList 可访问",
        capabilities: openlistSource.capabilities,
      });
    const { wrapper, pinia } = await mountPage();
    await wrapper.get('[data-testid="source-refresh"]').trigger("click");
    await flushPromises();

    const toast = useToastStore(pinia);
    expect(toast.toasts.map((item) => item.message)).toContain("1 个端点连接失败");
  });

  it("invalidates cached library details when a source test changes their writability", async () => {
    const { wrapper, queryClient } = await mountPage();
    queryClient.setQueryData(queryKeys.library(10), library);
    expect(queryClient.getQueryState(queryKeys.library(10))?.isInvalidated).toBe(false);

    await wrapper.get('[data-testid="source-test-1"]').trigger("click");
    await flushPromises();

    expect(queryClient.getQueryState(queryKeys.library(10))?.isInvalidated).toBe(true);
  });

  it("passes the referencing library roots into the preflight dialog", async () => {
    const { wrapper } = await mountPage();
    await wrapper.get('[data-testid="source-preflight-1"]').trigger("click");

    const dialog = wrapper.findComponent(PreflightDialog);
    expect(dialog.props("source")).toMatchObject({ id: 1 });
    expect(dialog.props("libraryRoots")).toEqual(["/srv/media/tv"]);
  });

  it("lists referencing libraries and disables deletion", async () => {
    const { wrapper } = await mountPage();
    await wrapper.get('[data-testid="source-delete-1"]').trigger("click");
    await flushPromises();

    const dialog = wrapper.findComponent(ConfirmDialog);
    expect(dialog.props("open")).toBe(true);
    expect(dialog.props("confirmDisabled")).toBe(true);
    expect(document.body.textContent).toContain("剧集库");
    expect(dialogButtons("删除")).toHaveLength(1);
    expect(dialogButtons("删除")[0]!.disabled).toBe(true);
  });

  it("deletes an unreferenced source", async () => {
    const { wrapper, pinia } = await mountPage();
    await wrapper.get('[data-testid="source-delete-2"]').trigger("click");
    await flushPromises();

    dialogButtons("删除")[0]!.click();
    await flushPromises();

    expect(sourcesApi.deleteSource).toHaveBeenCalledWith(2);
    expect(wrapper.findComponent(ConfirmDialog).props("open")).toBe(false);
    const toast = useToastStore(pinia);
    expect(toast.toasts.map((item) => item.message)).toContain("媒体源端点已删除");
  });

  it("keeps the dialog open and shows a 40901 error", async () => {
    vi.mocked(sourcesApi.deleteSource).mockRejectedValue(
      new AppError(40901, "媒体源端点仍被媒体库引用", 409),
    );
    const { wrapper } = await mountPage();
    await wrapper.get('[data-testid="source-delete-2"]').trigger("click");
    await flushPromises();

    dialogButtons("删除")[0]!.click();
    await flushPromises();

    expect(document.body.textContent).toContain("媒体源端点仍被媒体库引用");
    expect(wrapper.findComponent(ConfirmDialog).props("open")).toBe(true);
  });

  it("shows an error state and retries the query", async () => {
    vi.mocked(sourcesApi.listSources).mockRejectedValue(new AppError(50002, "媒体源操作失败", 502));
    const { wrapper } = await mountPage();

    expect(wrapper.text()).toContain("媒体源操作失败");
    const retry = wrapper.findAll("button").find((button) => button.text() === "重试");
    expect(retry).toBeTruthy();
    await retry!.trigger("click");
    await flushPromises();
    expect(sourcesApi.listSources).toHaveBeenCalledTimes(2);
  });
});
