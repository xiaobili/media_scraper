import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import PlanActionBar from "@/components/plans/PlanActionBar.vue";
import { planDetailSchema, type PlanDetail } from "@/domain/plan";
import { i18n } from "@/i18n";

const base = planDetailSchema.parse({
  id: 42,
  library_id: 3,
  mode: "archive",
  status: "draft",
  created_at_ms: 1,
});

interface BarOptions {
  readOnly?: boolean;
  writableKnown?: boolean;
  readOnlyReason?: string;
  busy?: boolean;
}

function mountBar(plan: PlanDetail, options: BarOptions = {}) {
  return mount(PlanActionBar, {
    props: {
      plan,
      readOnly: false,
      writableKnown: true,
      readOnlyReason: "驱动只读",
      busy: false,
      ...options,
    },
    global: { plugins: [i18n] },
  });
}

describe("PlanActionBar", () => {
  it("renders nothing when no action is available", () => {
    const wrapper = mountBar({ ...base, kind: "undo", status: "completed" });
    expect(wrapper.find(".plan-action-bar").exists()).toBe(false);
  });

  it("shows confirm for a draft even when read-only", () => {
    const wrapper = mountBar({ ...base, status: "draft" }, { readOnly: true, writableKnown: true });
    expect(wrapper.get('[data-testid="plan-action-confirm"]')).toBeTruthy();
    expect(wrapper.find('[data-testid="plan-action-execute"]').exists()).toBe(false);
  });

  it("shows execute for a confirmed writable plan", () => {
    const wrapper = mountBar(
      { ...base, status: "confirmed" },
      { readOnly: false, writableKnown: true },
    );
    expect(wrapper.get('[data-testid="plan-action-execute"]')).toBeTruthy();
    expect(
      wrapper.get('[data-testid="plan-action-execute"]').attributes("disabled"),
    ).toBeUndefined();
  });

  it("disables execute with the read-only reason", () => {
    const wrapper = mountBar(
      { ...base, status: "confirmed" },
      { readOnly: true, writableKnown: true, readOnlyReason: "驱动只读" },
    );
    const button = wrapper.get('[data-testid="plan-action-execute"]');
    expect(button.attributes("disabled")).toBeDefined();
    expect(button.attributes("title")).toBe("驱动只读");
  });

  it("disables retry and undo on a read-only partial plan", () => {
    const wrapper = mountBar(
      { ...base, status: "partial" },
      { readOnly: true, writableKnown: true, readOnlyReason: "驱动只读" },
    );
    for (const id of ["plan-action-retry", "plan-action-undo"]) {
      const button = wrapper.get(`[data-testid="${id}"]`);
      expect(button.attributes("disabled")).toBeDefined();
      expect(button.attributes("title")).toBe("驱动只读");
    }
  });

  it("disables undo on a read-only completed plan", () => {
    const wrapper = mountBar(
      { ...base, status: "completed" },
      { readOnly: true, writableKnown: true, readOnlyReason: "驱动只读" },
    );
    const button = wrapper.get('[data-testid="plan-action-undo"]');
    expect(button.attributes("disabled")).toBeDefined();
    expect(button.attributes("title")).toBe("驱动只读");
  });

  it("shows retry and undo for partial plans", () => {
    const wrapper = mountBar(
      { ...base, status: "partial" },
      { readOnly: false, writableKnown: true },
    );
    expect(wrapper.get('[data-testid="plan-action-retry"]')).toBeTruthy();
    expect(wrapper.get('[data-testid="plan-action-undo"]')).toBeTruthy();
  });

  it("shows undo for completed plans and nothing for undo plans", () => {
    const completed = mountBar(
      { ...base, status: "completed" },
      { readOnly: false, writableKnown: true },
    );
    expect(completed.get('[data-testid="plan-action-undo"]')).toBeTruthy();
    const undoPlan = mountBar(
      { ...base, kind: "undo", status: "undone" },
      { readOnly: false, writableKnown: true },
    );
    expect(undoPlan.findAll("button")).toHaveLength(0);
  });

  it("disables write actions while library writability is unknown", () => {
    const wrapper = mountBar(
      { ...base, status: "confirmed" },
      { readOnly: false, writableKnown: false },
    );
    expect(wrapper.get('[data-testid="plan-action-execute"]').attributes("disabled")).toBeDefined();
    expect(wrapper.get('[data-testid="plan-action-execute"]').attributes("title")).toBe(
      "无法确认媒体库写入能力，写入动作已禁用。",
    );
  });

  it("disables actions while a mutation is pending", () => {
    const wrapper = mountBar(
      { ...base, status: "confirmed" },
      { readOnly: false, writableKnown: true, busy: true },
    );
    expect(wrapper.get('[data-testid="plan-action-execute"]').attributes("disabled")).toBeDefined();
  });
});
