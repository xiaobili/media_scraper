import { mount, flushPromises } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppError } from "@/api/normalize";
import ExclusionsEditor from "@/components/libraries/ExclusionsEditor.vue";
import type { Library } from "@/domain/library";
import { i18n } from "@/i18n";
import { useToastStore } from "@/stores/toast";

vi.mock("@/api/libraries", () => ({ updateLibrary: vi.fn() }));

const librariesApi = await import("@/api/libraries");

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

function mountEditor(overrides: Partial<Library> = {}) {
  const pinia = createPinia();
  setActivePinia(pinia);
  const wrapper = mount(ExclusionsEditor, {
    props: { library: { ...library, ...overrides } },
    global: { plugins: [pinia, i18n] },
  });
  return { wrapper, pinia };
}

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(librariesApi.updateLibrary).mockResolvedValue(library);
});

describe("ExclusionsEditor", () => {
  it("renders the backend defaults and notes", () => {
    const { wrapper } = mountEditor();
    expect(wrapper.text()).toContain("未自定义时使用默认规则");
    expect(wrapper.text()).toContain("排除规则编辑建议在桌面完成");
    expect(wrapper.findAll('[data-testid^="exclusions-chip-extensions-"]')).toHaveLength(9);
    expect(wrapper.findAll('[data-testid^="exclusions-chip-dirs-"]')).toHaveLength(4);
    expect(wrapper.findAll('[data-testid^="exclusions-chip-keywords-"]')).toHaveLength(3);
  });

  it("adds and removes extension chips", async () => {
    const { wrapper } = mountEditor();
    await wrapper.get('[data-testid="exclusions-extensions-input"] input').setValue(".rmvb");
    await wrapper.get('[data-testid="exclusions-extensions-add"]').trigger("click");
    expect(wrapper.findAll('[data-testid^="exclusions-chip-extensions-"]')).toHaveLength(10);
    expect(wrapper.text()).toContain(".rmvb");

    await wrapper.get('[data-testid="exclusions-chip-remove-extensions-.mkv"]').trigger("click");
    expect(wrapper.findAll('[data-testid^="exclusions-chip-extensions-"]')).toHaveLength(9);
    expect(wrapper.text()).not.toContain(".mkv");
  });

  it("saves only the changed exclusions and lets read-only libraries edit", async () => {
    const { wrapper, pinia } = mountEditor();
    await wrapper.get('[data-testid="exclusions-min-size"] input').setValue("100");
    await wrapper.get('[data-testid="exclusions-save"]').trigger("click");
    await flushPromises();

    expect(librariesApi.updateLibrary).toHaveBeenCalledWith(10, {
      exclusions: { min_size_bytes: 104857600 },
    });
    const toast = useToastStore(pinia);
    expect(toast.toasts.map((item) => item.message)).toContain(
      "排除规则已保存，将在下次扫描时生效",
    );
  });

  it("rejects a non-positive minimum size", async () => {
    const { wrapper } = mountEditor();
    await wrapper.get('[data-testid="exclusions-min-size"] input').setValue("0");
    await wrapper.get('[data-testid="exclusions-save"]').trigger("click");
    await flushPromises();
    expect(librariesApi.updateLibrary).not.toHaveBeenCalled();
    expect(wrapper.text()).toContain("最小文件大小必须是正整数");
  });

  it("keeps a dirty min-size draft when the library refreshes", async () => {
    const { wrapper } = mountEditor();
    await wrapper.get("[data-testid='exclusions-min-size'] input").setValue("100");
    await wrapper.setProps({ library: { ...library, name: "改名" } });
    await flushPromises();
    expect(
      (wrapper.get("[data-testid='exclusions-min-size'] input").element as HTMLInputElement).value,
    ).toBe("100");
  });

  it("shows a save error", async () => {
    vi.mocked(librariesApi.updateLibrary).mockRejectedValue(
      new AppError(49999, "排除规则保存失败", 500),
    );
    const { wrapper } = mountEditor();
    await wrapper.get('[data-testid="exclusions-min-size"] input').setValue("100");
    await wrapper.get('[data-testid="exclusions-save"]').trigger("click");
    await flushPromises();
    expect(wrapper.text()).toContain("排除规则保存失败");
  });
});
