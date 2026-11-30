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
  <div
    class="plan-task-strip flex flex-wrap items-center justify-between gap-3 rounded-xs border border-line bg-base-200 p-3"
    data-testid="plan-task-strip"
  >
    <div class="min-w-0 flex-1 basis-[260px]">
      <TaskProgress
        :progress="task.progress"
        :status="task.status"
        :counts="task.counts"
        :cancel-requested="Boolean(task.cancel_requested)"
      />
    </div>
    <div class="flex flex-wrap gap-2">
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
