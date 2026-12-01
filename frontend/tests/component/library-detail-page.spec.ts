import { QueryClient, VueQueryPlugin } from "@tanstack/vue-query";
import { flushPromises, mount } from "@vue/test-utils";
import { createMemoryHistory, createRouter } from "vue-router";
import { createPinia, setActivePinia } from "pinia";
import type { App } from "vue";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AppError } from "@/api/normalize";
import { queryKeys } from "@/api/query-keys";
import ConfirmDialog from "@/components/base/ConfirmDialog.vue";
import LibrarySettingsDrawer from "@/components/libraries/LibrarySettingsDrawer.vue";
import ScanDialog from "@/components/libraries/ScanDialog.vue";
import SeriesTable from "@/components/media/SeriesTable.vue";
import type { Library } from "@/domain/library";
import type { PlanSummary } from "@/domain/plan";
import type { Series } from "@/domain/series";
import type { Source } from "@/domain/source";
import type { Task, TaskSummary } from "@/domain/task";
import { i18n } from "@/i18n";
import LibraryDetailPage from "@/pages/LibraryDetailPage.vue";
import { useToastStore } from "@/stores/toast";

vi.mock("@/api/libraries", () => ({
  getLibrary: vi.fn(),
  updateLibrary: vi.fn(),
  deleteLibrary: vi.fn(),
}));

vi.mock("@/api/sources", () => ({
  listSources: vi.fn(),
}));

vi.mock("@/api/tasks", () => ({
  listTasks: vi.fn(),
  scanLibrary: vi.fn(),
  getTask: vi.fn(),
}));

vi.mock("@/api/plans", () => ({
  listPlanSummaries: vi.fn(),
  createPlan: vi.fn(),
}));

vi.mock("@/api/series", () => ({
  matchLibrary: vi.fn(),
  listSeries: vi.fn(),
  getSeries: vi.fn(),
  listSeriesFiles: vi.fn(),
  scrapeSeries: vi.fn(),
  clearSeriesMatch: vi.fn(),
  ignoreSeries: vi.fn(),
  unignoreSeries: vi.fn(),
}));

const librariesApi = await import("@/api/libraries");
const sourcesApi = await import("@/api/sources");
const tasksApi = await import("@/api/tasks");
const plansApi = await import("@/api/plans");
const seriesApi = await import("@/api/series");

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
  writable: false,
  effective_writable: false,
  read_only_reason: "驱动只读",
  stats: { series: 5, episodes: 20, unrecognized: 2, review_pending: 3, missing_files: 1 },
  last_scan_at_ms: Date.now() - 5 * 60_000,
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

const task: TaskSummary = {
  id: 7,
  type: "scan",
  status: "running",
  progress: 0.5,
  counts: { done: 5, total: 10 },
  created_at_ms: Date.now() - 60_000,
};

const scanTask: Task = {
  id: 11,
  type: "scan",
  library_id: 10,
  plan_id: null,
  retry_of_task_id: null,
  status: "pending",
  progress: 0,
  counts: {},
  params: { full: false },
  result: null,
  error_code: null,
  error_message: null,
  cancel_requested: false,
  created_at_ms: 1,
  started_at_ms: null,
  finished_at_ms: null,
};

const planTask: Task = {
  id: 12,
  type: "plan",
  library_id: 10,
  plan_id: null,
  retry_of_task_id: null,
  status: "pending",
  progress: 0,
  counts: {},
  params: { mode: "archive" },
  result: null,
  error_code: null,
  error_message: null,
  cancel_requested: false,
  created_at_ms: 1,
  started_at_ms: null,
  finished_at_ms: null,
};

const plan: PlanSummary = {
  id: 42,
  library_id: 10,
  kind: "apply",
  mode: "archive",
  status: "confirmed",
  undo_of_plan_id: null,
  summary: { items: 128 },
  created_at_ms: Date.now() - 2 * 60_000,
  confirmed_at_ms: null,
  executed_at_ms: null,
  undone_at_ms: null,
};

const series: Series = {
  id: 7,
  library_id: 10,
  folder_path: "/srv/media/tv/Show",
  parsed_title: "Show",
  parsed_year: 2020,
  media_type: "tv",
  provider: "tmdb",
  provider_subject_id: "100",
  match_state: "low_confidence",
  confidence: 0.62,
  locked: false,
  title: null,
  original_title: null,
  overview: null,
  premiered_date: null,
  status: null,
  rating: null,
  votes: null,
  genres: [],
  studios: [],
  external_ids: {},
  poster_url: null,
  fanart_url: null,
  total_seasons: 5,
  total_episodes: 62,
  last_scraped_at_ms: Date.now() - 60_000,
  seasons: [],
};

