import { flushPromises, mount } from "@vue/test-utils";
import { nextTick } from "vue";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AppError } from "@/api/normalize";
import SourceFormDrawer from "@/components/sources/SourceFormDrawer.vue";
import type { Source } from "@/domain/source";
import { i18n } from "@/i18n";

vi.mock("@/api/sources", () => ({
  createSource: vi.fn(),
  updateSource: vi.fn(),
  testStrmUrl: vi.fn(),
}));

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
  auth_mode: "token",
  username: null,
  capabilities: {
    can_list: true,
    can_write: true,
    can_upload: true,
    driver: "openlist",
    checked_at_ms: 1,
    reason: null,
  },
};

async function mountDrawer(options: { open: boolean; source?: Source }) {
  const props = options.source
    ? { open: options.open, source: options.source }
    : { open: options.open };
  const wrapper = mount(SourceFormDrawer, {
    props,
    global: { plugins: [i18n] },
    attachTo: document.body,
  });
  await nextTick();
  return wrapper;
}

async function setField(testId: string, value: string): Promise<void> {
  const root = document.querySelector(`[data-testid="${testId}"]`);
  const input = root?.querySelector("input");
  if (!input) throw new Error(`missing field ${testId}`);
  input.value = value;
  input.dispatchEvent(new Event("input", { bubbles: true }));
  await nextTick();
}

async function chooseSegmented(testId: string, value: string): Promise<void> {
  const root = document.querySelector(`[data-testid="${testId}"]`);
  const radio = root?.querySelector(`input[value="${value}"]`) as
    HTMLInputElement | null | undefined;
  if (!radio) throw new Error(`missing option ${testId}=${value}`);
  radio.click();
  await nextTick();
}

async function submit(): Promise<void> {
  const form = document.querySelector("form");
  if (!form) throw new Error("missing form");
  form.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
  await flushPromises();
}

describe("SourceFormDrawer", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(sourcesApi.createSource).mockResolvedValue(localSource);
    vi.mocked(sourcesApi.updateSource).mockResolvedValue(openlistSource);
    vi.mocked(sourcesApi.testStrmUrl).mockResolvedValue({
      url: "http://127.0.0.1:5244/d/media/tv/Show%2001.mkv",
      reachable: true,
      status_code: 200,
      error: null,
    });
  });

  afterEach(() => {
    document.body.innerHTML = "";
  });

  it("creates a local source", async () => {
    const wrapper = await mountDrawer({ open: true });
    await setField("source-name", "本地 NAS");
    await setField("source-base-path", "/srv/media");
    await submit();

    expect(sourcesApi.createSource).toHaveBeenCalledWith({
      name: "本地 NAS",
      type: "local",
      base_path: "/srv/media",
    });
    expect(wrapper.emitted("saved")).toHaveLength(1);
  });

  it("requires base_path and shows the error under the field", async () => {
    await mountDrawer({ open: true });
    await submit();

    expect(document.body.textContent).toContain("请输入路径。");
    expect(sourcesApi.createSource).not.toHaveBeenCalled();
  });

  it("creates a token-mode OpenList source", async () => {
    await mountDrawer({ open: true });
    await chooseSegmented("source-type", "openlist");
    await setField("source-name", "OpenList 主");
    await setField("source-base-url", "http://127.0.0.1:5244");
    await setField("source-token", "secret");
    await submit();

    expect(sourcesApi.createSource).toHaveBeenCalledWith(
      expect.objectContaining({
        type: "openlist",
        auth_mode: "token",
        token: "secret",
      }),
    );
  });

  it("keeps existing secrets when editing with empty fields", async () => {
    await mountDrawer({ open: true, source: openlistSource });
    const radios = document.querySelectorAll<HTMLInputElement>(
      '[data-testid="source-type"] input[type="radio"]',
    );
    expect(Array.from(radios).every((radio) => radio.disabled)).toBe(true);

    await setField("source-name", "改名");
    await submit();

    const payload = vi.mocked(sourcesApi.updateSource).mock.calls[0]?.[1];
    expect(payload).not.toHaveProperty("token");
    expect(payload).not.toHaveProperty("password");
  });

  it("requires a new secret when the auth mode changes", async () => {
    await mountDrawer({ open: true, source: openlistSource });
    await chooseSegmented("source-auth-mode", "password");
    await setField("source-username", "admin");
    await submit();

    expect(document.body.textContent).toContain("请输入密码。");
    expect(sourcesApi.updateSource).not.toHaveBeenCalled();
  });

  it("maps a 40001 path error to base_path", async () => {
    vi.mocked(sourcesApi.createSource).mockRejectedValueOnce(
      new AppError(40001, "本地基础目录不存在或不是目录", 400),
    );
    await mountDrawer({ open: true });
    await setField("source-name", "本地");
    await setField("source-base-path", "/missing");
    await submit();

    expect(document.body.textContent).toContain("本地基础目录不存在或不是目录");
  });

  it("saves strm url configuration for an OpenList source", async () => {
    await mountDrawer({ open: true, source: openlistSource });
    await setField("source-strm-base-url", "https://media.example.com");
    await setField("source-strm-url-template", "{base}/d/{path}");
    await submit();

    expect(sourcesApi.updateSource).toHaveBeenCalledWith(
      2,
      expect.objectContaining({
        strm_base_url: "https://media.example.com",
        strm_url_template: "{base}/d/{path}",
      }),
    );
  });

  it("tests the strm direct link", async () => {
    await mountDrawer({ open: true, source: openlistSource });
    await setField("source-strm-test-path", "/media/tv/Show 01.mkv");

    const button = document.querySelector<HTMLButtonElement>(
      '[data-testid="source-strm-test"]',
    );
    button?.click();
    await flushPromises();

    expect(sourcesApi.testStrmUrl).toHaveBeenCalledWith(
      2,
      "/media/tv/Show 01.mkv",
    );
    expect(document.body.textContent).toContain("直链可访问");
    expect(document.body.textContent).toContain("200");
  });
});
