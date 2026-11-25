import { mount } from "@vue/test-utils";
import { describe, expect, it, vi } from "vitest";
import PathText from "@/components/base/PathText.vue";
import { i18n } from "@/i18n";

const longPath = "/media/tv/Breaking.Bad.S01E01.1080p.BluRay.x264.mkv";

describe("PathText", () => {
  it("middle-truncates the text and keeps the full path in title", () => {
    const wrapper = mount(PathText, {
      props: { path: longPath },
      global: { plugins: [i18n] },
    });
    const value = wrapper.get('[data-testid="path-value"]').text();
    expect(value).toContain("…");
    expect(value.endsWith(".mkv")).toBe(true);
    expect(wrapper.get('[data-testid="path-text"]').attributes("title")).toBe(longPath);
  });

  it("does not bubble copy clicks to a clickable row", async () => {
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: { writeText: vi.fn().mockResolvedValue(undefined) },
    });
    const rowClick = vi.fn();
    document.body.addEventListener("click", rowClick);
    const wrapper = mount(PathText, {
      props: { path: longPath },
      global: { plugins: [i18n] },
      attachTo: document.body,
    });

    await wrapper.get('[data-testid="path-copy"]').trigger("click");

    expect(rowClick).not.toHaveBeenCalled();
    wrapper.unmount();
    document.body.removeEventListener("click", rowClick);
  });

  it("copies the full path and shows the copied state for 1.5s", async () => {
    vi.useFakeTimers();
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: { writeText },
    });

    const wrapper = mount(PathText, {
      props: { path: longPath },
      global: { plugins: [i18n] },
    });
    await wrapper.get('[data-testid="path-copy"]').trigger("click");
    await vi.advanceTimersByTimeAsync(0);

    expect(writeText).toHaveBeenCalledWith(longPath);
    expect(wrapper.text()).toContain("已复制");

    await vi.advanceTimersByTimeAsync(1600);
    expect(wrapper.text()).not.toContain("已复制");
  });
});