async function mountPage(path = "/libraries/10") {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  const pinia = createPinia();
  setActivePinia(pinia);
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/libraries/:id", name: "libraryDetail", component: { template: "<div />" } },
      { path: "/libraries/:id/review", name: "review", component: { template: "<div />" } },
      { path: "/libraries", name: "libraries", component: { template: "<div />" } },
      { path: "/plans", name: "plans", component: { template: "<div />" } },
      { path: "/plans/:id", name: "planDetail", component: { template: "<div />" } },
    ],
  });
  await router.push(path);
  await router.isReady();
  const queryPlugin = {
    install(app: App) {
      app.use(VueQueryPlugin, { queryClient });
    },
  };
  const wrapper = mount(LibraryDetailPage, {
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

describe("LibraryDetailPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(librariesApi.getLibrary).mockResolvedValue(library);
    vi.mocked(sourcesApi.listSources).mockResolvedValue([source]);
    vi.mocked(tasksApi.listTasks).mockImplementation(async (filters = {}) => {
      if (filters.status === "running") {
        return { items: [], total: 0, page: 1, page_size: 1 };
      }
      return { items: [task], total: 1, page: 1, page_size: 5 };
    });
    vi.mocked(seriesApi.matchLibrary).mockResolvedValue(scanTask);
    vi.mocked(seriesApi.listSeries).mockResolvedValue({
      items: [series],
      total: 1,
      page: 1,
      page_size: 50,
    });
    vi.mocked(seriesApi.getSeries).mockResolvedValue(series);
    vi.mocked(seriesApi.listSeriesFiles).mockResolvedValue([]);
    vi.mocked(seriesApi.scrapeSeries).mockResolvedValue(scanTask);
    vi.mocked(seriesApi.clearSeriesMatch).mockResolvedValue(series);
    vi.mocked(seriesApi.ignoreSeries).mockResolvedValue({
      ...series,
      match_state: "ignored",
    });
    vi.mocked(seriesApi.unignoreSeries).mockResolvedValue(series);
    vi.mocked(plansApi.listPlanSummaries).mockResolvedValue({
      items: [plan],
      total: 1,
      page: 1,
      page_size: 3,
    });
    vi.mocked(plansApi.createPlan).mockResolvedValue(planTask);
    vi.mocked(tasksApi.getTask).mockResolvedValue({
      ...planTask,
      status: "succeeded",
      result: { plan_id: 42 },
    });
    vi.mocked(librariesApi.updateLibrary).mockResolvedValue(library);
    vi.mocked(librariesApi.deleteLibrary).mockResolvedValue(undefined);
  });

  afterEach(() => {
    document.body.innerHTML = "";
  });

  it("renders the header, stats and read-only banner", async () => {
    const { wrapper } = await mountPage();

    const text = wrapper.text();
    expect(text).toContain("剧集库");
    expect(text).toContain("本地 NAS");
    expect(text).toContain("/srv/media/tv");
    expect(text).toContain("TMDB");
    expect(text).toContain("zh-CN");
    expect(text).toContain("5 分钟前");
    expect(text).toContain("只读");
    expect(text).toContain("驱动只读");
    expect(text).toContain("只读媒体库");
    expect(text).toContain("5");
    expect(text).toContain("20");
  });

  it("hides the read-only banner for writable libraries", async () => {
    vi.mocked(librariesApi.getLibrary).mockResolvedValue({
      ...library,
      writable: true,
      effective_writable: true,
      read_only_reason: null,
    });
    const { wrapper } = await mountPage();

    expect(wrapper.text()).not.toContain("只读媒体库");
  });

  it("shows a skeleton while the library is pending", async () => {
    vi.mocked(librariesApi.getLibrary).mockReturnValue(new Promise(() => {}));
    const { wrapper } = await mountPage();

    expect(wrapper.find('[data-testid="library-skeleton"]').exists()).toBe(true);
  });

  it("renders recent tasks and plans", async () => {
    const { wrapper } = await mountPage();

    expect(wrapper.text()).toContain("扫描");
    expect(wrapper.text()).toContain("进行中");
    expect(wrapper.text()).toContain("50%");
    expect(wrapper.text()).toContain("5 / 10");
    expect(wrapper.text()).toContain("#42");
    expect(wrapper.text()).toContain("整理归档");
    expect(wrapper.text()).toContain("已确认");
    expect(wrapper.text()).toContain("128");
    const headers = wrapper
      .findAll("thead")
      .map((table) => table.text())
      .join(" ");
    expect(headers).toContain("进度");
    expect(headers).toContain("条目");
    expect(headers).toContain("创建时间");
  });

  it("shows empty recent task and plan states", async () => {
    vi.mocked(tasksApi.listTasks).mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 5,
    });
    vi.mocked(plansApi.listPlanSummaries).mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 3,
    });
    const { wrapper } = await mountPage();

    expect(wrapper.text()).toContain("本库还没有任务");
    expect(wrapper.text()).toContain("本库还没有执行计划");
  });

  it("opens the review workbench from the header", async () => {
    const { wrapper, router } = await mountPage();
    await wrapper.get('[data-testid="library-review"]').trigger("click");
    await flushPromises();
    expect(router.currentRoute.value.fullPath).toBe("/libraries/10/review");
  });

  it("opens the scan dialog and invalidates task and library queries", async () => {
    const { wrapper, queryClient } = await mountPage();
    const invalidate = vi.spyOn(queryClient, "invalidateQueries");

    await wrapper.get('[data-testid="library-scan"]').trigger("click");
    const dialog = wrapper.findComponent(ScanDialog);
    expect(dialog.props("open")).toBe(true);
    expect(dialog.props("library")).toMatchObject({ id: 10 });

    dialog.vm.$emit("started", scanTask);
    await flushPromises();

    expect(dialog.props("open")).toBe(false);
    expect(invalidate).toHaveBeenCalledWith({ queryKey: queryKeys.tasksRoot });
    expect(invalidate).toHaveBeenCalledWith({ queryKey: queryKeys.library(10) });
    expect(invalidate).toHaveBeenCalledWith({ queryKey: queryKeys.libraries });
  });

  it("opens the settings drawer and updates the library", async () => {
    const { wrapper, pinia } = await mountPage();
    await wrapper.get('[data-testid="library-edit"]').trigger("click");

    const drawer = wrapper.findComponent(LibrarySettingsDrawer);
    expect(drawer.props("library")).toMatchObject({ id: 10 });
    drawer.vm.$emit("saved", library);
    await flushPromises();

    const toast = useToastStore(pinia);
    expect(toast.toasts.map((item) => item.message)).toContain("媒体库已更新");
  });

  it("deletes the library after confirming its name", async () => {
    const { wrapper, pinia, router, queryClient } = await mountPage();
    expect(queryClient.getQueryState(queryKeys.library(10))).toBeTruthy();
    await wrapper.get('[data-testid="library-delete"]').trigger("click");
    await flushPromises();

    const dialog = wrapper
      .findAllComponents(ConfirmDialog)
      .find((component) => component.props("requireText") === "剧集库")!;
    expect(dialog.props("requireText")).toBe("剧集库");
    expect(dialogButtons("删除")[0]!.disabled).toBe(true);
    await typeConfirmation("剧集库");
    expect(dialogButtons("删除")[0]!.disabled).toBe(false);
    dialogButtons("删除")[0]!.click();
    await flushPromises();

    expect(librariesApi.deleteLibrary).toHaveBeenCalledWith(10, {
      keepOldArtifacts: false,
    });
    expect(router.currentRoute.value.name).toBe("libraries");
    expect(queryClient.getQueryState(queryKeys.library(10))).toBeUndefined();
    const toast = useToastStore(pinia);
    expect(toast.toasts.map((item) => item.message)).toContain("媒体库已删除");
  });

  it("shows a not-found error", async () => {
    vi.mocked(librariesApi.getLibrary).mockRejectedValue(new AppError(40401, "媒体库不存在", 404));
    const { wrapper } = await mountPage();

    expect(wrapper.text()).toContain("媒体库不存在");
  });

  it("shows a delete error in the confirmation dialog", async () => {
    vi.mocked(librariesApi.deleteLibrary).mockRejectedValue(new AppError(49999, "删除失败", 500));
    const { wrapper } = await mountPage();
    await wrapper.get('[data-testid="library-delete"]').trigger("click");
    await flushPromises();
    await typeConfirmation("剧集库");
    dialogButtons("删除")[0]!.click();
    await flushPromises();
    expect(document.body.textContent).toContain("删除失败");
  });

  it("retries a failed library query", async () => {
    vi.mocked(librariesApi.getLibrary).mockRejectedValue(
      new AppError(50002, "媒体源操作失败", 502),
    );
    const { wrapper } = await mountPage();

    expect(wrapper.text()).toContain("媒体源操作失败");
    const retry = wrapper.findAll("button").find((button) => button.text() === "重试");
    expect(retry).toBeTruthy();
    await retry!.trigger("click");
    await flushPromises();
    expect(librariesApi.getLibrary).toHaveBeenCalledTimes(2);
  });

  it("offers generate and all-plans entries in the recent plans section", async () => {
    const { wrapper } = await mountPage();
    expect(wrapper.find('[data-testid="library-generate-plan"]').exists()).toBe(true);
    expect(wrapper.get('[data-testid="library-all-plans"]').attributes("href")).toBe(
      "/plans?library_id=10",
    );
  });

  it("opens the generate dialog from ?plan=new", async () => {
    await mountPage("/libraries/10?plan=new");
    expect(document.querySelector('[data-testid="plan-create-form"]')).not.toBeNull();
  });

  it("opens the scan dialog from ?scan=new and strips the query", async () => {
    const { wrapper, router } = await mountPage("/libraries/10?scan=new");
    expect(wrapper.findComponent(ScanDialog).props("open")).toBe(true);
    expect(router.currentRoute.value.query.scan).toBeUndefined();
  });

  it("starts generation and navigates to the new plan", async () => {
    const { wrapper, router } = await mountPage();
    await wrapper.get('[data-testid="library-generate-plan"]').trigger("click");
    const form = document.querySelector<HTMLFormElement>('[data-testid="plan-create-form"]')!;
    form.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
    await flushPromises();
    await vi.waitFor(() => expect(router.currentRoute.value.name).toBe("planDetail"));
  });

  it("renders six tabs with overview active by default", async () => {
    const { wrapper } = await mountPage();
    expect(wrapper.find('[data-testid="library-tabs"]').exists()).toBe(true);
    expect(wrapper.findAll('[role="tab"]')).toHaveLength(6);
    expect(wrapper.find('[data-testid="library-overview-tab"]').exists()).toBe(true);
  });

  it("syncs the active tab to the URL and back to overview", async () => {
    const { wrapper, router } = await mountPage();
    await wrapper.get('[data-testid="library-tab-danger"]').trigger("click");
    await flushPromises();
    expect(router.currentRoute.value.query.tab).toBe("danger");
    expect(wrapper.find('[data-testid="danger-zone"]').exists()).toBe(true);

    await wrapper.get('[data-testid="library-tab-overview"]').trigger("click");
    await flushPromises();
    expect(router.currentRoute.value.query.tab).toBeUndefined();
    expect(wrapper.find('[data-testid="library-overview-tab"]').exists()).toBe(true);
  });

  it("opens the plans tab directly from the URL", async () => {
    vi.mocked(plansApi.listPlanSummaries).mockResolvedValue({
      items: [plan],
      total: 1,
      page: 1,
      page_size: 100,
    });
    const { wrapper } = await mountPage("/libraries/10?tab=plans");
    expect(wrapper.find('[data-testid="library-plans-tab"]').exists()).toBe(true);
    expect(wrapper.text()).toContain("#42");
  });

  it("shows an error state in the plans tab", async () => {
    vi.mocked(plansApi.listPlanSummaries).mockRejectedValue(
      new AppError(49999, "计划读取失败", 500),
    );
    const { wrapper } = await mountPage("/libraries/10?tab=plans");
    expect(wrapper.text()).toContain("计划读取失败");
  });

  it("starts auto-match after confirmation", async () => {
    const { wrapper, pinia } = await mountPage();
    await wrapper.get('[data-testid="library-auto-match"]').trigger("click");
    await flushPromises();

    const confirm = document.querySelector<HTMLButtonElement>("[data-testid='confirm-auto-match']");
    expect(confirm).not.toBeNull();
    confirm!.click();
    await flushPromises();

    expect(seriesApi.matchLibrary).toHaveBeenCalledWith(10);
    const toast = useToastStore(pinia);
    expect(toast.toasts.map((item) => item.message)).toContain("自动匹配任务已创建");
  });

  it("disables deletion in the danger zone while a task is running", async () => {
    vi.mocked(tasksApi.listTasks).mockImplementation(async (filters = {}) => {
      if (filters.status === "running") {
        return { items: [task], total: 1, page: 1, page_size: 1 };
      }
      return { items: [task], total: 1, page: 1, page_size: 5 };
    });
    const { wrapper } = await mountPage("/libraries/10?tab=danger");

    const button = wrapper.get('[data-testid="danger-delete"]');
    expect(button.attributes("disabled")).toBeDefined();
    expect(wrapper.text()).toContain("有运行中的任务");
  });

  it("keeps scan, auto-match and generate available on a read-only library", async () => {
    const { wrapper } = await mountPage();
    expect(wrapper.get('[data-testid="library-scan"]').attributes("disabled")).toBeUndefined();
    expect(
      wrapper.get('[data-testid="library-auto-match"]').attributes("disabled"),
    ).toBeUndefined();
    expect(
      wrapper.get('[data-testid="library-generate-plan"]').attributes("disabled"),
    ).toBeUndefined();
  });

  it("passes URL filters to the series query", async () => {
    await mountPage("/libraries/10?tab=series&state=locked&q=Show&page=2&page_size=100");

    expect(seriesApi.listSeries).toHaveBeenCalledWith(
      10,
      { state: "locked", q: "Show", page: 2, page_size: 100 },
      expect.objectContaining({ signal: expect.anything() }),
    );
  });

  it("opens the series drawer and loads files", async () => {
    const { wrapper } = await mountPage("/libraries/10?tab=series");
    await wrapper.get('[data-testid="series-table-row-7"]').trigger("click");
    await flushPromises();

    expect(seriesApi.getSeries).toHaveBeenCalledWith(
      7,
      expect.objectContaining({ signal: expect.anything() }),
    );
    expect(seriesApi.listSeriesFiles).toHaveBeenCalledWith(
      7,
      expect.objectContaining({ signal: expect.anything() }),
    );
    expect(document.querySelector('[data-testid="detail-tab-files"]')).not.toBeNull();
    expect(document.body.textContent).toContain("Show");
  });

  it("resets page and closes the drawer when a filter changes", async () => {
    const { wrapper, router } = await mountPage("/libraries/10?tab=series&page=2&series=7");
    const table = wrapper.findComponent(SeriesTable);
    table.vm.$emit("change", { state: "locked", page: 1 });
    await flushPromises();

    expect(router.currentRoute.value.query).toMatchObject({
      tab: "series",
      state: "locked",
    });
    expect(router.currentRoute.value.query.page).toBeUndefined();
    expect(router.currentRoute.value.query.series).toBeUndefined();
  });

  it("keeps the drawer when only the page changes", async () => {
    const { wrapper, router } = await mountPage("/libraries/10?tab=series&series=7");
    const table = wrapper.findComponent(SeriesTable);
    table.vm.$emit("change", { page: 2 });
    await flushPromises();

    expect(router.currentRoute.value.query.page).toBe("2");
    expect(router.currentRoute.value.query.series).toBe("7");
  });

  it("shows the empty and error states in the series tab", async () => {
    vi.mocked(seriesApi.listSeries).mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 50,
    });
    const { wrapper } = await mountPage("/libraries/10?tab=series");
    expect(wrapper.text()).toContain("还没有剧集");

    vi.mocked(seriesApi.listSeries).mockRejectedValue(new AppError(50002, "媒体源操作失败", 502));
    const second = await mountPage("/libraries/10?tab=series");
    expect(second.wrapper.text()).toContain("媒体源操作失败");
  });

  it("keeps series actions available on a read-only library", async () => {
    const { wrapper } = await mountPage("/libraries/10?tab=series");
    await wrapper.get('[data-testid="series-table-row-7"]').trigger("click");
    await flushPromises();

    const scrape = document.querySelector<HTMLButtonElement>('[data-testid="detail-scrape"]')!;
    const clear = document.querySelector<HTMLButtonElement>('[data-testid="detail-clear"]')!;
    const ignore = document.querySelector<HTMLButtonElement>('[data-testid="detail-ignore"]')!;
    expect(scrape.disabled).toBe(false);
    expect(clear.disabled).toBe(false);
    expect(ignore.disabled).toBe(false);
  });

  it("renders the exclusions editor in its tab", async () => {
    const { wrapper } = await mountPage("/libraries/10?tab=exclusions");
    expect(wrapper.find('[data-testid="exclusions-editor"]').exists()).toBe(true);
    expect(wrapper.find('[data-testid="exclusions-save"]').exists()).toBe(true);
    expect(wrapper.text()).toContain("未自定义时使用默认规则");
  });

  it("renders the template editor in its tab", async () => {
    const { wrapper } = await mountPage("/libraries/10?tab=templates");
    expect(wrapper.find('[data-testid="template-editor"]').exists()).toBe(true);
    expect(wrapper.find('[data-testid="template-input-rename_in_place-tv"]').exists()).toBe(true);
    expect(wrapper.text()).toContain("本地模拟");
  });
});
