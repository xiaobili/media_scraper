import { QueryClient, VueQueryPlugin } from "@tanstack/vue-query";
import { mount, flushPromises } from "@vue/test-utils";
import { createMemoryHistory, createRouter } from "vue-router";
import { createPinia, setActivePinia } from "pinia";
import type { App } from "vue";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { i18n } from "@/i18n";
import AppShell from "@/components/shell/AppShell.vue";
import { useSessionStore } from "@/stores/session";
import { useUiStore } from "@/stores/ui";

vi.mock("@/api/auth", () => ({
  getMe: vi.fn(),
  getAuthStatus: vi.fn(),
  login: vi.fn(),
  setup: vi.fn(),
  logout: vi.fn(),
}));

vi.mock("@/api/tasks", () => ({
  listTasks: vi.fn(),
  getTask: vi.fn(),
  listTaskLogs: vi.fn(),
  cancelTask: vi.fn(),
  retryTask: vi.fn(),
}));

vi.mock("@/api/libraries", () => ({
  listLibraries: vi.fn(),
}));

vi.mock("@/api/plans", () => ({
  listPlanSummaries: vi.fn(),
}));

const authApi = await import("@/api/auth");
const tasksApi = await import("@/api/tasks");
const librariesApi = await import("@/api/libraries");
const plansApi = await import("@/api/plans");

class FakeEventSource {
  static instances: FakeEventSource[] = [];
  readonly listeners = new Map<string, ((event: MessageEvent) => void)[]>();
  onopen: (() => void) | null = null;
  onerror: (() => void) | null = null;
  closed = false;

  constructor(
    readonly url: string,
    readonly init?: EventSourceInit,
  ) {
    FakeEventSource.instances.push(this);
  }

  addEventListener(name: string, listener: (event: MessageEvent) => void): void {
    const list = this.listeners.get(name) ?? [];
    list.push(listener);
    this.listeners.set(name, list);
  }

  close(): void {
    this.closed = true;
  }
}

afterEach(() => {
  FakeEventSource.instances = [];
});

function makeRouter() {
  return createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/", name: "dashboard", component: { template: "<h1>仪表盘内容</h1>" } },
      { path: "/sources", name: "sources", component: { template: "<div />" } },
      { path: "/libraries", name: "libraries", component: { template: "<div />" } },
      { path: "/libraries/new", name: "libraryNew", component: { template: "<div />" } },
      { path: "/libraries/:id", name: "libraryDetail", component: { template: "<div />" } },
      { path: "/libraries/:id/review", name: "review", component: { template: "<div />" } },
      { path: "/review", name: "reviewEntry", component: { template: "<div />" } },
      { path: "/plans", name: "plans", component: { template: "<div />" } },
      { path: "/plans/:id", name: "planDetail", component: { template: "<div />" } },
      { path: "/tasks", name: "tasks", component: { template: "<div />" } },
      { path: "/settings", name: "settings", component: { template: "<div />" } },
      { path: "/login", name: "login", component: { template: "<div />" } },
    ],
  });
}

async function mountShell(path = "/") {
  const router = makeRouter();
  await router.push(path);
  await router.isReady();
  const pinia = createPinia();
  setActivePinia(pinia);
  await useSessionStore(pinia).load();
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  const queryPlugin = {
    install(app: App) {
      app.use(VueQueryPlugin, { queryClient });
    },
  };
  const wrapper = mount(AppShell, {
    global: { plugins: [i18n, router, pinia, queryPlugin] },
  });
  mountedWrappers.push(wrapper);
  await flushPromises();
  return { wrapper, router, pinia, queryClient };
}

const mountedWrappers: { unmount: () => void }[] = [];

afterEach(() => {
  for (const wrapper of mountedWrappers) wrapper.unmount();
  mountedWrappers.length = 0;
  document.body.innerHTML = "";
});

