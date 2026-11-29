import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import PlanLedger from "@/components/plans/PlanLedger.vue";
import { planDetailSchema } from "@/domain/plan";
import { i18n } from "@/i18n";

const plan = planDetailSchema.parse({
  id: 42,
  library_id: 3,
  mode: "archive",
  status: "confirmed",
  summary: { items: 3, rename: 1, archive: 2 },
  created_at_ms: 1,
  items: [
    {
      id: 1,
      media_file_id: 4,
      series_id: 7,
      series_title: "Show",
      action: "archive",
      status: "succeeded",
      src_path: "/tv/Show.S01E01.mkv",
      dst_path: "/tv/Show/Season 01/Show.S01E01.mkv",
      sidecars: {
        episode_nfo: { dst: "/tv/Show/Season 01/Show.S01E01.nfo" },
        series_nfo: null,
        images: [],
      },
    },
    {
      id: 2,
      media_file_id: 5,
      series_id: 7,
      series_title: "Show",
      action: "archive",
      status: "failed",
      src_path: "/tv/Show.S01E02.mkv",
      dst_path: null,
      sidecars: {
        episode_nfo: null,
        series_nfo: { dst: "/tv/Show/tvshow.nfo" },
        images: [{ kind: "poster", url: "u", dst: "/tv/Show/poster.jpg" }],
      },
    },
    {
      id: 3,
      media_file_id: 6,
      series_id: null,
      series_title: null,
      action: "rename",
      status: "skipped",
      src_path: null,
      dst_path: null,
      sidecars: { episode_nfo: null, series_nfo: null, images: [] },
    },
  ],
});

function mountLedger(value = plan) {
  return mount(PlanLedger, {
    props: { plan: value },
    global: { plugins: [i18n] },
  });
}

describe("PlanLedger", () => {
  it("renders before and after paths, status, action and sidecars", () => {
    const wrapper = mountLedger();
    expect(wrapper.get('[data-testid="plan-ledger"]').classes()).toEqual(
      expect.arrayContaining(["rounded-xs", "border", "border-line"]),
    );
    expect(wrapper.findAll('[data-testid^="plan-row-"]')).toHaveLength(3);
    const first = wrapper.get('[data-testid="plan-row-1"]');
    expect(first.text()).toContain("/tv/Show.S01E01.mkv");
    expect(first.text()).toContain("/tv/Show/Season 01/Show.S01E01.mkv");
    expect(first.text()).toContain("已完成");
    expect(first.text()).toContain("归档");
    expect(first.text()).toContain("Show.S01E01.nfo");
  });

  it("filters by status, action and series and shows the visible count", async () => {
    const wrapper = mountLedger();
    await wrapper.get('[data-testid="plan-filter-status"]').setValue("failed");
    expect(wrapper.findAll('[data-testid^="plan-row-"]')).toHaveLength(1);
    expect(wrapper.get('[data-testid="plan-ledger-count"]').text()).toContain("显示 1 / 3");

    await wrapper.get('[data-testid="plan-filter-action"]').setValue("rename");
    expect(wrapper.findAll('[data-testid^="plan-row-"]')).toHaveLength(0);
    expect(wrapper.text()).toContain("没有符合筛选的条目");

    await wrapper.get('[data-testid="plan-filter-status"]').setValue("");
    await wrapper.get('[data-testid="plan-filter-action"]').setValue("");
    await wrapper.get('[data-testid="plan-filter-series"]').setValue("7");
    expect(wrapper.findAll('[data-testid^="plan-row-"]')).toHaveLength(2);
  });

  it("shows a dash for missing paths, missing series and a visible error", () => {
    const item = {
      ...plan.items[1]!,
      series_id: null,
      series_title: null,
      src_path: null,
      dst_path: null,
      error_message: "目标已存在",
    };
    const wrapper = mountLedger({ ...plan, items: [item] });
    expect(wrapper.text()).toContain("—");
    expect(wrapper.text()).toContain("目标已存在");
  });
});
