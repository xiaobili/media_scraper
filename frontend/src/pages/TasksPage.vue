<script setup lang="ts">
import { useMutation, useQuery, useQueryClient } from "@tanstack/vue-query";
import { computed, ref } from "vue";
import { useI18n } from "vue-i18n";
import { RouterLink, useRoute, useRouter } from "vue-router";
import { listLibraries } from "@/api/libraries";
import { normalizeError } from "@/api/normalize";
import { queryKeys } from "@/api/query-keys";
import { cancelTask, listTasks, retryTask } from "@/api/tasks";
import AppButton from "@/components/base/AppButton.vue";
import EmptyState from "@/components/base/EmptyState.vue";
import ErrorState from "@/components/base/ErrorState.vue";
import RelativeTime from "@/components/base/RelativeTime.vue";
import StatusBadge from "@/components/base/StatusBadge.vue";
import TaskDrawer from "@/components/tasks/TaskDrawer.vue";
import TaskProgress from "@/components/tasks/TaskProgress.vue";
import {
  TASK_STATUSES,
  TASK_TYPES,
  type TaskStatus,
  type TaskSummary,
  type TaskType,
} from "@/domain/task";
import { translateError } from "@/i18n/errors";
import { formatCount } from "@/lib/format";
import { taskStatusLabelKey, taskTypeLabelKey, toneForTaskStatus } from "@/lib/labels";
import { canCancel, canRetry, planIdForTask } from "@/lib/task";
import { parseTaskFilters, taskFilterQuery, type TaskListFilters } from "@/lib/task-filters";
import { useToastStore } from "@/stores/toast";

const { t } = useI18n();
const translate = (key: string): string => t(key);
const route = useRoute();
const router = useRouter();
const queryClient = useQueryClient();
const toast = useToastStore();

const filters = computed(() => parseTaskFilters(route.query));
const tasksQuery = useQuery({
  queryKey: computed(() => queryKeys.tasks(filters.value)),
  queryFn: () => listTasks(filters.value),
  retry: 1,
  staleTime: 5_000,
});
const librariesQuery = useQuery({
  queryKey: queryKeys.libraries,
  queryFn: listLibraries,
  staleTime: 60_000,
});

const tasks = computed(() => tasksQuery.data.value?.items ?? []);
const total = computed(() => tasksQuery.data.value?.total ?? 0);
const pageCount = computed(() => Math.max(1, Math.ceil(total.value / filters.value.page_size)));
const libraries = computed(() => librariesQuery.data.value ?? []);
const loading = computed(() => tasksQuery.isPending.value);
const tasksError = computed(() => {
  const error = tasksQuery.error.value;
  if (!error) return null;
  return normalizeError(error);
});

const actionError = ref("");
const cancellingId = ref<number | null>(null);
const retryingId = ref<number | null>(null);
const drawerTaskId = ref<number | null>(null);

function handleActionError(error: unknown): void {
  const appError = normalizeError(error);
  actionError.value = translateError(translate, appError.code, appError.message);
}

const cancelMutation = useMutation({
  mutationFn: (id: number) => cancelTask(id),
  onMutate: (id) => {
    cancellingId.value = id;
    actionError.value = "";
  },
  onSuccess: () => {
    void queryClient.invalidateQueries({ queryKey: queryKeys.tasksRoot });
    toast.push("success", t("task.cancelled"));
  },
  onError: handleActionError,
  onSettled: () => {
    cancellingId.value = null;
  },
});

const retryMutation = useMutation({
  mutationFn: (id: number) => retryTask(id),
  onMutate: (id) => {
    retryingId.value = id;
    actionError.value = "";
  },
  onSuccess: (created) => {
    void queryClient.invalidateQueries({ queryKey: queryKeys.tasksRoot });
    toast.push("success", t("task.retried"));
    drawerTaskId.value = created.id;
  },
  onError: handleActionError,
  onSettled: () => {
    retryingId.value = null;
  },
});

type TaskFilterPatch = {
  status?: TaskStatus | undefined;
  type?: TaskType | undefined;
  library_id?: number | undefined;
  page?: number;
  page_size?: number;
};

function updateFilter(patch: TaskFilterPatch): void {
  const next: TaskListFilters = {
    page: patch.page ?? 1,
    page_size: patch.page_size ?? filters.value.page_size,
  };
  const status = "status" in patch ? patch.status : filters.value.status;
  if (status !== undefined) next.status = status;
  const type = "type" in patch ? patch.type : filters.value.type;
  if (type !== undefined) next.type = type;
  const libraryId = "library_id" in patch ? patch.library_id : filters.value.library_id;
  if (libraryId !== undefined) next.library_id = libraryId;
  void router.push({ query: taskFilterQuery(next) });
}

function onStatusChange(event: Event): void {
  const value = (event.target as HTMLSelectElement).value;
  updateFilter({ status: value === "" ? undefined : (value as TaskStatus) });
}

