import { mount } from "@vue/test-utils";
import { beforeEach, describe, expect, it, vi } from "vitest";
import ReviewQueue from "@/components/media/ReviewQueue.vue";
import type { Series } from "@/domain/series";
import { i18n } from "@/i18n";

beforeEach(() => {
  vi.useFakeTimers();
});

const base = {
  library_id: 3,
  folder_path: "/tv/x",
  parsed_year: null,
  media_type: "tv",
  provider: null,
  provider_subject_id: null,
  confidence: null,
  locked: false,
  title: null,
  poster_url: null,
};

const series = [
  { ...base, id: 1, parsed_title: "B", match_state: "unmatched" },
  { ...base, id: 2, parsed_title: "A", match_state: "low_confidence", confidence: 0.62 },
] as Series[];

function mountQueue() {
  return mount(ReviewQueue, {
    props: {
      series,
      counts: { unmatched: 12, low_confidence: 6, matched: 3, locked: 2, ignored: 1 },
      filters: { state: "unmatched", page: 1, page_size: 50 },
      total: 120,
      loading: false,
      error: null,
      selectedId: 1,
    },
    global: { plugins: [i18n] },
    attachTo: document.body,
  });
}

describe("ReviewQueue", () => {
  it("renders state counts and the current page rows", () => {
    const wrapper = mountQueue();
    expect(wrapper.text()).toContain("未匹配");
    expect(wrapper.text()).toContain("12");
    expect(wrapper.findAll("[data-testid^='series-row-']")).toHaveLength(2);
    expect(wrapper.text()).toContain("按当前页排序");
  });

  it("renders the queue as a console table", () => {
    const wrapper = mountQueue();
    expect(wrapper.get("table").classes()).toEqual(
      expect.arrayContaining(["table", "table-sm"]),
    );
  });

  it("shows a placeholder for counts that have not loaded", async () => {
    const wrapper = mountQueue();
    await wrapper.setProps({
      counts: { unmatched: null, low_confidence: 6, matched: 3, locked: 2, ignored: 1 },
    });

    expect(wrapper.get("[data-testid='review-state-unmatched']").text()).toContain("—");
    wrapper.unmount();
  });

  it("debounces search and emits the trimmed value", async () => {
    const wrapper = mountQueue();
    await wrapper.get("[data-testid='review-search'] input").setValue(" show ");
    vi.advanceTimersByTime(300);
    expect(wrapper.emitted("change")?.[0]).toEqual([{ q: "show" }]);
  });

  it("emits select and page changes", async () => {
    const wrapper = mountQueue();
    await wrapper.get("[data-testid='series-row-2']").trigger("click");
    expect(wrapper.emitted("select")).toEqual([[2]]);
    await wrapper.get("[data-testid='review-next']").trigger("click");
    expect(wrapper.emitted("change")).toContainEqual([{ page: 2 }]);
  });
});

describe("ReviewQueue URL restoration", () => {
  it("does not re-emit a query restored from the URL", async () => {
    const wrapper = mountQueue();
    await wrapper.setProps({
      filters: { state: "unmatched", q: "show", page: 2, page_size: 50 },
    });
    vi.advanceTimersByTime(300);
    expect(wrapper.emitted("change")).toBeUndefined();
  });
});
