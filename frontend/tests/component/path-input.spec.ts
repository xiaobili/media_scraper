import { flushPromises, mount } from "@vue/test-utils";
import { defineComponent, ref } from "vue";
import { afterEach, describe, expect, it, vi } from "vitest";
import Drawer from "@/components/base/Drawer.vue";
import PathInput from "@/components/base/PathInput.vue";
import { i18n } from "@/i18n";

vi.mock("@/api/filesystem", () => ({
  listSourceEntries: vi.fn(),
  listServerEntries: vi.fn(),
}));

const filesystemApi = await import("@/api/filesystem");

afterEach(() => {
  document.body.innerHTML = "";
});

function mountInput(props: Record<string, unknown> = {}) {
  return mount(PathInput, {
    props: {
      modelValue: "/media",
      mode: "server",
      rootPath: "/",
      "data-testid": "path-input",
      ...props,
    },
    global: { plugins: [i18n] },
    attachTo: document.body,
  });
}

describe("PathInput", () => {
  it("keeps the path test id on the input wrapper", () => {
    const wrapper = mountInput();
    expect(wrapper.find('[data-testid="path-input"] input').exists()).toBe(true);
    wrapper.unmount();
  });

  it("opens the picker and emits the selected path", async () => {
    vi.mocked(filesystemApi.listServerEntries).mockResolvedValue([]);
    const wrapper = mountInput();

    await wrapper.get('[data-testid="path-input-browse"]').trigger("click");
    await flushPromises();
    expect(document.querySelector('[data-testid="path-picker"]')).not.toBeNull();

    const select = document.querySelector<HTMLElement>('[data-testid="path-picker-select"]');
    select?.click();
    await flushPromises();

    expect(wrapper.emitted("update:modelValue")).toContainEqual(["/media"]);
    expect(document.querySelector('[data-testid="path-picker"]')).toBeNull();
    wrapper.unmount();
  });

  it("disables browsing when a source is required but missing", () => {
    const wrapper = mountInput({ mode: "source", sourceId: null });
    expect(wrapper.get('[data-testid="path-input-browse"]').attributes("disabled")).toBeDefined();
    wrapper.unmount();
  });

  it("allows browsing an existing source", async () => {
    vi.mocked(filesystemApi.listSourceEntries).mockResolvedValue([]);
    const wrapper = mountInput({ mode: "source", sourceId: 3, rootPath: "/media" });

    await wrapper.get('[data-testid="path-input-browse"]').trigger("click");
    await flushPromises();

    expect(filesystemApi.listSourceEntries).toHaveBeenCalledWith(3, "/media", true);
    wrapper.unmount();
  });

  it("opens and selects from inside a drawer", async () => {
    vi.mocked(filesystemApi.listServerEntries).mockResolvedValue([]);
    const Host = defineComponent({
      components: { Drawer, PathInput },
      setup() {
        return { value: ref("/media") };
      },
      template: `
        <Drawer :open="true" title="抽屉" description="描述">
          <PathInput
            v-model="value"
            mode="server"
            root-path="/"
            start-path="/media"
            data-testid="nested-path"
          />
        </Drawer>
      `,
    });
    const wrapper = mount(Host, {
      global: { plugins: [i18n] },
      attachTo: document.body,
    });
    await flushPromises();

    document.querySelector<HTMLElement>('[data-testid="nested-path-browse"]')?.click();
    await flushPromises();
    expect(document.querySelector('[data-testid="path-picker"]')).not.toBeNull();

    document.querySelector<HTMLElement>('[data-testid="path-picker-select"]')?.click();
    await flushPromises();
    expect(wrapper.findComponent(PathInput).emitted("update:modelValue")).toContainEqual([
      "/media",
    ]);
    wrapper.unmount();
  });
});
