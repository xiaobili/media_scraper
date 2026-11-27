import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AppError } from "@/api/normalize";
import PlanCreateDialog from "@/components/plans/PlanCreateDialog.vue";
import type { Library } from "@/domain/library";
import type { Task } from "@/domain/task";
import { i18n } from "@/i18n";
import { useToastStore } from "@/stores/toast";

vi.mock("@/api/plans", () => ({
  createPlan: vi.fn(),
}));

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
  type: "plan",
  library_id: 3,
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

async function mountDialog(
  overrides: Partial<Library> = {},
  seriesIds?: number[],
) {
  const pinia = createPinia();
  setActivePinia(pinia);
  const wrapper = mount(PlanCreateDialog, {
    props: { open: true, library: { ...library, ...overrides }, seriesIds },
    global: { plugins: [i18n, pinia] },
    attachTo: document.body,
  });
  await flushPromises();
  return { wrapper, pinia };
}

function chooseMode(mode: string): void {
  const input = document.querySelector<HTMLInputElement>(`input[value="${mode}"]`);
  if (!input) throw new Error(`mode input ${mode} missing`);
  input.checked = true;
  input.dispatchEvent(new Event("change", { bubbles: true }));
}

async function submitForm(): Promise<void> {
  const form = document.querySelector<HTMLFormElement>('[data-testid="plan-create-form"]');
  if (!form) throw new Error("plan create form missing");
  form.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
  await flushPromises();
}

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(plansApi.createPlan).mockResolvedValue(task);
});

afterEach(() => {
  document.body.innerHTML = "";
});

describe("PlanCreateDialog", () => {
  it("submits the selected mode and emits the created task", async () => {
    const { wrapper, pinia } = await mountDialog();
    chooseMode("archive");
    await submitForm();
    expect(plansApi.createPlan).toHaveBeenCalledWith(3, "archive");
    expect(wrapper.emitted("started")?.[0]).toEqual([task]);
    expect(useToastStore(pinia).toasts.map((item) => item.message)).toContain("计划生成任务已创建");
  });

  it("shows the selected series count and submits a scoped plan", async () => {
    await mountDialog({}, [10, 11]);
    expect(document.body.textContent).toContain("仅为选中的 2 部剧集生成计划");
    await submitForm();
    expect(plansApi.createPlan).toHaveBeenCalledWith(3, "rename_in_place", [10, 11]);
  });

  it("shows read-only guidance without disabling generation", async () => {
    await mountDialog({ effective_writable: false, read_only_reason: "驱动只读" });
    expect(document.body.textContent).toContain("可以生成和确认计划，但不能执行");
    expect(
      document.querySelector<HTMLButtonElement>('[data-testid="plan-create-submit"]')!.disabled,
    ).toBe(false);
  });

  it("shows the backend error and keeps the dialog open", async () => {
    vi.mocked(plansApi.createPlan).mockRejectedValue(new AppError(40001, "没有可执行的文件", 400));
    const { wrapper } = await mountDialog();
    await submitForm();
    expect(document.body.textContent).toContain("没有可执行的文件");
    expect(wrapper.emitted("started")).toBeUndefined();
  });

  it("resets the mode when reopened", async () => {
    const { wrapper } = await mountDialog();
    chooseMode("archive");
    await wrapper.setProps({ open: false });
    await flushPromises();
    await wrapper.setProps({ open: true });
    await flushPromises();
    expect(
      document.querySelector<HTMLInputElement>('input[value="rename_in_place"]')!.checked,
    ).toBe(true);
  });
});