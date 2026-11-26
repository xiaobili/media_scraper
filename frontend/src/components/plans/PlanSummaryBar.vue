<script setup lang="ts">
import { computed } from "vue";
import { useI18n } from "vue-i18n";
import type { PlanDetail } from "@/domain/plan";
import { planSidecarCounts } from "@/lib/plan";

const props = defineProps<{ plan: PlanDetail }>();

const { t } = useI18n();

const items = computed(() => props.plan.summary.items ?? props.plan.items.length);
const rename = computed(
  () =>
    props.plan.summary.rename ?? props.plan.items.filter((item) => item.action === "rename").length,
);
const archive = computed(
  () =>
    props.plan.summary.archive ??
    props.plan.items.filter((item) => item.action === "archive").length,
);
const sidecars = computed(() => planSidecarCounts(props.plan.items));
</script>

<template>
  <div class="plan-summary" data-testid="plan-summary">
    <p class="plan-summary__counts">
      <span>{{ t("plan.summary.items", { count: items }) }}</span>
      <span>{{ t("plan.summary.rename", { count: rename }) }}</span>
      <span>{{ t("plan.summary.archive", { count: archive }) }}</span>
      <span>{{ t("plan.summary.nfo", { count: sidecars.nfo }) }}</span>
      <span>{{ t("plan.summary.images", { count: sidecars.images }) }}</span>
    </p>
    <p class="plan-summary__note">{{ t("plan.summary.note") }}</p>
  </div>
</template>

<style scoped>
.plan-summary {
  display: grid;
  gap: var(--space-1);
  padding: var(--space-3) var(--space-4);
  border: 1px solid var(--line);
  background: var(--surface-1);
}

.plan-summary__counts {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2) var(--space-4);
  font-variant-numeric: tabular-nums;
  font-size: var(--text-sm);
}

.plan-summary__counts span + span {
  position: relative;
}

.plan-summary__note {
  color: var(--text-muted);
  font-size: var(--text-xs);
}
</style>
