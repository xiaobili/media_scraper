<script setup lang="ts">
import { useMutation, useQuery, useQueryClient } from "@tanstack/vue-query";
import { computed, ref, watch } from "vue";
import { useI18n } from "vue-i18n";
import { RouterLink, useRoute } from "vue-router";
import { getLibrary } from "@/api/libraries";
import { normalizeError } from "@/api/normalize";
import { confirmPlan, executePlan, getPlan, retryFailedPlanItems, undoPlan } from "@/api/plans";
import { queryKeys } from "@/api/query-keys";
import { cancelTask, getTask, listTasks } from "@/api/tasks";
import Banner from "@/components/base/Banner.vue";
import ConfirmDialog from "@/components/base/ConfirmDialog.vue";
import ErrorState from "@/components/base/ErrorState.vue";
import ReadOnlyBadge from "@/components/base/ReadOnlyBadge.vue";
import RelativeTime from "@/components/base/RelativeTime.vue";
import StatusBadge from "@/components/base/StatusBadge.vue";
import ConfirmArm from "@/components/plans/ConfirmArm.vue";
import PlanActionBar from "@/components/plans/PlanActionBar.vue";
import PlanLedger from "@/components/plans/PlanLedger.vue";
import PlanSummaryBar from "@/components/plans/PlanSummaryBar.vue";
import SeriesSidecars from "@/components/plans/SeriesSidecars.vue";
import PlanTaskStrip from "@/components/plans/PlanTaskStrip.vue";
import TaskDrawer from "@/components/tasks/TaskDrawer.vue";
import { translateError } from "@/i18n/errors";
import { planItemCounts } from "@/lib/plan";
import { planModeLabelKey, planStatusLabelKey, toneForPlanStatus } from "@/lib/labels";
import { useToastStore } from "@/stores/toast";

const { t } = useI18n();
const translate = (key: string): string => t(key);
const route = useRoute();
const queryClient = useQueryClient();
const toast = useToastStore();
const planId = computed(() => Number(route.params.id));

const planQuery = useQuery({
  queryKey: computed(() => queryKeys.plan(planId.value)),
  queryFn: () => getPlan(planId.value),
  staleTime: 10_000,
  retry: 1,
});

const plan = computed(() => planQuery.data.value ?? null);
const loading = computed(() => planQuery.isPending.value);

const planError = computed(() => {
  const error = planQuery.error.value;
  return error ? normalizeError(error) : null;
});

const libraryQuery = useQuery({
  queryKey: computed(() => queryKeys.library(plan.value?.library_id ?? 0)),
  queryFn: () => getLibrary(plan.value?.library_id as number),
  enabled: computed(() => plan.value !== null),
  staleTime: 60_000,
});

const library = computed(() => libraryQuery.data.value ?? null);
const libraryError = computed(() => Boolean(libraryQuery.error.value));
const writableKnown = computed(() => library.value !== null);
const readOnly = computed(() => library.value !== null && !library.value.effective_writable);
const readOnlyReason = computed(() => library.value?.read_only_reason ?? t("plan.readOnlyUnknown"));

const title = computed(() => {
  const value = plan.value;
  if (!value) return t("plan.detailTitle");
  const base = value.kind === "undo" ? t("plan.kind.undo") : t("plan.detailTitle");
  return `${base} #${value.id}`;
});

const statusLabel = computed(() => (plan.value ? t(planStatusLabelKey(plan.value.status)) : ""));
const statusTone = computed(() => (plan.value ? toneForPlanStatus(plan.value.status) : "muted"));
const modeLabel = computed(() => (plan.value ? t(planModeLabelKey(plan.value.mode)) : ""));
const itemCount = computed(() =>
  plan.value ? (plan.value.summary.items ?? plan.value.items.length) : 0,
);

const resultLine = computed(() => {
  const value = plan.value;
  if (!value) return null;
  if (!["completed", "partial", "failed"].includes(value.status)) return null;
  const counts = planItemCounts(value.items);
  return t("plan.result", {
    succeeded: counts.succeeded,
    skipped: counts.skipped,
    failed: counts.failed,
  });
});

const armOpen = ref(false);
const executeOpen = ref(false);
const undoOpen = ref(false);
const cancelOpen = ref(false);
const actionLocked = ref(false);
const actionError = ref("");
const trackedTaskId = ref<number | null>(null);
const drawerTaskId = ref<number | null>(null);

watch(planId, () => {
  armOpen.value = false;
  executeOpen.value = false;
  undoOpen.value = false;
  cancelOpen.value = false;
  actionLocked.value = false;
  actionError.value = "";
  trackedTaskId.value = null;
  drawerTaskId.value = null;
});

