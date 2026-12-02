import { QueryClient, VueQueryPlugin } from "@tanstack/vue-query";
import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { nextTick, type App } from "vue";
import { createMemoryHistory, createRouter } from "vue-router";
import { describe, expect, it, vi } from "vitest";
import ScanDialog from "@/components/libraries/ScanDialog.vue";
import ScanAction from "@/components/shell/ScanAction.vue";
import type { Library } from "@/domain/library";
import { i18n } from "@/i18n";

vi.mock("@/api/libraries", () => ({ listLibraries: vi.fn() }));
vi.mock("@/api/tasks", () => ({ scanLibrary: vi.fn() }));

const librariesApi = await import("@/api/libraries");

const library = {
  id: 1,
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
} as Library;

const movieLibrary = { ...library, id: 2, name: "电影库", media_type: "movie" } as Library;

async function mountAction(libraries: Library[]) {
  vi.mocked(librariesApi.listLibraries).mockResolvedValue(libraries);

  const pinia = createPinia();
  setActivePinia(pinia);
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/", name: "dashboard", component: { template: "<div />" } },
      { path: "/libraries", name: "libraries", component: { template: "<div />" } },
      { path: "/libraries/new", name: "libraryNew", component: { template: "<div />" } },
    ],
  });
  await router.push("/");
  await router.isReady();
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  const queryPlugin = {
    install(app: App) {
      app.use(VueQueryPlugin, { queryClient });
    },
  };
  const wrapper = mount(ScanAction, {
    global: { plugins: [pinia, i18n, router, queryPlugin] },
    attachTo: document.body,
  });
  await flushPromises();
  return { wrapper, router };
}

describe("ScanAction", () => {
  it("navigates to the wizard when no library exists", async () => {
    const { wrapper, router } = await mountAction([]);

    await wrapper.get('[data-testid="global-scan"]').trigger("click");
    await flushPromises();

    expect(router.currentRoute.value.name).toBe("libraryNew");
    wrapper.unmount();
  });

  it("opens the scan dialog directly for a single library", async () => {
    const { wrapper } = await mountAction([library]);

    await wrapper.get('[data-testid="global-scan"]').trigger("click");
    await flushPromises();

    const dialog = wrapper.findComponent(ScanDialog);
    expect(dialog.exists()).toBe(true);
    expect(dialog.props("open")).toBe(true);
    expect(dialog.props("library")).toMatchObject({ id: 1 });
    wrapper.unmount();
  });

  it("lists libraries when several exist", async () => {
    const { wrapper } = await mountAction([library, movieLibrary]);

    await wrapper.get('[data-testid="global-scan"]').trigger("click");
    await flushPromises();

    const picker = wrapper.get('[data-testid="scan-picker"]');
    expect(picker.text()).toContain("电影库");

    const button = picker
      .findAll("button")
      .find((candidate) => candidate.text().includes("电影库"));
    expect(button).toBeTruthy();
    await button!.trigger("click");
    await flushPromises();

    expect(wrapper.findComponent(ScanDialog).props("library")).toMatchObject({ id: 2 });
    wrapper.unmount();
  });

  it("closes the picker when clicking outside", async () => {
    const { wrapper } = await mountAction([library, movieLibrary]);
    await wrapper.get('[data-testid="global-scan"]').trigger("click");
    expect(wrapper.find('[data-testid="scan-picker"]').exists()).toBe(true);

    document.dispatchEvent(new MouseEvent("pointerdown", { bubbles: true }));
    await nextTick();

    expect(wrapper.find('[data-testid="scan-picker"]').exists()).toBe(false);
    wrapper.unmount();
  });

  it("closes the picker on Escape and returns focus to the trigger", async () => {
    const { wrapper } = await mountAction([library, movieLibrary]);
    const trigger = wrapper.get('[data-testid="global-scan"]');
    await trigger.trigger("click");
    expect(wrapper.find('[data-testid="scan-picker"]').exists()).toBe(true);

    document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    await nextTick();

    expect(wrapper.find('[data-testid="scan-picker"]').exists()).toBe(false);
    expect(document.activeElement).toBe(trigger.element);
    wrapper.unmount();
  });
});
