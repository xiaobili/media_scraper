<script setup lang="ts">
import { computed } from "vue";
import { useI18n } from "vue-i18n";
import type { TaskCounts } from "@/domain/task";
import { formatCount } from "@/lib/format";
import { taskStatusLabelKey, type TaskStatus, type Tone } from "@/lib/labels";
import { progressPercent } from "@/lib/task";

const props = defineProps<{
  progress: number;
  status: TaskStatus;
  counts?: TaskCounts;
  cancelRequested?: boolean;
}>();

const { t } = useI18n();

const percent = computed(() => progressPercent(props.progress));
const indeterminate = computed(() => props.status === "running" && props.progress === 0);

const tone = computed<Tone>(() => {
  if (props.cancelRequested) return "warning";
  switch (props.status) {
    case "failed":
      return "danger";
    case "succeeded":
      return "success";
    case "running":
      return "info";
    case "partial":
      return "warning";
    default:
      return "muted";
  }
});

const progressClass: Record<Tone, string> = {
  success: "progress-success",
  info: "progress-info",
  warning: "progress-warning",
  danger: "progress-error",
  muted: "progress-neutral",
};

const label = computed(() => {
  if (props.status === "pending") return t("taskProgress.pending");
  if (indeterminate.value) return t("taskProgress.indeterminate");

  const counts = props.counts;
  const base =
    counts?.done !== undefined && counts.total !== undefined
      ? t("taskProgress.counts", {
          percent: percent.value,
          done: formatCount(counts.done),
          total: formatCount(counts.total),
        })
      : t("taskProgress.percent", { percent: percent.value });

  return props.cancelRequested ? `${base} ${t("taskProgress.cancelRequested")}` : base;
});
</script>

<template>
  <div
    class="grid min-w-[120px] gap-1"
    :data-tone="tone"
    :class="{ 'task-progress--indeterminate': indeterminate }"
  >
    <progress
      class="progress h-0.5 w-full"
      :class="progressClass[tone]"
      role="progressbar"
      :aria-label="t(taskStatusLabelKey(status))"
      aria-valuemin="0"
      aria-valuemax="100"
      :aria-valuenow="indeterminate ? undefined : percent"
      :value="indeterminate ? undefined : percent"
      max="100"
    />
    <p class="text-xs tabular-nums text-muted">{{ label }}</p>
  </div>
</template>