function handleActionError(error: unknown): void {
  const appError = normalizeError(error);
  actionError.value = translateError(translate, appError.code, appError.message);
}

const confirmMutation = useMutation({
  mutationFn: (id: number) => confirmPlan(id),
  onMutate: () => {
    actionError.value = "";
  },
  onSuccess: (updated) => {
    queryClient.setQueryData(queryKeys.plan(planId.value), updated);
    void queryClient.invalidateQueries({ queryKey: queryKeys.plansRoot });
    toast.push("success", t("plan.confirm.done"));
    armOpen.value = false;
  },
  onError: handleActionError,
  onSettled: () => {
    actionLocked.value = false;
  },
});

const executeMutation = useMutation({
  mutationFn: (id: number) => executePlan(id),
  onMutate: () => {
    actionError.value = "";
  },
  onSuccess: (task) => {
    trackedTaskId.value = task.id;
    void queryClient.invalidateQueries({ queryKey: queryKeys.planRoot });
    void queryClient.invalidateQueries({ queryKey: queryKeys.plansRoot });
    void queryClient.invalidateQueries({ queryKey: queryKeys.tasksRoot });
    toast.push("success", t("plan.execute.started"));
    executeOpen.value = false;
  },
  onError: handleActionError,
  onSettled: () => {
    actionLocked.value = false;
  },
});

const retryMutation = useMutation({
  mutationFn: (id: number) => retryFailedPlanItems(id),
  onMutate: () => {
    actionError.value = "";
  },
  onSuccess: (task) => {
    trackedTaskId.value = task.id;
    void queryClient.invalidateQueries({ queryKey: queryKeys.planRoot });
    void queryClient.invalidateQueries({ queryKey: queryKeys.plansRoot });
    void queryClient.invalidateQueries({ queryKey: queryKeys.tasksRoot });
    toast.push("success", t("plan.retry.started"));
  },
  onError: handleActionError,
  onSettled: () => {
    actionLocked.value = false;
  },
});

const undoMutation = useMutation({
  mutationFn: (id: number) => undoPlan(id),
  onMutate: () => {
    actionError.value = "";
  },
  onSuccess: (task) => {
    trackedTaskId.value = task.id;
    void queryClient.invalidateQueries({ queryKey: queryKeys.planRoot });
    void queryClient.invalidateQueries({ queryKey: queryKeys.plansRoot });
    void queryClient.invalidateQueries({ queryKey: queryKeys.tasksRoot });
    toast.push("success", t("plan.undo.started"));
    undoOpen.value = false;
  },
  onError: handleActionError,
  onSettled: () => {
    actionLocked.value = false;
  },
});

const cancelMutation = useMutation({
  mutationFn: (taskId: number) => cancelTask(taskId),
  onMutate: () => {
    actionError.value = "";
  },
  onSuccess: (updated) => {
    queryClient.setQueryData(queryKeys.task(updated.id), updated);
    void queryClient.invalidateQueries({ queryKey: queryKeys.tasksRoot });
    toast.push("success", t("plan.cancel.started"));
    cancelOpen.value = false;
  },
  onError: handleActionError,
  onSettled: () => {
    actionLocked.value = false;
  },
});

const busy = computed(
  () =>
    actionLocked.value ||
    confirmMutation.isPending.value ||
    executeMutation.isPending.value ||
    retryMutation.isPending.value ||
    undoMutation.isPending.value ||
    cancelMutation.isPending.value,
);

const dialogOpen = computed(() => executeOpen.value || undoOpen.value || cancelOpen.value);

function openArm(): void {
  if (busy.value) return;
  armOpen.value = true;
}

function confirmArm(): void {
  if (busy.value) return;
  actionLocked.value = true;
  confirmMutation.mutate(planId.value);
}

function openExecute(): void {
  if (busy.value || readOnly.value) return;
  executeOpen.value = true;
}

function confirmExecute(): void {
  if (busy.value) return;
  actionLocked.value = true;
  executeMutation.mutate(planId.value);
}

function retryFailed(): void {
  if (busy.value || readOnly.value) return;
  actionLocked.value = true;
  retryMutation.mutate(planId.value);
}

function openUndo(): void {
  if (busy.value || readOnly.value) return;
  undoOpen.value = true;
}

function confirmUndo(): void {
  if (busy.value) return;
  actionLocked.value = true;
  undoMutation.mutate(planId.value);
}

