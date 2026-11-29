import { QueryClient, VueQueryPlugin } from "@tanstack/vue-query";
import { flushPromises, mount } from "@vue/test-utils";
import { createMemoryHistory, createRouter } from "vue-router";
import { createPinia, setActivePinia } from "pinia";
import type { App } from "vue";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AppError } from "@/api/normalize";
import type { Library } from "@/domain/library";
import type { Source } from "@/domain/source";
import { i18n } from "@/i18n";
import LibraryWizardPage from "@/pages/LibraryWizardPage.vue";
import { useToastStore } from "@/stores/toast";

vi.mock("@/api/libraries", () => ({
  listLibraries: vi.fn(),
  createLibrary: vi.fn(),
}));

vi.mock("@/api/sources", () => ({
  listSources: vi.fn(),
}));

const librariesApi = await import("@/api/libraries");
const sourcesApi = await import("@/api/sources");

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
    checked_at_ms: 1,
    reason: null,
  },
  writable: true,
  last_checked_at_ms: 1,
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
  capabilities: { ...localSource.capabilities, driver: "openlist" },
};

const existingLibrary: Library = {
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

const createdLibrary: Library = { ...existingLibrary, id: 20, name: "剧集库" };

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
      { path: "/sources", name: "sources", component: { template: "<div />" } },
    ],
  });
  await router.push("/libraries/new");
  await router.isReady();
  const queryPlugin = {
    install(app: App) {
      app.use(VueQueryPlugin, { queryClient });
    },
  };
  const wrapper = mount(LibraryWizardPage, {
    global: { plugins: [i18n, pinia, router, queryPlugin] },
    attachTo: document.body,
  });
  await flushPromises();
  return { wrapper, pinia, router };
}

async function fillName(
  wrapper: Awaited<ReturnType<typeof mountPage>>["wrapper"],
  name = "剧集库",
) {
  await wrapper.get('[data-testid="wizard-name"] input').setValue(name);
}

async function next(wrapper: Awaited<ReturnType<typeof mountPage>>["wrapper"]) {
  await wrapper.get('[data-testid="wizard-next"]').trigger("click");
  await flushPromises();
}

async function selectSource(wrapper: Awaited<ReturnType<typeof mountPage>>["wrapper"], id = 1) {
  await wrapper.get('[data-testid="wizard-source"]').setValue(String(id));
  await flushPromises();
}

async function setRoot(wrapper: Awaited<ReturnType<typeof mountPage>>["wrapper"], path: string) {
  await wrapper.get('[data-testid="wizard-root-path"] input').setValue(path);
}