function onTypeChange(event: Event): void {
  const value = (event.target as HTMLSelectElement).value;
  updateFilter({ type: value === "" ? undefined : (value as TaskType) });
}

function onLibraryChange(event: Event): void {
  const value = (event.target as HTMLSelectElement).value;
  updateFilter({ library_id: value === "" ? undefined : Number(value) });
}

function onPageSizeChange(event: Event): void {
  updateFilter({ page_size: Number((event.target as HTMLSelectElement).value), page: 1 });
}

function goToPage(page: number): void {
  updateFilter({ page });
}

function refresh(): void {
  void queryClient.invalidateQueries({ queryKey: queryKeys.tasksRoot });
}

function libraryName(id: number | null | undefined): string {
  if (id === null || id === undefined) return t("common.notAvailable");
  return libraries.value.find((library) => library.id === id)?.name ?? t("common.notAvailable");
}

function onDrawerOpen(open: boolean): void {
  if (!open) drawerTaskId.value = null;
}

function viewTaskPlan(task: TaskSummary): void {
  const planId = planIdForTask(task);
  if (planId !== null) void router.push({ name: "planDetail", params: { id: planId } });
}
</script>

<template>
  <div class="page tasks-page">
    <header class="tasks-page__header">
      <div class="tasks-page__heading">
        <h1>{{ t("task.title") }}</h1>
        <p>{{ t("task.description") }}</p>
      </div>
      <AppButton data-testid="task-refresh" @click="refresh">{{ t("common.refresh") }}</AppButton>
    </header>

    <div class="tasks-page__filters">
      <label class="tasks-page__filter">
        <span>{{ t("task.filters.status") }}</span>
        <select
          data-testid="task-status-filter"
          :value="filters.status ?? ''"
          @change="onStatusChange"
        >
          <option value="">{{ t("task.filters.all") }}</option>
          <option v-for="status in TASK_STATUSES" :key="status" :value="status">
            {{ t(taskStatusLabelKey(status)) }}
          </option>
        </select>
      </label>

      <label class="tasks-page__filter">
        <span>{{ t("task.filters.type") }}</span>
        <select data-testid="task-type-filter" :value="filters.type ?? ''" @change="onTypeChange">
          <option value="">{{ t("task.filters.all") }}</option>
          <option v-for="type in TASK_TYPES" :key="type" :value="type">
            {{ t(taskTypeLabelKey(type)) }}
          </option>
        </select>
      </label>

      <label class="tasks-page__filter">
        <span>{{ t("task.filters.library") }}</span>
        <select
          data-testid="task-library-filter"
          :value="filters.library_id ?? ''"
          @change="onLibraryChange"
        >
          <option value="">{{ t("task.filters.all") }}</option>
          <option v-for="library in libraries" :key="library.id" :value="library.id">
            {{ library.name }}
          </option>
        </select>
      </label>

      <label class="tasks-page__filter">
        <span>{{ t("task.pageSize") }}</span>
        <select data-testid="task-page-size" :value="filters.page_size" @change="onPageSizeChange">
          <option value="50">50</option>
          <option value="100">100</option>
          <option value="200">200</option>
        </select>
      </label>
    </div>

    <p v-if="actionError" class="tasks-page__error" role="alert">{{ actionError }}</p>

    <ErrorState
      v-if="tasksError"
      :code="tasksError?.code"
      :title="t('task.title')"
      :message="tasksError?.message ?? ''"
      retryable
      @retry="tasksQuery.refetch()"
    />

    <EmptyState
      v-else-if="!loading && tasks.length === 0"
      :title="t('task.emptyTitle')"
      :description="t('task.emptyBody')"
    >
      <RouterLink class="tasks-page__link" to="/libraries">{{ t("common.back") }}</RouterLink>
    </EmptyState>

    <template v-else>
      <div class="table-wrap">
        <table class="data-table data-table--cards table table-sm">
          <thead>
            <tr>
              <th>ID</th>
              <th>{{ t("common.type") }}</th>
              <th>{{ t("task.library") }}</th>
              <th>{{ t("common.status") }}</th>
              <th>{{ t("common.progress") }}</th>
              <th>{{ t("common.error") }}</th>
              <th>{{ t("common.createdAt") }}</th>
              <th>{{ t("common.actions") }}</th>
            </tr>
          </thead>
          <tbody>
            <template v-if="loading">
              <tr v-for="index in 4" :key="index" aria-busy="true">
                <td colspan="8" data-label=""><span class="tasks-page__skeleton" /></td>
              </tr>
            </template>
            <template v-else>
              <tr v-for="task in tasks" :key="task.id" :data-testid="`task-row-${task.id}`">
                <td class="tasks-page__mono" data-label="ID">#{{ task.id }}</td>
                <td :data-label="t('common.type')">{{ t(taskTypeLabelKey(task.type)) }}</td>
                <td :data-label="t('task.library')">{{ libraryName(task.library_id) }}</td>
                <td :data-label="t('common.status')">
                  <StatusBadge
                    :tone="toneForTaskStatus(task.status)"
                    :label="t(taskStatusLabelKey(task.status))"
                  />
                </td>
                <td :data-label="t('common.progress')">
                  <TaskProgress
                    :progress="task.progress"
                    :status="task.status"
                    :counts="task.counts"
                    :cancel-requested="Boolean(task.cancel_requested)"
                  />
                </td>
                <td :data-label="t('common.error')">
                  <span
                    v-if="task.error_message"
                    class="tasks-page__error"
                    :title="task.error_message"
                  >
                    {{ task.error_message }}
                  </span>
                  <span v-else>{{ t("common.notAvailable") }}</span>
                </td>
                <td :data-label="t('common.createdAt')">
                  <RelativeTime :ms="task.created_at_ms" />
                </td>
                <td :data-label="t('common.actions')">
                  <div class="tasks-page__actions">
                    <AppButton
                      v-if="canCancel(task.status)"
                      :data-testid="`task-cancel-${task.id}`"
                      :loading="cancellingId === task.id"
                      @click="cancelMutation.mutate(task.id)"
                    >
                      {{ t("task.cancel") }}
                    </AppButton>
                    <AppButton
                      v-if="canRetry(task.status)"
                      :data-testid="`task-retry-${task.id}`"
                      :loading="retryingId === task.id"
                      @click="retryMutation.mutate(task.id)"
                    >
                      {{ t("task.retry") }}
                    </AppButton>
                    <AppButton
                      v-if="planIdForTask(task) !== null"
                      :data-testid="`task-plan-${task.id}`"
                      @click="viewTaskPlan(task)"
                    >
                      {{ t("task.viewPlan") }}
                    </AppButton>
                    <AppButton
                      :data-testid="`task-view-${task.id}`"
                      @click="drawerTaskId = task.id"
                    >
                      {{ t("task.view") }}
                    </AppButton>
                  </div>
                </td>
              </tr>
            </template>
          </tbody>
        </table>
      </div>

      <footer v-if="total > 0" class="tasks-page__pagination">
        <span>{{ t("task.total", { total: formatCount(total) }) }}</span>
        <span>{{ t("task.pagination", { page: filters.page, pages: pageCount }) }}</span>
        <AppButton
          data-testid="task-previous-page"
          :disabled="filters.page <= 1"
          @click="goToPage(filters.page - 1)"
        >
          {{ t("task.previousPage") }}
        </AppButton>
        <AppButton
          data-testid="task-next-page"
          :disabled="filters.page >= pageCount"
          @click="goToPage(filters.page + 1)"
        >
          {{ t("task.nextPage") }}
        </AppButton>
      </footer>
    </template>

    <TaskDrawer
      :open="drawerTaskId !== null"
      :task-id="drawerTaskId"
      @update:open="onDrawerOpen"
      @retried="drawerTaskId = $event.id"
    />
  </div>
