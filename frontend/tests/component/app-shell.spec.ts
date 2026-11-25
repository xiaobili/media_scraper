import { mount, flushPromises } from "@vue/test-utils";
import { createMemoryHistory, createRouter } from "vue-router";
import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";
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

const authApi = await import("@/api/auth");

function makeRouter() {
  return createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/", name: "dashboard", component: { template: "<h1>仪表盘内容</h1>" } },
      { path: "/sources", name: "sources", component: { template: "<div />" } },
      { path: "/libraries", name: "libraries", component: { template: "<div />" } },
      { path: "/libraries/new", name: "libraryNew", component: { template: "<div />" } },
      { path: "/libraries/:id", name: "libraryDetail", component: { template: "<div />" } },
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
  const wrapper = mount(AppShell, { global: { plugins: [i18n, router, pinia] } });
  return { wrapper, router };
}

describe("AppShell", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(authApi.getMe).mockResolvedValue({
      user: { id: 1, username: "admin", created_at_ms: 0 },
      csrf_token: "csrf",
      auth_disabled: false,
    });
  });

  it("renders the skip link, navigation and main landmark", async () => {
    const { wrapper } = await mountShell();
    expect(wrapper.get(".skip-link").attributes("href")).toBe("#main");
    expect(wrapper.get("nav[aria-label]")).toBeTruthy();
    expect(wrapper.get("main#main")).toBeTruthy();
    expect(wrapper.get('a[aria-current="page"]').text()).toContain("仪表盘");
    expect(wrapper.get('[data-testid="activity-pill"]').text()).toContain("空闲");
    expect(wrapper.text()).toContain("admin");
  });

  it("highlights the library section on nested asset routes", async () => {
    const { wrapper } = await mountShell("/libraries/1");
    const active = wrapper.findAll('a[aria-current="page"]');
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

  it("hides logout when authentication is disabled", async () => {
    vi.mocked(authApi.getMe).mockResolvedValue({
      user: { id: 0, username: "admin", created_at_ms: 0 },
      csrf_token: "",
      auth_disabled: true,
    });

    const { wrapper } = await mountShell();
    expect(wrapper.find('[data-testid="logout"]').exists()).toBe(false);
  });
});
