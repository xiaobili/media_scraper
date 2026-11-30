<script setup lang="ts">
import { computed, ref } from "vue";
import { useI18n } from "vue-i18n";
import TaskDrawer from "@/components/tasks/TaskDrawer.vue";
import { useTaskActivity } from "@/composables/useTaskActivity";
import { formatCount } from "@/lib/format";
import type { Tone } from "@/lib/labels";
import { progressPercent } from "@/lib/task";
import { useActivityStore } from "@/stores/activity";

const { t } = useI18n();
const activity = useActivityStore();
const { runningTasks, runningCount, failedCount, currentTask } = useTaskActivity();

const drawerTaskId = ref<number | null>(null);

const maxProgress = computed(() =>
  runningTasks.value.reduce((max, task) => Math.max(max, progressPercent(task.progress)), 0),
);

const dotClass = computed(() =>
  summary.value.tone === "info"
    ? "status-info"
    : summary.value.tone === "danger"
      ? "status-error"
      : "status-neutral",
);

const summary = computed<{ text: string; tone: Tone }>(() => {
  if (activity.connection === "offline") {
    return { text: t("activity.offline"), tone: "danger" };
  }
  if (runningCount.value > 0 && failedCount.value > 0) {
    return {
      text: t("activity.runningAndFailed", {
        running: formatCount(runningCount.value),
        failed: formatCount(failedCount.value),
      }),
      tone: "danger",
    };
  }
  if (runningCount.value > 0) {
    return maxProgress.value > 0
      ? {
          text: t("activity.runningProgress", {
            count: formatCount(runningCount.value),
            percent: maxProgress.value,
          }),
          tone: "info",
        }
      : {
          text: t("activity.running", { count: formatCount(runningCount.value) }),
          tone: "info",
        };
  }
  if (failedCount.value > 0) {
    return {
      text: t("activity.failed", { count: formatCount(failedCount.value) }),
      tone: "danger",
    };
  }
  return { text: t("activity.idle"), tone: "muted" };
});

function openTask(): void {
  if (currentTask.value) drawerTaskId.value = currentTask.value.id;
}

function onDrawerOpen(open: boolean): void {
  if (!open) drawerTaskId.value = null;
}
</script>

<template>
  <button
    type="button"
    class="inline-flex min-h-8 items-center gap-2 rounded-xs border border-line bg-base-300 px-3 text-xs text-muted disabled:cursor-default data-[tone=info]:text-info data-[tone=danger]:text-error"
    :data-tone="summary.tone"
    data-testid="activity-pill"
    :aria-label="summary.text"
    :disabled="!currentTask"
    @click="openTask"
  >
    <span class="status status-xs" :class="dotClass" aria-hidden="true" />
    <span>{{ summary.text }}</span>
  </button>

  <TaskDrawer :open="drawerTaskId !== null" :task-id="drawerTaskId" @update:open="onDrawerOpen" />
</template>

