import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AppError } from "@/api/normalize";
import ScanDialog from "@/components/libraries/ScanDialog.vue";
import type { Library } from "@/domain/library";
import type { Task } from "@/domain/task";
import { i18n } from "@/i18n";
import { useToastStore } from "@/stores/toast";

vi.mock("@/api/tasks", () => ({
  scanLibrary: vi.fn(),
}));

const tasksApi = await import("@/api/tasks");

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

async function mountDialog(overrides: Partial<Library> = {}) {
  const pinia = createPinia();
  setActivePinia(pinia);
  const wrapper = mount(ScanDialog, {
    props: { open: true, library: { ...library, ...overrides } },
    global: { plugins: [i18n, pinia] },
    attachTo: document.body,
  });
  await flushPromises();
  return { wrapper, pinia };
}

async function chooseMode(
  wrapper: Awaited<ReturnType<typeof mountDialog>>["wrapper"],
  mode: string,
) {
  void wrapper;
  const input = document.querySelector<HTMLInputElement>(`input[value="${mode}"]`);
  if (!input) throw new Error(`mode input ${mode} missing`);
  input.checked = true;
  input.dispatchEvent(new Event("change", { bubbles: true }));
  await flushPromises();
}

async function submit(wrapper: Awaited<ReturnType<typeof mountDialog>>["wrapper"]) {
  void wrapper;
  const form = document.querySelector("form");
  if (!form) throw new Error("form missing");
  form.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
  await flushPromises();
}

function pathInput(): HTMLInputElement {
  const input = document.querySelector<HTMLInputElement>('[data-testid="scan-path"] input');
  if (!input) throw new Error("scan path input missing");
  return input;
}

function bodyText(): string {
  return document.body.textContent ?? "";
}

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(tasksApi.scanLibrary).mockResolvedValue(task);
});

afterEach(() => {
  document.body.innerHTML = "";
});

describe("ScanDialog", () => {
  it("starts an incremental scan by default", async () => {
    const { wrapper, pinia } = await mountDialog();

    await submit(wrapper);

    expect(tasksApi.scanLibrary).toHaveBeenCalledWith(10, { full: false });
    expect(wrapper.emitted("started")?.[0]?.[0]).toMatchObject({ id: 11 });
    expect(wrapper.emitted("update:open")?.at(-1)).toEqual([false]);
    expect(useToastStore(pinia).toasts.map((item) => item.message)).toContain("扫描任务已创建");
  });

  it("starts a full scan", async () => {
    const { wrapper } = await mountDialog();

    await chooseMode(wrapper, "full");
    await submit(wrapper);

    expect(tasksApi.scanLibrary).toHaveBeenCalledWith(10, { full: true });
  });

  it("starts a subdirectory scan", async () => {
    const { wrapper } = await mountDialog();

    await chooseMode(wrapper, "subpath");
    pathInput().value = "/srv/media/tv/sub";
    pathInput().dispatchEvent(new Event("input", { bubbles: true }));
    await submit(wrapper);

    expect(tasksApi.scanLibrary).toHaveBeenCalledWith(10, {
      full: false,
      path: "/srv/media/tv/sub",
    });
  });

  it("requires a subdirectory path", async () => {
    const { wrapper } = await mountDialog();

    await chooseMode(wrapper, "subpath");
    await submit(wrapper);

    expect(tasksApi.scanLibrary).not.toHaveBeenCalled();
    expect(bodyText()).toContain("请输入路径。");
  });

  it("rejects relative and illegal subdirectory paths", async () => {
    const { wrapper } = await mountDialog();
    await chooseMode(wrapper, "subpath");

    pathInput().value = "media/tv";
    pathInput().dispatchEvent(new Event("input", { bubbles: true }));
    await submit(wrapper);
    expect(bodyText()).toContain("路径必须以 / 开头。");

    pathInput().value = "/media/../tv";
    pathInput().dispatchEvent(new Event("input", { bubbles: true }));
    await submit(wrapper);
    expect(bodyText()).toContain("路径不能包含 ..、反斜杠或空字节。");
    expect(tasksApi.scanLibrary).not.toHaveBeenCalled();
  });

  it("shows a backend error and keeps the dialog open", async () => {
    vi.mocked(tasksApi.scanLibrary).mockRejectedValue(new AppError(40401, "媒体库不存在", 404));
    const { wrapper } = await mountDialog();

    await submit(wrapper);

    expect(bodyText()).toContain("媒体库不存在");
    expect(wrapper.emitted("started")).toBeUndefined();
    expect(wrapper.emitted("update:open")).toBeUndefined();
  });

  it("allows scanning a read-only library with a warning", async () => {
    const { wrapper } = await mountDialog({
      effective_writable: false,
      read_only_reason: "驱动只读",
    });

    expect(bodyText()).toContain("只读媒体库仍可扫描");

    await submit(wrapper);
    expect(tasksApi.scanLibrary).toHaveBeenCalledWith(10, { full: false });
  });

  it("resets the mode and path when reopened or the library changes", async () => {
    const { wrapper } = await mountDialog();

    await chooseMode(wrapper, "subpath");
    pathInput().value = "/srv/media/tv/sub";
    pathInput().dispatchEvent(new Event("input", { bubbles: true }));

    await wrapper.setProps({ open: false });
    await flushPromises();
    await wrapper.setProps({ open: true });
    await flushPromises();

    expect(document.querySelector<HTMLInputElement>('input[value="incremental"]')!.checked).toBe(
      true,
    );
    expect(document.querySelector('[data-testid="scan-path"]')).toBeNull();

    await chooseMode(wrapper, "subpath");
    pathInput().value = "/srv/media/tv/other";
    pathInput().dispatchEvent(new Event("input", { bubbles: true }));

    await wrapper.setProps({ library: { ...library, id: 11 } });
    await flushPromises();

    expect(document.querySelector<HTMLInputElement>('input[value="incremental"]')!.checked).toBe(
      true,
    );
    expect(document.querySelector('[data-testid="scan-path"]')).toBeNull();
  });
});