const activeTaskType = computed<"execute" | "undo" | null>(() => {
  const value = plan.value;
  if (!value) return null;
  if (value.status === "undoing") return "undo";
  if (value.status === "executing") return value.kind === "undo" ? "undo" : "execute";
  return null;
});

const planTasksQuery = useQuery({
  queryKey: computed(() => {
    const value = plan.value;
    const type = activeTaskType.value;
    if (value === null || type === null) return ["plan-active-task", "none"] as const;
    return queryKeys.tasks({ type, library_id: value.library_id, page_size: 50 });
  }),
  queryFn: () =>
    listTasks({
      type: activeTaskType.value as "execute" | "undo",
      library_id: plan.value?.library_id as number,
      page_size: 50,
    }),
  enabled: computed(() => activeTaskType.value !== null && plan.value !== null),
  refetchInterval: 3_000,
});

const matchedTask = computed(() => {
  const value = plan.value;
  if (!value) return null;
  return (
    planTasksQuery.data.value?.items.find(
      (task) =>
        task.plan_id === value.id && (task.status === "pending" || task.status === "running"),
    ) ?? null
  );
});

const trackedTaskQuery = useQuery({
  queryKey: computed(() => queryKeys.task(trackedTaskId.value ?? 0)),
  queryFn: () => getTask(trackedTaskId.value as number),
  enabled: computed(() => trackedTaskId.value !== null),
  refetchInterval: (query) => {
    const status = query.state.data?.status;
    return status === "pending" || status === "running" ? 2_000 : false;
  },
});

const displayTask = computed(() => trackedTaskQuery.data.value ?? matchedTask.value);
const showTaskStrip = computed(
  () =>
    (plan.value?.status === "executing" || plan.value?.status === "undoing") &&
    displayTask.value !== null,
);
const canCancelTask = computed(
  () =>
    displayTask.value !== null &&
    (displayTask.value.status === "pending" || displayTask.value.status === "running"),
);

function viewTask(): void {
  if (displayTask.value === null) return;
  drawerTaskId.value = displayTask.value.id;
}

function openCancel(): void {
  if (!canCancelTask.value || busy.value) return;
  cancelOpen.value = true;
}

function confirmCancel(): void {
  const task = displayTask.value;
  if (!task || busy.value) return;
  actionLocked.value = true;
  cancelMutation.mutate(task.id);
}

function onDrawerOpen(open: boolean): void {
  if (!open) drawerTaskId.value = null;
}

function onExecuteOpen(open: boolean): void {
  if (!open) executeOpen.value = false;
}

function onUndoOpen(open: boolean): void {
  if (!open) undoOpen.value = false;
}

function onCancelOpen(open: boolean): void {
  if (!open) cancelOpen.value = false;
}
</script>