</template>

<style scoped>
.tasks-page {
  display: grid;
  gap: var(--space-5);
}

.tasks-page__header {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--space-4);
}

.tasks-page__heading {
  display: grid;
  gap: var(--space-1);
}

.tasks-page__heading h1 {
  font-size: var(--text-2xl);
}

.tasks-page__heading p {
  color: var(--text-muted);
  font-size: var(--text-sm);
}

.tasks-page__filters {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-4);
}

.tasks-page__filter {
  display: grid;
  gap: var(--space-1);
  color: var(--text-muted);
  font-size: var(--text-xs);
}

.tasks-page__filter select {
  min-height: var(--control);
  padding: 0 var(--space-3);
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-1);
  background: var(--surface-2);
  color: var(--text);
  font-size: var(--text-sm);
}

.tasks-page__error {
  color: var(--danger);
  font-size: var(--text-sm);
}

.tasks-page__link {
  color: var(--info);
}

.table-wrap {
  overflow-x: auto;
}

.data-table {
  width: 100%;
  border-collapse: collapse;
  font-size: var(--text-sm);
}

.data-table th,
.data-table td {
  padding: var(--space-2) var(--space-3);
  border-bottom: 1px solid var(--line);
  text-align: left;
  vertical-align: middle;
}

.data-table th {
  color: var(--text-muted);
  font-size: var(--text-xs);
  font-weight: var(--weight-medium);
  white-space: nowrap;
}

.tasks-page__mono {
  font-family: var(--font-mono);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}

.tasks-page__actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
}

.tasks-page__pagination {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-4);
  color: var(--text-muted);
  font-size: var(--text-xs);
}

.tasks-page__skeleton {
  display: block;
  height: 20px;
  background: var(--surface-2);
  border: 1px solid var(--line);
}
@media (max-width: 639px) {
  .tasks-page__filter select {
    min-height: 44px;
  }
}
</style>
