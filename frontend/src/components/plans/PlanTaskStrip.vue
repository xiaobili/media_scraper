<script setup lang="ts">
import { useI18n } from "vue-i18n";
import AppButton from "@/components/base/AppButton.vue";
import TaskProgress from "@/components/tasks/TaskProgress.vue";
import type { TaskSummary } from "@/domain/task";

withDefaults(
  defineProps<{
    task: TaskSummary;
    canCancel: boolean;
    busy?: boolean;
  }>(),
  { busy: false },
);

const emit = defineEmits<{
  view: [];
  cancel: [];
}>();

const { t } = useI18n();
</script>

<template>
  <div class="plan-task-strip" data-testid="plan-task-strip">
    <div class="plan-task-strip__progress">
      <TaskProgress
        :progress="task.progress"
        :status="task.status"
        :counts="task.counts"
        :cancel-requested="Boolean(task.cancel_requested)"
      />
    </div>
    <div class="plan-task-strip__actions">
      <AppButton data-testid="plan-task-view" @click="emit('view')">
        {{ t("plan.actions.viewTask") }}
      </AppButton>
      <AppButton
        v-if="canCancel"
        data-testid="plan-task-cancel"
        variant="danger"
        :disabled="busy"
        @click="emit('cancel')"
      >
        {{ t("plan.actions.cancelTask") }}
      </AppButton>
    </div>
  </div>
</template>

<style scoped>
.plan-task-strip {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-3);
  padding: var(--space-3);
  border: 1px solid var(--line);
  background: var(--surface-1);
}

.plan-task-strip__progress {
  flex: 1 1 260px;
  min-width: 0;
}

.plan-task-strip__actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
}
</style>
