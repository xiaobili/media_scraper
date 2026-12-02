import { flushPromises, mount } from "@vue/test-utils";
import { nextTick } from "vue";
import { afterEach, describe, expect, it, vi } from "vitest";
import PathPickerDialog from "@/components/base/PathPickerDialog.vue";
import { i18n } from "@/i18n";

vi.mock("@/api/filesystem", () => ({
  listSourceEntries: vi.fn(),
  listServerEntries: vi.fn(),
}));

const filesystemApi = await import("@/api/filesystem");

afterEach(() => {
  document.body.innerHTML = "";
});

function mountPicker(props: Record<string, unknown> = {}) {
  return mount(PathPickerDialog, {
    props: {
      open: true,
      mode: "server",
      startPath: "/media",
      rootPath: "/",
      ...props,
    },
    global: { plugins: [i18n] },
    attachTo: document.body,
  });
}

function node<T extends HTMLElement>(testId: string): T {
  const element = document.querySelector<T>(`[data-testid="${testId}"]`);
  if (!element) throw new Error(`missing ${testId}`);
  return element;
}

function click(testId: string): void {
  node(testId).click();
}

describe("PathPickerDialog", () => {
  it("lists directories under the start path", async () => {
    vi.mocked(filesystemApi.listServerEntries).mockResolvedValue([
      { name: "tv", path: "/media/tv", is_dir: true },
      { name: "movies", path: "/media/movies", is_dir: true },
    ]);

    const wrapper = mountPicker();
    await flushPromises();

    expect(filesystemApi.listServerEntries).toHaveBeenCalledWith("/media", true);
    expect(node("path-entry-tv").textContent).toContain("tv");
    expect(node("path-entry-movies").textContent).toContain("movies");
    wrapper.unmount();
  });

  it("navigates into a directory and back up", async () => {
    vi.mocked(filesystemApi.listServerEntries).mockResolvedValue([
      { name: "Show", path: "/media/tv/Show", is_dir: true },
    ]);

    const wrapper = mountPicker({ startPath: "/media/tv", rootPath: "/media" });
    await flushPromises();
    expect(node("path-crumb-0").textContent).toBe("/media");

    click("path-entry-Show");
    await flushPromises();
    expect(filesystemApi.listServerEntries).toHaveBeenLastCalledWith("/media/tv/Show", true);

    click("path-picker-up");
    await flushPromises();
    expect(filesystemApi.listServerEntries).toHaveBeenLastCalledWith("/media/tv", true);
    expect(node<HTMLButtonElement>("path-picker-up").disabled).toBe(false);

    click("path-picker-up");
    await flushPromises();
    await nextTick();
    expect(filesystemApi.listServerEntries).toHaveBeenLastCalledWith("/media", true);
    expect(node<HTMLButtonElement>("path-picker-up").disabled).toBe(true);
    wrapper.unmount();
  });

  it("selects the current directory", async () => {
    vi.mocked(filesystemApi.listServerEntries).mockResolvedValue([]);

    const wrapper = mountPicker();
    await flushPromises();
    click("path-picker-select");

    expect(wrapper.emitted("select")).toContainEqual(["/media"]);
    expect(wrapper.emitted("update:open")).toContainEqual([false]);
    wrapper.unmount();
  });

  it("uses the source endpoint API in source mode", async () => {
    vi.mocked(filesystemApi.listSourceEntries).mockResolvedValue([]);

    const wrapper = mountPicker({ mode: "source", sourceId: 7, startPath: "/srv/media" });
    await flushPromises();

    expect(filesystemApi.listSourceEntries).toHaveBeenCalledWith(7, "/srv/media", true);
    wrapper.unmount();
  });

  it("rejects a manually entered path outside the root", async () => {
    vi.mocked(filesystemApi.listServerEntries).mockResolvedValue([]);

    const wrapper = mountPicker({ startPath: "/media", rootPath: "/media" });
    await flushPromises();
    vi.mocked(filesystemApi.listServerEntries).mockClear();

    const input = node<HTMLInputElement>("path-picker-input");
    input.value = "/etc";
    input.dispatchEvent(new Event("input", { bubbles: true }));
    await nextTick();
    const go = Array.from(document.querySelectorAll("button")).find(
      (button) => button.textContent?.trim() === "转到",
    );
    go?.click();
    await flushPromises();

    expect(node("path-picker-error").textContent).toContain("允许浏览");
    expect(filesystemApi.listServerEntries).not.toHaveBeenCalled();
    wrapper.unmount();
  });

  it("shows an error when browsing a source without a source id", async () => {
    const wrapper = mountPicker({ mode: "source", sourceId: null, startPath: "/" });
    await flushPromises();

    expect(node("path-picker-error").textContent).toContain("媒体源端点");
    wrapper.unmount();
  });

  it("loads again when reopened", async () => {
    vi.mocked(filesystemApi.listServerEntries).mockResolvedValue([]);

    const wrapper = mountPicker({ open: false });
    await nextTick();
    expect(filesystemApi.listServerEntries).not.toHaveBeenCalled();

    await wrapper.setProps({ open: true });
    await flushPromises();
    expect(filesystemApi.listServerEntries).toHaveBeenCalledWith("/media", true);
    wrapper.unmount();
  });
});
