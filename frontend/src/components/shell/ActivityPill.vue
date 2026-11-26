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
    class="activity-pill"
    :data-tone="summary.tone"
    data-testid="activity-pill"
    :aria-label="summary.text"
    :disabled="!currentTask"
    @click="openTask"
  >
    <span class="activity-pill__dot" aria-hidden="true" />
    <span aria-live="polite">{{ summary.text }}</span>
  </button>

  <TaskDrawer :open="drawerTaskId !== null" :task-id="drawerTaskId" @update:open="onDrawerOpen" />
</template>

<style scoped>
.activity-pill {
  display: inline-flex;
  align-items: center;
  gap: var(--space-2);
  min-height: var(--control);
  padding: 0 var(--space-3);
  border: 1px solid var(--line);
  border-radius: var(--radius-2);
  background: var(--surface-2);
  color: var(--text-muted);
  font-size: var(--text-xs);
  cursor: pointer;
}

.activity-pill:hover:not(:disabled) {
  color: var(--text);
}

.activity-pill:disabled {
  cursor: default;
}

.activity-pill__dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--text-faint);
}

.activity-pill[data-tone="info"] .activity-pill__dot {
  background: var(--info);
}

.activity-pill[data-tone="danger"] .activity-pill__dot {
  background: var(--danger);
}

.activity-pill[data-tone="info"] {
  color: var(--info);
}

.activity-pill[data-tone="danger"] {
  color: var(--danger);
}
</style>
