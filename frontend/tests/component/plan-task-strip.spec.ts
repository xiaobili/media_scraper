import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import PlanTaskStrip from "@/components/plans/PlanTaskStrip.vue";
import { taskSummarySchema } from "@/domain/task";
import { i18n } from "@/i18n";

const task = taskSummarySchema.parse({
  id: 9,
  type: "execute",
  status: "running",
  progress: 0.5,
  counts: { done: 5, total: 10 },
  plan_id: 42,
  created_at_ms: 1,
});

describe("PlanTaskStrip", () => {
  it("shows progress and exposes view and cancel", async () => {
    const wrapper = mount(PlanTaskStrip, {
      props: { task, canCancel: true },
      global: { plugins: [i18n] },
    });
    expect(wrapper.get('[data-testid="plan-task-strip"]').text()).toContain("50%");
    await wrapper.get('[data-testid="plan-task-view"]').trigger("click");
    await wrapper.get('[data-testid="plan-task-cancel"]').trigger("click");
    expect(wrapper.emitted("view")).toHaveLength(1);
    expect(wrapper.emitted("cancel")).toHaveLength(1);
  });

  it("hides cancel when the task cannot be cancelled", () => {
    const wrapper = mount(PlanTaskStrip, {
      props: { task: { ...task, status: "succeeded" }, canCancel: false },
      global: { plugins: [i18n] },
    });
    expect(wrapper.find('[data-testid="plan-task-cancel"]').exists()).toBe(false);
  });
});
