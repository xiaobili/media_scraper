<script lang="ts">
export interface StatItem {
  key: string;
  label: string;
  value: string;
  hint?: string;
  tone?: "default" | "warning" | "danger";
}
</script>

<script setup lang="ts">
withDefaults(defineProps<{ items: StatItem[]; testIdPrefix?: string }>(), {
  testIdPrefix: "kpi",
});

const toneClass: Record<NonNullable<StatItem["tone"]>, string> = {
  default: "",
  warning: "text-warning",
  danger: "text-error",
};
</script>

<template>
  <div
    class="stats stats-horizontal w-full min-w-0 overflow-x-auto rounded-none border border-line bg-base-200"
  >
    <div
      v-for="item in items"
      :key="item.key"
      class="stat"
      :class="toneClass[item.tone ?? 'default']"
      :data-testid="`${testIdPrefix}-${item.key}`"
    >
      <div class="stat-title text-2xs uppercase tracking-[0.08em] text-muted">{{ item.label }}</div>
      <div class="stat-value font-mono text-2xl tabular-nums">{{ item.value }}</div>
      <div v-if="item.hint" class="stat-desc text-xs text-faint">{{ item.hint }}</div>
    </div>
  </div>
</template>
