<script setup lang="ts">
import { useMutation, useQuery, useQueryClient } from "@tanstack/vue-query";
import { computed, onScopeDispose, ref, watch } from "vue";
import { useI18n } from "vue-i18n";
import { RouterLink } from "vue-router";
import { cancelTask, getTask, listTaskLogs, retryTask } from "@/api/tasks";
import { normalizeError } from "@/api/normalize";
import { queryKeys } from "@/api/query-keys";
import AppButton from "@/components/base/AppButton.vue";
import Banner from "@/components/base/Banner.vue";
import Drawer from "@/components/base/Drawer.vue";
import StatusBadge from "@/components/base/StatusBadge.vue";
import type { Task, TaskLog } from "@/domain/task";
import { translateError } from "@/i18n/errors";
import { formatCount, formatDateTime } from "@/lib/format";
import { taskStatusLabelKey, taskTypeLabelKey, toneForTaskStatus } from "@/lib/labels";
import { activeDurationMs, canCancel, canRetry, durationText, planIdForTask } from "@/lib/task";
import { useToastStore } from "@/stores/toast";

const props = defineProps<{
  open: boolean;
  taskId: number | null;
}>();

const emit = defineEmits<{
  "update:open": [value: boolean];
  retried: [task: Task];
}>();

const { t, te } = useI18n();
const translate = (key: string): string => t(key);
const toast = useToastStore();
const queryClient = useQueryClient();

const taskQueryKey = computed(() =>
  props.taskId === null ? (["task", "none"] as const) : queryKeys.task(props.taskId),
);
const enabled = computed(() => props.open && props.taskId !== null);

const taskQuery = useQuery({
  queryKey: taskQueryKey,
  queryFn: () => getTask(props.taskId as number),
  enabled,
  refetchInterval: (query) => {
    const status = query.state.data?.status;
    return status === "pending" || status === "running" ? 3_000 : false;
  },
});

const task = computed<Task | null>(() => taskQuery.data.value ?? null);
const taskError = computed(() => {
  const error = taskQuery.error.value;
  if (!error) return "";
  const appError = normalizeError(error);
  return translateError(translate, appError.code, appError.message);
});

const logEntries = ref<TaskLog[]>([]);
const lastLogId = ref(0);
const logsLoading = ref(false);
const logsError = ref("");
let logsTimer: ReturnType<typeof setInterval> | null = null;
let activeRequest = 0;

async function loadLogs(): Promise<void> {
  const id = props.taskId;
  if (id === null || !props.open) return;
  const request = ++activeRequest;
  logsLoading.value = true;
  logsError.value = "";
  try {
    const entries = await listTaskLogs(id, { after_id: lastLogId.value, limit: 500 });
    if (request !== activeRequest || props.taskId !== id) return;
    if (entries.length > 0) {
      logEntries.value = [...logEntries.value, ...entries];
      lastLogId.value = entries[entries.length - 1]!.id;
    }
  } catch (error) {
    if (request !== activeRequest) return;
    const appError = normalizeError(error);
    logsError.value = translateError(translate, appError.code, appError.message);
  } finally {
    if (request === activeRequest) logsLoading.value = false;
  }
}

function stopLogPolling(): void {
  if (logsTimer !== null) {
    clearInterval(logsTimer);
    logsTimer = null;
  }
}

function startLogPolling(): void {
  if (logsTimer !== null || !props.open || props.taskId === null) return;
  logsTimer = setInterval(() => void loadLogs(), 3_000);
}

watch(
  () => [props.open, props.taskId] as const,
  ([open, id]) => {
    stopLogPolling();
    activeRequest++;
    logEntries.value = [];
    lastLogId.value = 0;
    logsError.value = "";
    if (open && id !== null) void loadLogs();
  },
  { immediate: true },
);

watch(
  () => task.value?.status,
  (status, previous) => {
    if (!props.open || props.taskId === null) return;
    if (status === "pending" || status === "running") {
      startLogPolling();
    } else if (previous === "pending" || previous === "running") {
      stopLogPolling();
      void loadLogs();
    }
  },
  { immediate: true },
);

onScopeDispose(stopLogPolling);

const typeLabel = computed(() => (task.value ? t(taskTypeLabelKey(task.value.type)) : ""));
const statusLabel = computed(() => (task.value ? t(taskStatusLabelKey(task.value.status)) : ""));
const statusTone = computed(() => (task.value ? toneForTaskStatus(task.value.status) : "muted"));
const duration = computed(() => {
  const value = task.value;
  if (!value) return "";
  const text = durationText(activeDurationMs(value));
  return t(text.key, text);
});
const countEntries = computed(() =>
  Object.entries(task.value?.counts ?? {}).filter(([, value]) => typeof value === "number"),
);
const paramEntries = computed(() => Object.entries(task.value?.params ?? {}));
const resultEntries = computed(() => Object.entries(task.value?.result ?? {}));
const planId = computed(() => (task.value ? planIdForTask(task.value) : null));