<template>
  <div class="page plan-detail" data-testid="plan-detail">
    <ErrorState
      v-if="planError"
      :code="planError.code"
      :title="t('plan.detailTitle')"
      :message="planError.message"
      retryable
      @retry="planQuery.refetch()"
    />

    <div
      v-else-if="loading"
      class="plan-detail__skeleton"
      data-testid="plan-skeleton"
      aria-busy="true"
    >
      <div class="skeleton skeleton--title" />
      <div class="skeleton skeleton--line" />
      <div class="skeleton skeleton--block" />
    </div>

    <template v-else-if="plan">
      <header class="plan-detail__header">
        <RouterLink
          class="plan-detail__back"
          data-testid="plan-back"
          :to="{ name: 'plans', query: { library_id: plan.library_id } }"
        >
          {{ t("plan.backToList") }}
        </RouterLink>

        <div class="plan-detail__heading">
          <h1 data-testid="plan-title">{{ title }}</h1>
          <StatusBadge data-testid="plan-status" :tone="statusTone" :label="statusLabel" />
          <ReadOnlyBadge
            v-if="!writableKnown || readOnly"
            :writable="false"
            :reason="readOnlyReason"
          />
        </div>

        <p class="plan-detail__meta">
          <span>{{ modeLabel }}</span>
          <span>· {{ t("plan.summary.items", { count: itemCount }) }}</span>
          <span>· <RelativeTime :ms="plan.created_at_ms" /></span>
        </p>

        <p v-if="plan.kind === 'undo' && plan.undo_of_plan_id !== null" class="plan-detail__chain">
          <RouterLink
            data-testid="plan-original-link"
            :to="{ name: 'planDetail', params: { id: plan.undo_of_plan_id } }"
          >
            {{ t("plan.chain.undoOf", { plan: plan.undo_of_plan_id }) }}
          </RouterLink>
        </p>

        <Banner v-if="readOnly" tone="warning">
          <strong>{{ t("library.readOnlyTitle") }}</strong>
          {{ readOnlyReason }}
        </Banner>
        <Banner v-else-if="libraryError" tone="warning">
          {{ t("plan.libraryError") }}
        </Banner>

        <p v-if="actionError && !dialogOpen" class="plan-detail__error" role="alert">
          {{ actionError }}
        </p>

        <PlanActionBar
          :plan="plan"
          :read-only="readOnly"
          :writable-known="writableKnown"
          :read-only-reason="readOnlyReason"
          :busy="busy"
          @confirm="openArm"
          @execute="openExecute"
          @retry-failed="retryFailed"
          @undo="openUndo"
        />

        <ConfirmArm
          v-if="armOpen"
          :count="itemCount"
          :busy="busy"
          @confirm="confirmArm"
          @cancel="armOpen = false"
        />

        <PlanTaskStrip
          v-if="showTaskStrip && displayTask"
          :task="displayTask"
          :can-cancel="canCancelTask"
          :busy="busy"
          @view="viewTask"
          @cancel="openCancel"
        />

        <p v-if="resultLine" class="plan-detail__result" data-testid="plan-result">
          {{ resultLine }}
        </p>
      </header>

      <PlanSummaryBar :plan="plan" />
      <SeriesSidecars :sidecars="plan.series_sidecars" />
      <PlanLedger :key="plan.id" :plan="plan" />

      <ConfirmDialog
        :open="executeOpen"
        :title="t('plan.execute.title', { count: itemCount })"
        :description="t('plan.execute.body')"
        :confirm-label="t('plan.actions.execute')"
        :cancel-label="t('common.cancel')"
        confirm-test-id="plan-execute-confirm"
        @update:open="onExecuteOpen"
        @confirm="confirmExecute"
      >
        <p v-if="actionError" class="plan-detail__dialog-error" role="alert">
          {{ actionError }}
        </p>
      </ConfirmDialog>

      <ConfirmDialog
        :open="undoOpen"
        :title="t('plan.undo.title')"
        :description="t('plan.undo.body', { count: itemCount })"
        :confirm-label="t('plan.actions.undo')"
        :cancel-label="t('common.cancel')"
        danger
        confirm-test-id="plan-undo-confirm"
        @update:open="onUndoOpen"
        @confirm="confirmUndo"
      >
        <p v-if="actionError" class="plan-detail__dialog-error" role="alert">
          {{ actionError }}
        </p>
      </ConfirmDialog>

      <ConfirmDialog
        :open="cancelOpen"
        :title="t('plan.cancel.title')"
        :description="t('plan.cancel.body')"
        :confirm-label="t('plan.actions.cancelTask')"
        :cancel-label="t('common.cancel')"
        confirm-test-id="plan-cancel-confirm"
        @update:open="onCancelOpen"
        @confirm="confirmCancel"
      >
        <p v-if="actionError" class="plan-detail__dialog-error" role="alert">
          {{ actionError }}
        </p>
      </ConfirmDialog>

      <TaskDrawer
        :open="drawerTaskId !== null"
        :task-id="drawerTaskId"
        @update:open="onDrawerOpen"
      />
    </template>
  </div>
</template>

<style scoped>
.plan-detail {
  display: grid;
  gap: var(--space-5);
}

.plan-detail__header {
  display: grid;
  gap: var(--space-3);
}

.plan-detail__back {
  color: var(--info);
  font-size: var(--text-sm);
  text-decoration: none;
}

.plan-detail__heading {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-3);
}

.plan-detail__heading h1 {
  font-size: var(--text-2xl);
}

.plan-detail__meta {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
  color: var(--text-muted);
  font-size: var(--text-sm);
}

.plan-detail__chain a {
  color: var(--info);
  font-size: var(--text-sm);
}

.plan-detail__result {
  font-family: var(--font-mono);
  font-size: var(--text-sm);
  font-variant-numeric: tabular-nums;
}

.plan-detail__error {
  color: var(--danger);
  font-size: var(--text-sm);
}

.plan-detail__dialog-error {
  color: var(--danger);
  font-size: var(--text-sm);
}

.plan-detail__skeleton {
  display: grid;
  gap: var(--space-3);
}

.plan-detail__skeleton .skeleton {
  min-height: 18px;
  border-radius: var(--radius-1);
  background: var(--surface-3);
}

.plan-detail__skeleton .skeleton--title {
  width: 40%;
  min-height: 32px;
}

.plan-detail__skeleton .skeleton--block {
  min-height: 160px;
}
</style>
