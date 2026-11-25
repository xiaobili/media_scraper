import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppError, NETWORK_ERROR_CODE } from "@/api/normalize";
import { useSessionStore } from "@/stores/session";

vi.mock("@/api/auth", () => ({
  getMe: vi.fn(),
  getAuthStatus: vi.fn(),
  login: vi.fn(),
  setup: vi.fn(),
  logout: vi.fn(),
}));

vi.mock("@/api/client", () => ({
  setCsrfToken: vi.fn(),
}));

const authApi = await import("@/api/auth");
const clientApi = await import("@/api/client");

const authData = {
  user: { id: 1, username: "admin", created_at_ms: 0 },
  csrf_token: "csrf-token",
  auth_disabled: false,
};

describe("session store", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
    vi.clearAllMocks();
  });

  it("loads an authenticated session and installs the CSRF token", async () => {
    vi.mocked(authApi.getMe).mockResolvedValue(authData);
    const session = useSessionStore();
    await session.load();

    expect(session.mode).toBe("authenticated");
    expect(session.user?.username).toBe("admin");
    expect(session.isAuthenticated).toBe(true);
    expect(clientApi.setCsrfToken).toHaveBeenCalledWith("csrf-token");
  });

  it("deduplicates concurrent loads", async () => {
    vi.mocked(authApi.getMe).mockResolvedValue(authData);
    const session = useSessionStore();
    await Promise.all([session.load(), session.load()]);
    expect(authApi.getMe).toHaveBeenCalledTimes(1);
  });

  it("routes to setup when /auth/me is 401 and setup is required", async () => {
    vi.mocked(authApi.getMe).mockRejectedValue(new AppError(40101, "未登录", 401));
    vi.mocked(authApi.getAuthStatus).mockResolvedValue({
      setup_required: true,
      auth_disabled: false,
      version: "0.1.0",
    });
    const session = useSessionStore();
    await session.load();

    expect(session.mode).toBe("setup");
    expect(session.version).toBe("0.1.0");
  });

  it("routes to login when /auth/me is 401 and setup is complete", async () => {
    vi.mocked(authApi.getMe).mockRejectedValue(new AppError(40101, "未登录", 401));
    vi.mocked(authApi.getAuthStatus).mockResolvedValue({
      setup_required: false,
      auth_disabled: false,
      version: "0.1.0",
    });
    const session = useSessionStore();
    await session.load();
    expect(session.mode).toBe("login");
  });

  it("treats a network failure at boot as unavailable, not logged out", async () => {
    vi.mocked(authApi.getMe).mockRejectedValue(
      new AppError(NETWORK_ERROR_CODE, "无法连接服务器", 0),
    );
    const session = useSessionStore();
    await session.load();

    expect(session.mode).toBe("error");
    expect(session.bootError?.code).toBe(NETWORK_ERROR_CODE);
    expect(authApi.getAuthStatus).not.toHaveBeenCalled();
  });

  it("enters the app when auth is disabled", async () => {
    vi.mocked(authApi.getMe).mockResolvedValue({
      user: { id: 0, username: "admin", created_at_ms: 0 },
      csrf_token: "",
      auth_disabled: true,
    });
    const session = useSessionStore();
    await session.load();

    expect(session.mode).toBe("authenticated");
    expect(session.authDisabled).toBe(true);
    expect(session.user?.id).toBe(0);
  });

  it("clears the session and CSRF token", async () => {
    vi.mocked(authApi.getMe).mockResolvedValue(authData);
    const session = useSessionStore();
    await session.load();
    session.clear();

    expect(session.user).toBeNull();
    expect(session.mode).toBe("login");
    expect(clientApi.setCsrfToken).toHaveBeenLastCalledWith("");
  });

  it("applies the session returned by login", async () => {
    vi.mocked(authApi.login).mockResolvedValue(authData);
    const session = useSessionStore();
    await session.login("admin", "password123");

    expect(session.mode).toBe("authenticated");
    expect(session.user?.username).toBe("admin");
    expect(clientApi.setCsrfToken).toHaveBeenLastCalledWith("csrf-token");
  });

  it("keeps the mode unchanged when login fails", async () => {
    vi.mocked(authApi.login).mockRejectedValue(new AppError(40101, "用户名或密码错误", 401));
    const session = useSessionStore();
    await expect(session.login("admin", "wrong")).rejects.toMatchObject({ code: 40101 });
    expect(session.mode).toBe("unknown");
  });

  it("logs out through the API and clears local state", async () => {
    vi.mocked(authApi.logout).mockResolvedValue(undefined);
    vi.mocked(authApi.getMe).mockResolvedValue(authData);
    const session = useSessionStore();
    await session.load();
    await session.logout();

    expect(authApi.logout).toHaveBeenCalledTimes(1);
    expect(session.mode).toBe("login");
  });

  it("retries after a boot error", async () => {
    vi.mocked(authApi.getMe)
      .mockRejectedValueOnce(new AppError(NETWORK_ERROR_CODE, "无法连接", 0))
      .mockResolvedValueOnce(authData);
    const session = useSessionStore();
    await session.load();
    expect(session.mode).toBe("error");

    await session.retry();
    expect(session.mode).toBe("authenticated");
  });
});