const canCancelTask = computed(() => task.value !== null && canCancel(task.value.status));
const canRetryTask = computed(() => task.value !== null && canRetry(task.value.status));

const actionError = ref("");

function handleActionError(error: unknown): void {
  const appError = normalizeError(error);
  actionError.value = translateError(translate, appError.code, appError.message);
}

const cancelMutation = useMutation({
  mutationFn: () => cancelTask(props.taskId as number),
  onSuccess: (updated) => {
    queryClient.setQueryData(queryKeys.task(updated.id), updated);
    void queryClient.invalidateQueries({ queryKey: queryKeys.tasksRoot });
    toast.push("success", t("task.cancelled"));
  },
  onError: handleActionError,
});

const retryMutation = useMutation({
  mutationFn: () => retryTask(props.taskId as number),
  onSuccess: (created) => {
    void queryClient.invalidateQueries({ queryKey: queryKeys.tasksRoot });
    toast.push("success", t("task.retried"));
    emit("retried", created);
  },
  onError: handleActionError,
});

const cancelling = computed(() => cancelMutation.isPending.value);
const retrying = computed(() => retryMutation.isPending.value);

function requestCancel(): void {
  actionError.value = "";
  cancelMutation.mutate();
}

function requestRetry(): void {
  actionError.value = "";
  retryMutation.mutate();
}

function onOpenChange(value: boolean): void {
  emit("update:open", value);
}

function formatOptional(ms: number | null): string {
  return ms === null ? t("common.notAvailable") : formatDateTime(ms);
}

function displayValue(value: unknown): string {
  if (typeof value === "string") return value;
  return JSON.stringify(value) ?? String(value);
}

function logLevelLabel(level: string): string {
  const key = `task.logLevel.${level}`;
  return te(key) ? t(key) : level;
}
</script>

<template>
  <Drawer
    :open="open"
    :title="taskId === null ? t('task.title') : t('task.detailTitle', { id: taskId })"
    :description="t('task.detailDescription')"
    @update:open="onOpenChange"
  >
    <p v-if="taskQuery.isPending.value" class="task-drawer__muted" aria-busy="true">
      {{ t("common.loading") }}
    </p>

    <Banner v-else-if="taskError" tone="danger">{{ taskError }}</Banner>

    <template v-else-if="task">
      <header class="task-drawer__header">
        <StatusBadge :tone="statusTone" :label="statusLabel" />
        <span class="task-drawer__type">{{ typeLabel }}</span>
      </header>

      <Banner v-if="task.error_message" tone="danger">
        <strong v-if="task.error_code">{{ task.error_code }}</strong>
        {{ task.error_message }}
      </Banner>

      <p v-if="task.retry_of_task_id !== null" class="task-drawer__retry">
        {{ t("task.retryOf", { id: task.retry_of_task_id }) }}
      </p>

      <dl class="task-drawer__facts">
        <div>
          <dt>{{ t("task.library") }}</dt>
          <dd>{{ task.library_id ?? t("common.notAvailable") }}</dd>
        </div>
        <div>
          <dt>{{ t("task.createdAt") }}</dt>
          <dd>{{ formatOptional(task.created_at_ms) }}</dd>
        </div>
        <div>
          <dt>{{ t("task.startedAt") }}</dt>
          <dd>{{ formatOptional(task.started_at_ms) }}</dd>
        </div>
        <div>
          <dt>{{ t("task.finishedAt") }}</dt>
          <dd>{{ formatOptional(task.finished_at_ms) }}</dd>
        </div>
        <div>
          <dt>{{ t("task.duration") }}</dt>
          <dd>{{ duration }}</dd>
        </div>
      </dl>

      <section v-if="countEntries.length > 0" class="task-drawer__section">
        <h3>{{ t("task.counts") }}</h3>
        <dl class="task-drawer__kv">
          <div v-for="[key, value] in countEntries" :key="key">
            <dt>{{ key }}</dt>
            <dd>{{ formatCount(Number(value)) }}</dd>
          </div>
        </dl>
      </section>

      <section class="task-drawer__section">
        <h3>{{ t("task.params") }}</h3>
        <p v-if="paramEntries.length === 0" class="task-drawer__muted">
          {{ t("task.noParams") }}
        </p>
        <dl v-else class="task-drawer__kv">
          <div v-for="[key, value] in paramEntries" :key="key">
            <dt>{{ key }}</dt>
            <dd>{{ displayValue(value) }}</dd>
          </div>
        </dl>
      </section>

      <section class="task-drawer__section">
        <h3>{{ t("task.result") }}</h3>
        <p v-if="resultEntries.length === 0" class="task-drawer__muted">
          {{ t("task.noResult") }}
        </p>
        <dl v-else class="task-drawer__kv">
          <div v-for="[key, value] in resultEntries" :key="key">
            <dt>{{ key }}</dt>
            <dd>{{ displayValue(value) }}</dd>
          </div>
        </dl>
        <p v-if="planId !== null" class="task-drawer__plan">
          <RouterLink
            data-testid="task-drawer-plan"
            :to="{ name: 'planDetail', params: { id: planId } }"
          >
            {{ t("task.viewPlan") }}
          </RouterLink>
        </p>
      </section>

      <div v-if="canCancelTask || canRetryTask" class="task-drawer__actions">
        <AppButton v-if="canCancelTask" :loading="cancelling" @click="requestCancel">
          {{ t("task.cancel") }}
        </AppButton>
        <AppButton v-if="canRetryTask" :loading="retrying" @click="requestRetry">
          {{ t("task.retry") }}
        </AppButton>
      </div>
      <p v-if="actionError" class="task-drawer__error" role="alert">{{ actionError }}</p>

      <section class="task-drawer__section">
        <h3>{{ t("task.logs") }}</h3>
        <p v-if="logsError" class="task-drawer__error" role="alert">{{ logsError }}</p>
        <p v-if="logsLoading && logEntries.length === 0" class="task-drawer__muted">
          {{ t("common.loading") }}
        </p>
        <p v-else-if="logEntries.length === 0 && !logsError" class="task-drawer__muted">
          {{ t("task.noLogs") }}
        </p>
        <ol v-else class="task-drawer__logs">
          <li v-for="entry in logEntries" :key="entry.id">
            <div class="task-drawer__log-head">
              <time :datetime="new Date(entry.created_at_ms).toISOString()">
                {{ formatDateTime(entry.created_at_ms) }}
              </time>
              <span class="task-drawer__log-level">{{ logLevelLabel(entry.level) }}</span>
            </div>
            <p>{{ entry.message }}</p>
            <pre v-if="Object.keys(entry.detail).length > 0">{{
              JSON.stringify(entry.detail, null, 2)
            }}</pre>
          </li>
        </ol>
      </section>
    </template>
  </Drawer>
