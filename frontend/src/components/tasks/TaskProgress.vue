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
    class="task-progress"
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
    <p class="task-progress__label">{{ label }}</p>
  </div>
</template>

<style scoped>
.task-progress {
  display: grid;
  gap: var(--space-1);
  min-width: 120px;
}

.task-progress__track {
  height: 2px;
  overflow: hidden;
  background: var(--line);
}

.task-progress__bar {
  display: block;
  height: 100%;
  background: var(--text-faint);
  transition: width 200ms ease-out;
}

.task-progress[data-tone="success"] .task-progress__bar {
  background: var(--success);
}

.task-progress[data-tone="info"] .task-progress__bar {
  background: var(--info);
}

.task-progress[data-tone="warning"] .task-progress__bar {
  background: var(--warning);
}

.task-progress[data-tone="danger"] .task-progress__bar {
  background: var(--danger);
}

.task-progress--indeterminate .task-progress__track {
  position: relative;
}

.task-progress--indeterminate .task-progress__bar {
  position: absolute;
  width: 35%;
  animation: task-progress-slide 1.2s linear infinite;
}

.task-progress__label {
  color: var(--text-muted);
  font-size: var(--text-xs);
  font-variant-numeric: tabular-nums;
}

@keyframes task-progress-slide {
  from {
    transform: translateX(-100%);
  }
  to {
    transform: translateX(285%);
  }
}

@media (prefers-reduced-motion: reduce) {
  .task-progress__bar {
    transition-duration: 0.01ms;
  }

  .task-progress--indeterminate .task-progress__bar {
    animation-duration: 0.01ms;
  }
}
</style>