describe("LibraryWizardPage", () => {
  it("renders daisyUI steps", async () => {
    const { wrapper } = await mountPage();
    expect(wrapper.get('[data-testid="wizard-steps"]').classes()).toContain("steps");
    expect(wrapper.findAll(".step").length).toBeGreaterThanOrEqual(3);
  });

  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(sourcesApi.listSources).mockResolvedValue([localSource, openlistSource]);
    vi.mocked(librariesApi.listLibraries).mockResolvedValue([]);
    vi.mocked(librariesApi.createLibrary).mockResolvedValue(createdLibrary);
  });

  afterEach(() => {
    document.body.innerHTML = "";
  });

  it("blocks the wizard when no source exists", async () => {
    vi.mocked(sourcesApi.listSources).mockResolvedValue([]);
    const { wrapper } = await mountPage();

    expect(wrapper.text()).toContain("先添加媒体源端点");
    expect(wrapper.text()).toContain("去添加媒体源端点");
    expect(wrapper.find('[data-testid="wizard-next"]').exists()).toBe(false);
  });

  it("requires a name before step two", async () => {
    const { wrapper } = await mountPage();
    await next(wrapper);

    expect(wrapper.text()).toContain("请输入名称。");
    expect(wrapper.find('[data-testid="wizard-source"]').exists()).toBe(false);
  });

  it("shows media-type provider defaults", async () => {
    const { wrapper } = await mountPage();
    expect(wrapper.text()).toContain("TMDB");
    expect(wrapper.text()).toContain("无");

    await wrapper.get('[data-testid="wizard-media-type"] input[value="anime"]').setValue();
    expect(wrapper.text()).toContain("Bangumi");
    expect(wrapper.text()).toContain("Bangumi → TMDB");

    await wrapper.get('[data-testid="wizard-media-type"] input[value="movie"]').setValue();
    expect(wrapper.text()).toContain("无");
  });

  it("requires a source endpoint and an absolute root path", async () => {
    const { wrapper } = await mountPage();
    await fillName(wrapper);
    await next(wrapper);
    await next(wrapper);
    expect(wrapper.text()).toContain("请选择媒体源端点。");

    await selectSource(wrapper);
    await setRoot(wrapper, "srv/media/tv");
    await next(wrapper);
    expect(wrapper.text()).toContain("路径必须以 / 开头。");
  });

  it("shows root conflicts and disables creation", async () => {
    vi.mocked(librariesApi.listLibraries).mockResolvedValue([existingLibrary]);
    const { wrapper } = await mountPage();
    await fillName(wrapper);
    await next(wrapper);
    await selectSource(wrapper);
    await setRoot(wrapper, "/srv/media/tv");

    expect(wrapper.text()).toContain("根路径与已有媒体库重叠");
    expect(wrapper.text()).toContain("剧集库");

    await next(wrapper);
    expect(wrapper.get('[data-testid="wizard-create"]').attributes("disabled")).toBeDefined();
  });

  it("creates a library and navigates to its detail", async () => {
    const { wrapper, pinia, router } = await mountPage();
    await fillName(wrapper);
    await next(wrapper);
    await selectSource(wrapper);
    await setRoot(wrapper, "/srv/media/tv");
    await next(wrapper);

    const language = wrapper.get('[data-testid="wizard-language"] input');
    expect((language.element as HTMLInputElement).value).toBe("zh-CN");
    expect(wrapper.text()).toContain("预留");
    expect(wrapper.text()).toContain("使用库默认值");
    expect(
      (wrapper.get('[data-testid="wizard-auto-execute"]').element as HTMLInputElement).checked,
    ).toBe(false);

    await wrapper.get('[data-testid="wizard-create"]').trigger("click");
    await flushPromises();

    expect(librariesApi.createLibrary).toHaveBeenCalledWith({
      name: "剧集库",
      endpoint_id: 1,
      root_path: "/srv/media/tv",
      media_type: "tv",
      default_provider: "tmdb",
      provider_fallback: [],
      language: "zh-CN",
      execution_concurrency: 4,
      auto_execute: false,
    });
    expect(router.currentRoute.value.name).toBe("libraryDetail");
    expect(router.currentRoute.value.params.id).toBe("20");
    const toast = useToastStore(pinia);
    expect(toast.toasts.map((item) => item.message)).toContain("媒体库已创建");
  });

  it("shows a 40902 conflict and stays on the wizard", async () => {
    vi.mocked(librariesApi.createLibrary).mockRejectedValue(
      new AppError(40902, "库根路径与已有媒体库重叠", 409),
    );
    const { wrapper, router } = await mountPage();
    await fillName(wrapper);
    await next(wrapper);
    await selectSource(wrapper);
    await setRoot(wrapper, "/srv/media/tv");
    await next(wrapper);

    await wrapper.get('[data-testid="wizard-create"]').trigger("click");
    await flushPromises();

    expect(wrapper.text()).toContain("库根路径与已有媒体库重叠");
    expect(router.currentRoute.value.name).toBe("libraryNew");
  });

  it("shows backend root path errors on the root field and returns to step two", async () => {
    vi.mocked(librariesApi.createLibrary).mockRejectedValue(
      new AppError(40001, "媒体库根路径不存在或不是目录", 400),
    );
    const { wrapper } = await mountPage();
    await fillName(wrapper);
    await next(wrapper);
    await selectSource(wrapper);
    await setRoot(wrapper, "/srv/media/tv");
    await next(wrapper);

    await wrapper.get('[data-testid="wizard-create"]').trigger("click");
    await flushPromises();

    expect(wrapper.text()).toContain("媒体库根路径不存在或不是目录");
    expect(wrapper.find('[data-testid="wizard-root-path"]').exists()).toBe(true);
  });

  it("keeps values when going back", async () => {
    const { wrapper } = await mountPage();
    await fillName(wrapper, "保留库名");
    await next(wrapper);
    await wrapper.get('[data-testid="wizard-back"]').trigger("click");
    await flushPromises();

    const name = wrapper.get('[data-testid="wizard-name"] input').element as HTMLInputElement;
    expect(name.value).toBe("保留库名");
  });
});
