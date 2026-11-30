import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import PlanSummaryBar from "@/components/plans/PlanSummaryBar.vue";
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
        images: [],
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
      sidecars: { episode_nfo: null, images: [] },
    },
  ],
  series_sidecars: [
    {
      id: 1,
      series_id: 7,
      series_title: "Show",
      folder_path: "/tv/Show",
      kind: "series_nfo",
      dst: "/tv/Show/tvshow.nfo",
      status: "pending",
    },
    {
      id: 2,
      series_id: 7,
      series_title: "Show",
      folder_path: "/tv/Show",
      kind: "poster",
      dst: "/tv/Show/poster.jpg",
      url: "u",
      status: "pending",
    },
  ],
});

describe("PlanSummaryBar", () => {
  it("renders apply KPIs without inventing conflicts", () => {
    const wrapper = mount(PlanSummaryBar, {
      props: { plan },
      global: { plugins: [i18n] },
    });
    expect(wrapper.get('[data-testid="plan-summary"]').find(".stats").exists()).toBe(true);
    expect(wrapper.get('[data-testid="plan-kpi-total"]').text()).toContain("3");
    expect(wrapper.get('[data-testid="plan-kpi-rename"]').text()).toContain("1");
    expect(wrapper.get('[data-testid="plan-kpi-archive"]').text()).toContain("2");
    expect(wrapper.get('[data-testid="plan-kpi-failed"]').text()).toContain("1");
    expect(wrapper.get('[data-testid="plan-kpi-completed"]').text()).toContain("1");
    expect(wrapper.get('[data-testid="plan-kpi-total"]').text()).toContain("跳过 1");
    expect(wrapper.text()).not.toContain("冲突数");
  });

  it("uses undo KPIs for undo plans", () => {
    const undoPlan = {
      ...plan,
      kind: "undo",
      items: plan.items.map((item) => ({ ...item, status: "undone" })),
    } as never;
    const wrapper = mount(PlanSummaryBar, {
      props: { plan: undoPlan },
      global: { plugins: [i18n] },
    });
    expect(wrapper.get('[data-testid="plan-kpi-undone"]').text()).toContain("3");
    expect(wrapper.find('[data-testid="plan-kpi-completed"]').exists()).toBe(false);
  });

  it("falls back to item counts when summary counts are missing", () => {
    const wrapper = mount(PlanSummaryBar, {
      props: { plan: { ...plan, summary: {}, items: plan.items } },
      global: { plugins: [i18n] },
    });
    expect(wrapper.get('[data-testid="plan-kpi-total"]').text()).toContain("3");
  });
});