describe("AppShell", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.stubGlobal("EventSource", undefined);
    vi.mocked(tasksApi.listTasks).mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 100,
    });
    vi.mocked(plansApi.listPlanSummaries).mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 1,
    });
    vi.mocked(authApi.getMe).mockResolvedValue({
      user: { id: 1, username: "admin", created_at_ms: 0 },
      csrf_token: "csrf",
      auth_disabled: false,
    });
    vi.mocked(librariesApi.listLibraries).mockResolvedValue([
      {
        id: 3,
        name: "剧集库",
        media_type: "tv",
        stats: { review_pending: 4 },
      } as never,
    ]);
  });

  it("renders the skip link, navigation and main landmark", async () => {
    const { wrapper } = await mountShell();
    expect(wrapper.get(".skip-link").attributes("href")).toBe("#main");
    expect(wrapper.get("nav[aria-label]")).toBeTruthy();
    expect(wrapper.get("main#main")).toBeTruthy();
    expect(wrapper.get('a[aria-current="page"]').text()).toContain("仪表盘");
    expect(wrapper.text()).toContain("任务中心");
    expect(wrapper.get('[data-testid="activity-pill"]').text()).toContain("空闲");
    expect(wrapper.text()).toContain("admin");
  });

  it("highlights the task section on /tasks", async () => {
    const { wrapper } = await mountShell("/tasks");
    expect(wrapper.get('a[aria-current="page"]').text()).toContain("任务中心");
  });

  it("shows the running count on the task nav badge", async () => {
    vi.mocked(tasksApi.listTasks).mockImplementation(async (filters) => {
      if (filters?.status === "running") {
        return { items: [], total: 3, page: 1, page_size: 100 };
      }
      return { items: [], total: 0, page: 1, page_size: 1 };
    });
    const { wrapper } = await mountShell();

    const badge = wrapper.get("[data-testid='task-badge']");
    expect(badge.text()).toBe("3");
    expect(badge.attributes("data-tone")).toBe("info");
  });

  it("shows the pending review count on the review nav badge", async () => {
    vi.mocked(librariesApi.listLibraries).mockResolvedValue([
      { id: 3, name: "剧集库", stats: { review_pending: 4 } } as never,
      { id: 4, name: "动漫库", stats: { review_pending: 2 } } as never,
    ]);
    const { wrapper } = await mountShell();

    const badge = wrapper.get("[data-testid='review-badge']");
    expect(badge.text()).toBe("6");
    expect(badge.attributes("data-tone")).toBe("warning");
  });

  it("shows draft plus failed plan counts on the plan nav badge", async () => {
    vi.mocked(plansApi.listPlanSummaries).mockImplementation(async (filters) => {
      if (filters?.status === "draft") {
        return { items: [], total: 2, page: 1, page_size: 1 };
      }
      return { items: [], total: 1, page: 1, page_size: 1 };
    });
    const { wrapper } = await mountShell();

    const badge = wrapper.get("[data-testid='plan-badge']");
    expect(badge.text()).toBe("3");
    expect(badge.attributes("data-tone")).toBe("danger");
    expect(wrapper.text()).toContain("执行计划");
  });

  it("prioritizes the failed count on the task nav badge", async () => {
    vi.mocked(tasksApi.listTasks).mockImplementation(async (filters) => {
      if (filters?.status === "running") {
        return { items: [], total: 1, page: 1, page_size: 100 };
      }
      return { items: [], total: 2, page: 1, page_size: 1 };
    });
    const { wrapper } = await mountShell();

    const badge = wrapper.get("[data-testid='task-badge']");
    expect(badge.text()).toBe("2");
    expect(badge.attributes("data-tone")).toBe("danger");
  });

  it("highlights review and not libraries on the review route", async () => {
    const { wrapper } = await mountShell("/libraries/3/review");
    const active = wrapper.get(".sidebar").findAll('a[aria-current="page"]');
    expect(active).toHaveLength(1);
    expect(active[0]!.text()).toContain("审核");
    expect(active[0]!.text()).not.toContain("媒体库");
  });

  it("opens the SSE stream and closes it on unmount", async () => {
    vi.stubGlobal("EventSource", FakeEventSource);
    const { wrapper } = await mountShell();

    expect(FakeEventSource.instances).toHaveLength(1);
    wrapper.unmount();
    expect(FakeEventSource.instances[0]!.closed).toBe(true);
  });

  it("highlights the library section on nested asset routes", async () => {
    const { wrapper } = await mountShell("/libraries/1");
    const active = wrapper.get(".sidebar").findAll('a[aria-current="page"]');
    expect(active).toHaveLength(1);
    expect(active[0]!.text()).toContain("媒体库");
  });

  it("highlights the sources section on /sources", async () => {
    const { wrapper } = await mountShell("/sources");
    expect(wrapper.get('a[aria-current="page"]').text()).toContain("媒体源端点");
  });

  it("logs out and returns to login", async () => {
    vi.mocked(authApi.logout).mockResolvedValue(undefined);
    const { wrapper, router } = await mountShell();
    await wrapper.get('[data-testid="logout"]').trigger("click");
    await flushPromises();

    expect(authApi.logout).toHaveBeenCalledTimes(1);
    expect(router.currentRoute.value.name).toBe("login");
  });

  it("collapses the sidebar through the navigation control", async () => {
    const { wrapper } = await mountShell();
    const ui = useUiStore();
    expect(ui.sidebarCollapsed).toBe(false);

    await wrapper.get('[data-testid="sidebar-toggle"]').trigger("click");
    expect(ui.sidebarCollapsed).toBe(true);
  });

  it("hides navigation badges when the sidebar is collapsed", async () => {
    const { wrapper } = await mountShell();
    expect(wrapper.find('[data-testid="review-badge"]').exists()).toBe(true);

    await wrapper.get('[data-testid="sidebar-toggle"]').trigger("click");

    expect(wrapper.find('[data-testid="review-badge"]').exists()).toBe(false);
  });

  it("renders the spider mark as an icon-only sidebar brand and sizes it by sidebar state", async () => {
    const { wrapper } = await mountShell();
    const brand = wrapper.get('[data-testid="sidebar-brand"]');
    const icon = brand.get('[data-testid="sidebar-brand-icon"]');
    const sidebar = wrapper.get(".sidebar");

    expect(icon.attributes("src")).toBe("/spider.svg");
    expect(icon.attributes("alt")).toBe("");
    expect(icon.attributes("aria-hidden")).toBe("true");
    expect(brand.text().trim()).toBe("");
    expect(icon.classes()).toContain("sidebar__brand-icon");
    const darkIcon = brand.get('[data-testid="sidebar-brand-icon-dark"]');
    expect(darkIcon.attributes("src")).toBe("/spider-dark.svg");
    expect(sidebar.classes()).not.toContain("sidebar--collapsed");

    await wrapper.get('[data-testid="sidebar-toggle"]').trigger("click");

    expect(sidebar.classes()).toContain("sidebar--collapsed");
    expect(icon.classes()).toContain("sidebar__brand-icon");
  });

  it("hides logout when authentication is disabled", async () => {
    vi.mocked(authApi.getMe).mockResolvedValue({
      user: { id: 0, username: "admin", created_at_ms: 0 },
      csrf_token: "",
      auth_disabled: true,
    });

    const { wrapper } = await mountShell();
    expect(wrapper.find('[data-testid="logout"]').exists()).toBe(false);
  });

  it("renders the mobile tab bar", async () => {
    const { wrapper } = await mountShell();
    expect(wrapper.find('[data-testid="mobile-tab-bar"]').exists()).toBe(true);
  });

  it("opens the command palette with Ctrl+K and closes it with Escape", async () => {
    await mountShell();
    window.dispatchEvent(new KeyboardEvent("keydown", { key: "k", ctrlKey: true }));
    await flushPromises();
    const input = document.querySelector<HTMLInputElement>("[data-testid='command-input']");
    expect(input).not.toBeNull();

    input!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    await flushPromises();
    expect(document.querySelector("[data-testid='command-palette']")).toBeNull();
  });

  it("opens shortcuts help with ? except while typing", async () => {
    await mountShell();
    window.dispatchEvent(new KeyboardEvent("keydown", { key: "?" }));
    await flushPromises();
    expect(document.querySelector("[data-testid='shortcuts-dialog']")).not.toBeNull();

    for (const wrapper of mountedWrappers) wrapper.unmount();
    mountedWrappers.length = 0;
    document.body.innerHTML = "";
    await mountShell();

    const field = document.createElement("input");
    document.body.appendChild(field);
    field.focus();
    field.dispatchEvent(new KeyboardEvent("keydown", { key: "?", bubbles: true }));
    await flushPromises();
    expect(document.querySelector("[data-testid='shortcuts-dialog']")).toBeNull();
  });
});
