<script setup lang="ts">
import { computed } from "vue";
import { useI18n } from "vue-i18n";
import StatStrip, { type StatItem } from "@/components/base/StatStrip.vue";
import type { PlanDetail } from "@/domain/plan";
import { planKpi } from "@/lib/plan";

const props = defineProps<{ plan: PlanDetail }>();

const { t } = useI18n();
const kpi = computed(() => planKpi(props.plan));

const items = computed<StatItem[]>(() => {
  if (props.plan.kind === "undo") {
    const undoItems: StatItem[] = [
      { key: "total", label: t("plan.kpi.total"), value: String(kpi.value.total) },
      { key: "undone", label: t("plan.kpi.undone"), value: String(kpi.value.undone) },
      {
        key: "failed",
        label: t("plan.kpi.failed"),
        value: String(kpi.value.failed),
        tone: kpi.value.failed > 0 ? "danger" : "default",
      },
      { key: "skipped", label: t("plan.kpi.skipped"), value: String(kpi.value.skipped) },
      { key: "pending", label: t("plan.kpi.pending"), value: String(kpi.value.pending) },
    ];
    return undoItems;
  }

  if (props.plan.kind === "strm") {
    return [
      { key: "total", label: t("plan.kpi.total"), value: String(kpi.value.total) },
      {
        key: "strm-create",
        label: t("plan.kpi.strmCreate"),
        value: String(kpi.value.strmCreate),
      },
      {
        key: "strm-update",
        label: t("plan.kpi.strmUpdate"),
        value: String(kpi.value.strmUpdate),
      },
      {
        key: "strm-delete",
        label: t("plan.kpi.strmDelete"),
        value: String(kpi.value.strmDelete),
      },
      {
        key: "conflicts",
        label: t("plan.kpi.conflict"),
        value: String(kpi.value.conflicts),
        tone: kpi.value.conflicts > 0 ? "warning" : "default",
      },
    ];
  }

  const applyItems: StatItem[] = [
    {
      key: "total",
      label: t("plan.kpi.total"),
      value: String(kpi.value.total),
      ...(kpi.value.skipped > 0
        ? { hint: t("plan.kpi.skippedHint", { count: kpi.value.skipped }) }
        : {}),
    },
    { key: "rename", label: t("plan.kpi.rename"), value: String(kpi.value.rename) },
    { key: "archive", label: t("plan.kpi.archive"), value: String(kpi.value.archive) },
    {
      key: "failed",
      label: t("plan.kpi.failed"),
      value: String(kpi.value.failed),
      tone: kpi.value.failed > 0 ? "danger" : "default",
    },
    { key: "completed", label: t("plan.kpi.completed"), value: String(kpi.value.completed) },
  ];
  return applyItems;
});
</script>

<template>
  <div class="min-w-0" data-testid="plan-summary">
    <StatStrip :items="items" test-id-prefix="plan-kpi" />
    <p class="mt-2 text-xs text-muted">{{ t("plan.summary.note") }}</p>
  </div>
</template>
