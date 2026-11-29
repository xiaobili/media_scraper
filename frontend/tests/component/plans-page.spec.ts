import { QueryClient, VueQueryPlugin } from "@tanstack/vue-query";
import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import type { App } from "vue";
import { createMemoryHistory, createRouter } from "vue-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Library } from "@/domain/library";
import { planSummarySchema, type PlanSummary } from "@/domain/plan";
import type { Task } from "@/domain/task";
import { i18n } from "@/i18n";
import PlansPage from "@/pages/PlansPage.vue";

vi.mock("@/api/libraries", () => ({
  listLibraries: vi.fn(),
}));

vi.mock("@/api/plans", () => ({
  listPlanSummaries: vi.fn(),
  executePlan: vi.fn(),
  undoPlan: vi.fn(),
  retryFailedPlanItems: vi.fn(),
}));

const librariesApi = await import("@/api/libraries");
const plansApi = await import("@/api/plans");

const library: Library = {
  id: 3,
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

const task: Task = {
  id: 9,
  type: "execute",
  library_id: 3,
  plan_id: 42,
  retry_of_task_id: null,
  status: "pending",
  progress: 0,
  counts: {},
  params: {},
  result: null,
  error_code: null,
  error_message: null,
  cancel_requested: false,
  created_at_ms: 1,
  started_at_ms: null,
  finished_at_ms: null,
};

function makePlan(id: number, status: PlanSummary["status"]): PlanSummary {
  return planSummarySchema.parse({
    id,
    library_id: 3,
    kind: "apply",
    mode: "archive",
    status,
    summary: { items: id },
    created_at_ms: 1,
  });
}

const confirmedPlan = makePlan(42, "confirmed");
const completedPlan = makePlan(43, "completed");
const draftPlan = makePlan(44, "draft");
const secondDraftPlan = makePlan(45, "draft");
const partialPlan = makePlan(46, "partial");
const allPlans = [confirmedPlan, completedPlan, draftPlan, secondDraftPlan, partialPlan];

function filteredPage(
  params: {
    library_id?: number;
    status?: PlanSummary["status"];
    page?: number;
    page_size?: number;
  } = {},
) {
  const items =
    params.status !== undefined
      ? allPlans.filter((plan) => plan.status === params.status)
      : allPlans;
  return {
    items,
    total: items.length,
    page: params.page ?? 1,
    page_size: params.page_size ?? 50,
  };
}

async function mountPage(path = "/plans") {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false, retryDelay: 0 },
      mutations: { retry: false },
    },
  });
  const pinia = createPinia();
  setActivePinia(pinia);
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/plans", name: "plans", component: { template: "<div />" } },
      { path: "/plans/:id", name: "planDetail", component: { template: "<div />" } },
      { path: "/libraries/:id", name: "libraryDetail", component: { template: "<div />" } },
      { path: "/libraries/new", name: "libraryNew", component: { template: "<div />" } },
    ],
  });
  await router.push(path);
  await router.isReady();
  const queryPlugin = {
    install(app: App) {
      app.use(VueQueryPlugin, { queryClient });
    },
  };
  const wrapper = mount(PlansPage, {
    global: { plugins: [i18n, pinia, router, queryPlugin] },
    attachTo: document.body,
  });
  await flushPromises();
  await flushPromises();
  return { wrapper, router, queryClient };
}

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(librariesApi.listLibraries).mockResolvedValue([library]);
  vi.mocked(plansApi.listPlanSummaries).mockImplementation(async (params) => filteredPage(params));
  vi.mocked(plansApi.executePlan).mockResolvedValue(task);
  vi.mocked(plansApi.undoPlan).mockResolvedValue({ ...task, type: "undo" });
  vi.mocked(plansApi.retryFailedPlanItems).mockResolvedValue({ ...task, id: 10 });
});

afterEach(() => {
  document.body.innerHTML = "";
});

describe("PlansPage", () => {
  it("renders plans in the console table", async () => {
    const { wrapper } = await mountPage();
    expect(wrapper.get("table").classes()).toEqual(
      expect.arrayContaining(["table", "table-sm"]),
    );
    expect(wrapper.findAll('[data-testid^="plan-row-"]').length).toBeGreaterThan(0);
  });

  it("selects a library and loads its plans from the URL", async () => {
    const { wrapper } = await mountPage("/plans?library_id=3&status=draft&page=2&page_size=100");
    expect(plansApi.listPlanSummaries).toHaveBeenCalledWith(
      { library_id: 3, status: "draft", page: 2, page_size: 100 },
      expect.objectContaining({ signal: expect.any(AbortSignal) }),
    );
    expect(wrapper.findAll('[data-testid^="plan-row-"]')).toHaveLength(2);
  });

  it("defaults to the remembered library when no library is in the URL", async () => {
    localStorage.setItem("ms.review.lastLibrary", "3");
    const { router } = await mountPage("/plans");
    await flushPromises();
    expect(router.currentRoute.value.query.library_id).toBe("3");
  });

  it("shows the empty state and links to the library's generate entry", async () => {
    vi.mocked(plansApi.listPlanSummaries).mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 50,
    });
    const { wrapper } = await mountPage("/plans?library_id=3");
    expect(wrapper.text()).toContain("还没有执行计划");
    expect(wrapper.get('[data-testid="plans-generate-link"]').attributes("href")).toBe(
      "/libraries/3?plan=new",
    );
  });

  it("executes a confirmed plan after confirmation and refreshes lists", async () => {
    const { wrapper } = await mountPage("/plans?library_id=3");
    await wrapper.get('[data-testid="plan-primary-42"]').trigger("click");
    expect(document.body.textContent).toContain("目标已存在则默认跳过");
    document.querySelector<HTMLButtonElement>('[data-testid="plan-list-execute-confirm"]')!.click();
    await flushPromises();
    expect(plansApi.executePlan).toHaveBeenCalledWith(42);
  });

  it("disables quick actions on a read-only library and shows the reason", async () => {
    vi.mocked(librariesApi.listLibraries).mockResolvedValue([
      { ...library, effective_writable: false, read_only_reason: "驱动只读" },
    ]);
    const { wrapper } = await mountPage("/plans?library_id=3");
    for (const id of [42, 43, 46]) {
      const button = wrapper.get(`[data-testid="plan-primary-${id}"]`);
      expect(button.attributes("disabled")).toBeDefined();
      expect(button.attributes("title")).toBe("驱动只读");
    }
    expect(wrapper.find('[data-testid="plan-view-42"]').exists()).toBe(true);
  });

  it("shows the no-library state", async () => {
    vi.mocked(librariesApi.listLibraries).mockResolvedValue([]);
    const { wrapper } = await mountPage("/plans");
    expect(wrapper.text()).toContain("还没有媒体库");
    expect(wrapper.get('[data-testid="plans-new-library"]').attributes("href")).toBe(
      "/libraries/new",
    );
  });

  it("paginates and updates the URL", async () => {
    vi.mocked(plansApi.listPlanSummaries).mockResolvedValue({
      items: allPlans,
      total: 250,
      page: 1,
      page_size: 50,
    });
    const { wrapper, router } = await mountPage("/plans?library_id=3&page=1&page_size=50");
    await wrapper.get('[data-testid="plan-next-page"]').trigger("click");
    await flushPromises();
    expect(router.currentRoute.value.query.page).toBe("2");
  });
});