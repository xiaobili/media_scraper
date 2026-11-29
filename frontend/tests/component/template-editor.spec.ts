import { mount, flushPromises } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AppError } from "@/api/normalize";
import TemplateEditor from "@/components/libraries/TemplateEditor.vue";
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
  const wrapper = mount(TemplateEditor, {
    props: { library: { ...library, ...overrides } },
    global: { plugins: [pinia, i18n] },
    attachTo: document.body,
  });
  return { wrapper, pinia };
}

function mainInput(wrapper: ReturnType<typeof mountEditor>["wrapper"]) {
  return wrapper.get('[data-testid="template-input-rename_in_place-tv"]');
}

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(librariesApi.updateLibrary).mockResolvedValue(library);
});

afterEach(() => {
  document.body.innerHTML = "";
});

describe("TemplateEditor", () => {
  it("shows the current media type and folds the others", () => {
    const { wrapper } = mountEditor();
    const main = wrapper.get('[data-testid="template-input-rename_in_place-tv"]');
    expect(main.element.closest("details")).toBeNull();
    expect(wrapper.text()).toContain("其他媒体类型");

    const anime = wrapper.get('[data-testid="template-input-rename_in_place-anime"]');
    expect(anime.element.closest("details")).not.toBeNull();
  });

  it("inserts a variable at the cursor", async () => {
    const { wrapper } = mountEditor();
    const input = mainInput(wrapper);
    await input.setValue("ABC");
    const element = input.element as HTMLTextAreaElement;
    element.setSelectionRange(1, 1);
    await input.trigger("focus");

    await wrapper.get('[data-testid="template-var-title"]').trigger("click");
    expect(element.value).toBe("A{title}BC");
  });

  it("renders a local preview", () => {
    const { wrapper } = mountEditor();
    const preview = wrapper.get('[data-testid="template-preview"]');
    expect(preview.text()).toContain("示例剧集 - S01E03 - 示例标题.mkv");
    expect(wrapper.text()).toContain("本地模拟");
  });

  it("warns when a custom template omits the multi-episode end", async () => {
    const { wrapper } = mountEditor();
    await mainInput(wrapper).setValue("{title}{ext}");
    expect(wrapper.text()).toContain("多集单元将不会在文件名中保留结束集号");
  });

  it("blocks unknown variables", async () => {
    const { wrapper } = mountEditor();
    await mainInput(wrapper).setValue("{bogus}{title}{ext}");
    await wrapper.get('[data-testid="templates-save"]').trigger("click");
    await flushPromises();

    expect(librariesApi.updateLibrary).not.toHaveBeenCalled();
    expect(wrapper.text()).toContain("模板包含未知变量：bogus");
    expect(mainInput(wrapper).attributes("data-invalid")).toBe("true");
  });

  it("blocks directory separators in rename mode", async () => {
    const { wrapper } = mountEditor();
    await mainInput(wrapper).setValue("{title}/{ext}");
    await wrapper.get('[data-testid="templates-save"]').trigger("click");
    await flushPromises();

    expect(librariesApi.updateLibrary).not.toHaveBeenCalled();
    expect(wrapper.text()).toContain("不能包含 /");
  });

  it("saves only the templates and lets read-only libraries edit", async () => {
    const { wrapper, pinia } = mountEditor();
    const template = "{title} - S{season:02}E{episode:02}{ext}";
    await mainInput(wrapper).setValue(template);
    await wrapper.get('[data-testid="templates-save"]').trigger("click");
    await flushPromises();

    expect(librariesApi.updateLibrary).toHaveBeenCalledWith(10, {
      templates: { rename_in_place: { tv: template } },
    });
    const toast = useToastStore(pinia);
    expect(toast.toasts.map((item) => item.message)).toContain("模板已保存");
  });

  it("shows a save error", async () => {
    vi.mocked(librariesApi.updateLibrary).mockRejectedValue(
      new AppError(49999, "模板保存失败", 500),
    );
    const { wrapper } = mountEditor();
    await mainInput(wrapper).setValue("{title} - S{season:02}E{episode:02}{ext}");
    await wrapper.get('[data-testid="templates-save"]').trigger("click");
    await flushPromises();
    expect(wrapper.text()).toContain("模板保存失败");
  });

  it("preserves existing custom templates when saving another slot", async () => {
    const archiveMovie = "{title} [{year}]{ext}";
    const { wrapper } = mountEditor({
      templates: { archive: { movie: archiveMovie } },
    });
    const template = "{title} - S{season:02}E{episode:02}{ext}";
    await mainInput(wrapper).setValue(template);
    await wrapper.get('[data-testid="templates-save"]').trigger("click");
    await flushPromises();

    expect(librariesApi.updateLibrary).toHaveBeenCalledWith(10, {
      templates: {
        rename_in_place: { tv: template },
        archive: { movie: archiveMovie },
      },
    });
  });

  it("shows the mobile hint in the DOM", () => {
    const { wrapper } = mountEditor();
    expect(wrapper.text()).toContain("模板编辑建议在桌面完成");
  });
});
