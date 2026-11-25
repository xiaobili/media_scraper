import { flushPromises, mount } from "@vue/test-utils";
import { nextTick } from "vue";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AppError } from "@/api/normalize";
import PreflightDialog from "@/components/sources/PreflightDialog.vue";
import type { Source } from "@/domain/source";
import { formatDateTime } from "@/lib/format";
import { i18n } from "@/i18n";

vi.mock("@/api/sources", () => ({
  preflightSource: vi.fn(),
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
  type: "openlist",
  base_path: null,
  base_url: "http://127.0.0.1:5244",
  capabilities: {
    ...localSource.capabilities,
    driver: "openlist",
  },
};

const capabilities = {
  can_list: true,
  can_write: true,
  can_upload: true,
  driver: "local",
  checked_at_ms: 1_700_000_000_000,
  reason: null,
};

async function mountDialog(source: Source, libraryRoots: string[] = []) {
  const wrapper = mount(PreflightDialog, {
    props: { open: true, source, libraryRoots },
    global: { plugins: [i18n] },
    attachTo: document.body,
  });
  await nextTick();
  return wrapper;
}

function pathInput(): HTMLInputElement {
  const input = document.querySelector<HTMLInputElement>('[data-testid="preflight-path"] input');
  if (!input) throw new Error("path input missing");
  return input;
}

async function submit(): Promise<void> {
  const form = document.querySelector("form");
  if (!form) throw new Error("form missing");
  form.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
  await flushPromises();
}

describe("PreflightDialog", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  afterEach(() => {
    document.body.innerHTML = "";
  });

  it("defaults to the local base path and calls preflight", async () => {
    vi.mocked(sourcesApi.preflightSource).mockResolvedValue({
      writable: true,
      message: "目录可写",
      capabilities,
    });
    const wrapper = await mountDialog(localSource);

    expect(pathInput().value).toBe("/srv/media");
    await submit();

    expect(sourcesApi.preflightSource).toHaveBeenCalledWith(1, "/srv/media");
    expect(wrapper.emitted("preflighted")).toHaveLength(1);
  });

  it("defaults to / for OpenList sources", async () => {
    await mountDialog(openlistSource);
    expect(pathInput().value).toBe("/");
  });

  it("shows the result with capabilities, driver and checked time", async () => {
    vi.mocked(sourcesApi.preflightSource).mockResolvedValue({
      writable: true,
      message: "目录可写",
      capabilities,
    });
    await mountDialog(localSource);
    await submit();

    const text = document.body.textContent ?? "";
    expect(text).toContain("可写");
    expect(text).toContain("目录可写");
    expect(text).toContain("列出");
    expect(text).toContain("local");
    expect(text).toContain(formatDateTime(capabilities.checked_at_ms));
  });

  it("shows a path error and does not emit on failure", async () => {
    vi.mocked(sourcesApi.preflightSource).mockRejectedValue(
      new AppError(40001, "预检路径不存在或不是目录", 400),
    );
    const wrapper = await mountDialog(localSource);
    await submit();

    expect(document.body.textContent).toContain("预检路径不存在或不是目录");
    expect(wrapper.emitted("preflighted")).toBeUndefined();
  });

  it("lists library roots in the datalist", async () => {
    await mountDialog(localSource, ["/srv/media/tv", "/srv/media/movies"]);

    const options = Array.from(
      document.querySelectorAll<HTMLOptionElement>("#preflight-roots option"),
    ).map((option) => option.value);
    expect(options).toEqual(["/srv/media/tv", "/srv/media/movies"]);
  });
});