</template>

<style scoped>
.task-drawer__header {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-3);
  margin-bottom: var(--space-4);
}

.task-drawer__type {
  color: var(--text-muted);
  font-size: var(--text-sm);
}

.task-drawer__retry {
  margin-bottom: var(--space-3);
  color: var(--text-muted);
  font-family: var(--font-mono);
  font-size: var(--text-xs);
}

.task-drawer__facts,
.task-drawer__kv {
  display: grid;
  gap: var(--space-2);
  margin: 0 0 var(--space-4);
}

.task-drawer__facts > div,
.task-drawer__kv > div {
  display: grid;
  grid-template-columns: minmax(90px, auto) minmax(0, 1fr);
  gap: var(--space-3);
  font-size: var(--text-sm);
}

.task-drawer__facts dt,
.task-drawer__kv dt {
  color: var(--text-muted);
  font-family: var(--font-mono);
  font-size: var(--text-xs);
}

.task-drawer__facts dd,
.task-drawer__kv dd {
  margin: 0;
  overflow-wrap: anywhere;
}

.task-drawer__section {
  display: grid;
  gap: var(--space-2);
  margin-top: var(--space-4);
  padding-top: var(--space-4);
  border-top: 1px solid var(--line);
}

.task-drawer__section h3 {
  font-size: var(--text-sm);
  font-weight: var(--weight-semibold);
}

.task-drawer__plan a {
  color: var(--info);
  font-size: var(--text-sm);
}

.task-drawer__actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-3);
  margin-top: var(--space-4);
}

.task-drawer__muted {
  color: var(--text-muted);
  font-size: var(--text-sm);
}

.task-drawer__error {
  color: var(--danger);
  font-size: var(--text-sm);
}

.task-drawer__logs {
  display: grid;
  gap: var(--space-3);
  margin: 0;
  padding: 0;
  list-style: none;
}

.task-drawer__logs li {
  display: grid;
  gap: var(--space-1);
  padding: var(--space-3);
  border: 1px solid var(--line);
  background: var(--surface-1);
  font-size: var(--text-sm);
}

.task-drawer__log-head {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-3);
  color: var(--text-muted);
  font-family: var(--font-mono);
  font-size: var(--text-xs);
}

.task-drawer__log-level {
  color: var(--info);
}

.task-drawer__logs pre {
  max-width: 100%;
  overflow-x: auto;
  margin: 0;
  padding: var(--space-2);
  background: var(--surface-2);
  color: var(--text-muted);
  font-size: var(--text-xs);
}
</style>
