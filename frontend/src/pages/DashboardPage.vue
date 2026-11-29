<script setup lang="ts">
import { useQuery, useQueryClient } from "@tanstack/vue-query";
import { ClipboardCheck, Eye, Play } from "@lucide/vue";
import { computed, ref } from "vue";
import { useI18n } from "vue-i18n";
import { RouterLink, useRouter } from "vue-router";
import { listLibraries } from "@/api/libraries";
import { normalizeError } from "@/api/normalize";
import { queryKeys } from "@/api/query-keys";
import { listPlanSummaries } from "@/api/plans";
import { listSources } from "@/api/sources";
import { listTasks } from "@/api/tasks";
import AlertBanner from "@/components/base/AlertBanner.vue";
import AppButton from "@/components/base/AppButton.vue";
import EmptyState from "@/components/base/EmptyState.vue";
import ErrorState from "@/components/base/ErrorState.vue";
import PathText from "@/components/base/PathText.vue";
import ReadOnlyBadge from "@/components/base/ReadOnlyBadge.vue";
import StatStrip, { type StatItem } from "@/components/base/StatStrip.vue";
import RelativeTime from "@/components/base/RelativeTime.vue";
import TaskDrawer from "@/components/tasks/TaskDrawer.vue";
import TaskProgress from "@/components/tasks/TaskProgress.vue";
import ScanDialog from "@/components/libraries/ScanDialog.vue";
import type { Library } from "@/domain/library";
import type { PlanSummary } from "@/domain/plan";
import type { TaskSummary } from "@/domain/task";
import { formatCount } from "@/lib/format";
import { mediaTypeLabelKey, taskStatusLabelKey, taskTypeLabelKey } from "@/lib/labels";

const { t } = useI18n();
const router = useRouter();
const queryClient = useQueryClient();

const librariesQuery = useQuery({
  queryKey: queryKeys.libraries,
  queryFn: listLibraries,
  staleTime: 60_000,
});
const sourcesQuery = useQuery({
  queryKey: queryKeys.sources,
  queryFn: listSources,
  staleTime: 60_000,
});
const runningQuery = useQuery({
  queryKey: queryKeys.tasks({ status: "running", page_size: 5 }),
  queryFn: () => listTasks({ status: "running", page_size: 5 }),
  staleTime: 5_000,
});
const failedQuery = useQuery({
  queryKey: queryKeys.tasks({ status: "failed", page_size: 5 }),
  queryFn: () => listTasks({ status: "failed", page_size: 5 }),
  staleTime: 5_000,
});
const plansQuery = useQuery({
  queryKey: queryKeys.plans({ status: "draft", page_size: 5 }),
  queryFn: () => listPlanSummaries({ status: "draft", page_size: 5 }),
  staleTime: 5_000,
});
const recentQuery = useQuery({
  queryKey: queryKeys.tasks({ page_size: 5 }),
  queryFn: () => listTasks({ page_size: 5 }),
  staleTime: 5_000,
});

const libraries = computed<Library[]>(() => librariesQuery.data.value ?? []);
const sources = computed(() => sourcesQuery.data.value ?? []);
const runningTasks = computed<TaskSummary[]>(() => runningQuery.data.value?.items ?? []);
const failedTasks = computed<TaskSummary[]>(() => failedQuery.data.value?.items ?? []);
const draftPlans = computed<PlanSummary[]>(() => plansQuery.data.value?.items ?? []);
const recentTasks = computed<TaskSummary[]>(() => recentQuery.data.value?.items ?? []);
const activeTab = ref<"recent" | "failed">("recent");

const librariesLoading = computed(() => librariesQuery.isPending.value);
const librariesError = computed(() => {
  const error = librariesQuery.error.value;
  return error ? normalizeError(error) : null;
});

const queueLoading = computed(
  () => runningQuery.isPending.value || failedQuery.isPending.value || plansQuery.isPending.value,
);
const queueError = computed(() =>
  Boolean(runningQuery.error.value || failedQuery.error.value || plansQuery.error.value),
);

const kpiItems = computed<StatItem[]>(() => [
  {
    key: "review",
    label: t("dashboard.reviewPending"),
    value: countText(reviewPending.value, Boolean(librariesQuery.error.value)),
    tone: (reviewPending.value ?? 0) > 0 ? "warning" : "default",
  },
  {
    key: "plans",
    label: t("dashboard.draftPlans"),
    value: countText(draftCount.value, Boolean(plansQuery.error.value)),
  },
  {
    key: "running",
    label: t("dashboard.running"),
    value: countText(runningCount.value, Boolean(runningQuery.error.value)),
  },
  {
    key: "failed",
    label: t("dashboard.failed"),
    value: countText(failedCount.value, Boolean(failedQuery.error.value)),
    tone: (failedCount.value ?? 0) > 0 ? "danger" : "default",
  },
  {
    key: "libraries",
    label: t("nav.libraries"),
    value: librariesQuery.isPending.value
      ? t("common.loading")
      : countText(libraries.value.length, Boolean(librariesQuery.error.value)),
  },
]);

const reviewPending = computed<number | undefined>(() => {
  if (!librariesQuery.data.value) return undefined;
  return libraries.value.reduce((sum, library) => sum + library.stats.review_pending, 0);
});
const draftCount = computed<number | undefined>(() => plansQuery.data.value?.total);
const runningCount = computed<number | undefined>(() => runningQuery.data.value?.total);
const failedCount = computed<number | undefined>(() => failedQuery.data.value?.total);

function countText(value: number | undefined, failed: boolean): string {
  if (failed) return t("common.notAvailable");
  if (value === undefined) return t("common.loading");
  return formatCount(value);
}

type QueueRow =
  | { kind: "failed"; id: number; task: TaskSummary }
  | { kind: "review"; id: number; library: Library }
  | { kind: "plan"; id: number; plan: PlanSummary }
  | { kind: "running"; id: number; task: TaskSummary };

const queueRows = computed<QueueRow[]>(() => {
  const rows: QueueRow[] = [];
  for (const task of failedTasks.value) rows.push({ kind: "failed", id: task.id, task });
  for (const library of libraries.value) {
    if (library.stats.review_pending > 0) {
      rows.push({ kind: "review", id: library.id, library });
    }
  }
  for (const plan of draftPlans.value) rows.push({ kind: "plan", id: plan.id, plan });
  for (const task of runningTasks.value) rows.push({ kind: "running", id: task.id, task });
  return rows.slice(0, 5);
});

const scanTarget = ref<Library | null>(null);
const drawerTaskId = ref<number | null>(null);

function sourceName(endpointId: number): string {
  return sources.value.find((source) => source.id === endpointId)?.name ?? t("common.notAvailable");
}

function planLibrary(plan: PlanSummary): Library | null {
  if (plan.library_id === undefined) return null;
  return libraries.value.find((library) => library.id === plan.library_id) ?? null;
}

function viewLibrary(id: number): void {
  void router.push({ name: "libraryDetail", params: { id } });
}

function viewPlan(id: number): void {
  void router.push({ name: "planDetail", params: { id } });
}

function goReview(id: number): void {
  void router.push({ name: "review", params: { id } });
}

function openTask(id: number): void {
  drawerTaskId.value = id;
}

function onScanOpen(open: boolean): void {
  if (!open) scanTarget.value = null;
}

function onScanStarted(): void {
  const libraryId = scanTarget.value?.id;
  scanTarget.value = null;
  void queryClient.invalidateQueries({ queryKey: queryKeys.tasksRoot });
  void queryClient.invalidateQueries({ queryKey: queryKeys.libraries });
  if (libraryId !== undefined) {
    void queryClient.invalidateQueries({ queryKey: queryKeys.library(libraryId) });
  }
}

function onDrawerOpen(open: boolean): void {
  if (!open) drawerTaskId.value = null;
}
</script>

<template>
  <div class="page dashboard">
    <header class="dashboard__header">
      <h1>{{ t("dashboard.title") }}</h1>
    </header>

    <ErrorState
      v-if="librariesError"
      :code="librariesError?.code"
      :title="t('dashboard.title')"
      :message="librariesError?.message ?? ''"
      retryable
      @retry="librariesQuery.refetch()"
    />

    <template v-else>
      <AlertBanner
        v-if="failedCount && failedCount > 0"
        data-testid="dashboard-alert"
        tone="danger"
        :title="t('dashboard.failed')"
      >
        {{ t("dashboard.failedBanner", { count: failedCount }) }}
      </AlertBanner>

      <StatStrip :items="kpiItems" />

      <div class="grid gap-6 xl:grid-cols-[minmax(0,1fr)_280px]">
        <section
          class="dashboard__section order-1 xl:order-2"
          data-testid="dashboard-queue"
          aria-labelledby="dashboard-queue-title"
        >
          <h2 id="dashboard-queue-title">{{ t("dashboard.workQueue") }}</h2>

          <dl class="dashboard__counts">
            <div>
              <dt>{{ t("dashboard.reviewPending") }}</dt>
              <dd data-testid="dashboard-count-review">
                {{ countText(reviewPending, Boolean(librariesQuery.error.value)) }}
              </dd>
            </div>
            <div>
              <dt>{{ t("dashboard.draftPlans") }}</dt>
              <dd data-testid="dashboard-count-plans">
                {{ countText(draftCount, Boolean(plansQuery.error.value)) }}
              </dd>
            </div>
            <div>
              <dt>{{ t("dashboard.running") }}</dt>
              <dd data-testid="dashboard-count-running">
                {{ countText(runningCount, Boolean(runningQuery.error.value)) }}
              </dd>
            </div>
            <div>
              <dt>{{ t("dashboard.failed") }}</dt>
              <dd data-testid="dashboard-count-failed">
                {{ countText(failedCount, Boolean(failedQuery.error.value)) }}
              </dd>
            </div>
          </dl>

          <div
            data-testid="dashboard-progress"
            class="flex items-center gap-4 rounded-xs border border-line bg-base-200 p-3"
          >
            <template v-if="runningTasks.length > 0">
              <div
                v-if="(runningTasks[0]?.progress ?? 0) > 0"
                class="radial-progress text-info"
                :style="{ '--value': Math.round((runningTasks[0]?.progress ?? 0) * 100) }"
                role="progressbar"
                :aria-valuenow="Math.round((runningTasks[0]?.progress ?? 0) * 100)"
              >
                {{ Math.round((runningTasks[0]?.progress ?? 0) * 100) }}%
              </div>
              <div class="min-w-0">
                <p class="text-2xs uppercase tracking-[0.08em] text-muted">
                  {{ t("dashboard.running") }}
                </p>
                <p class="truncate font-mono text-sm">
                  {{
                    t("dashboard.taskRunningRow", {
                      id: runningTasks[0]?.id ?? 0,
                      type: t(taskTypeLabelKey(runningTasks[0]?.type ?? "scan")),
                    })
                  }}
                </p>
              </div>
            </template>
            <p v-else class="text-sm text-muted">{{ t("dashboard.noRunning") }}</p>
          </div>

          <p v-if="queueError" class="dashboard__error" role="alert">
            {{ t("dashboard.queueLoadError") }}
          </p>
          <p v-else-if="queueLoading && queueRows.length === 0" class="dashboard__muted">
            {{ t("common.loading") }}
          </p>
          <p v-else-if="queueRows.length === 0" class="dashboard__muted">
            {{ t("dashboard.queueEmpty") }}
          </p>

          <ul v-if="queueRows.length > 0" class="dashboard__queue">
            <li
              v-for="row in queueRows"
              :key="`${row.kind}-${row.id}`"
              class="dashboard__queue-row"
              :data-testid="`dashboard-queue-${row.kind}-${row.id}`"
            >
              <template v-if="row.kind === 'failed'">
                <div class="dashboard__queue-main">
                  <p>
                    {{
                      t("dashboard.taskFailedRow", {
                        id: row.task.id,
                        type: t(taskTypeLabelKey(row.task.type)),
                      })
                    }}
                  </p>
                  <p class="dashboard__muted">{{ row.task.error_message }}</p>
                </div>
                <AppButton @click="openTask(row.task.id)">{{ t("dashboard.viewTask") }}</AppButton>
              </template>

              <template v-else-if="row.kind === 'review'">
                <div class="dashboard__queue-main">
                  <p>
                    {{
                      t("dashboard.reviewPendingRow", {
                        library: row.library.name,
                        count: formatCount(row.library.stats.review_pending),
                      })
                    }}
                  </p>
                </div>
                <AppButton
                  :data-testid="`dashboard-review-${row.library.id}`"
                  @click="goReview(row.library.id)"
                >
                  {{ t("dashboard.goReview") }}
                </AppButton>
              </template>

              <template v-else-if="row.kind === 'plan'">
                <div class="dashboard__queue-main">
                  <p>{{ t("dashboard.draftPlanRow", { id: row.plan.id }) }}</p>
                  <p class="dashboard__muted">
                    {{ planLibrary(row.plan)?.name ?? t("common.notAvailable") }}
                  </p>
                </div>
                <AppButton
                  v-if="planLibrary(row.plan)"
                  :data-testid="`dashboard-plan-${row.plan.id}`"
                  @click="viewPlan(row.plan.id)"
                >
                  {{ t("dashboard.viewPlan") }}
                </AppButton>
              </template>

              <template v-else>
                <div class="dashboard__queue-main">
                  <p>
                    {{
                      t("dashboard.taskRunningRow", {
                        id: row.task.id,
                        type: t(taskTypeLabelKey(row.task.type)),
                      })
                    }}
                  </p>
                  <TaskProgress
                    :progress="row.task.progress"
                    :status="row.task.status"
                    :counts="row.task.counts"
                  />
                </div>
                <AppButton @click="openTask(row.task.id)">{{ t("dashboard.viewTask") }}</AppButton>
              </template>
            </li>
          </ul>
        </section>

        <section
          class="dashboard__section order-2 xl:order-1"
          aria-labelledby="dashboard-libraries-title"
        >
          <h2 id="dashboard-libraries-title">{{ t("dashboard.libraries") }}</h2>

          <p v-if="librariesLoading" class="dashboard__muted">{{ t("common.loading") }}</p>

          <template v-else-if="libraries.length === 0">
            <EmptyState
              v-if="sources.length === 0"
              :title="t('dashboard.noSourcesTitle')"
              :description="t('dashboard.noSourcesBody')"
            >
              <RouterLink class="dashboard__link" to="/sources">
                {{ t("dashboard.goToSources") }}
              </RouterLink>
            </EmptyState>
            <EmptyState
              v-else
              :title="t('dashboard.noLibrariesTitle')"
              :description="t('dashboard.noLibrariesBody')"
            >
              <RouterLink class="dashboard__link" to="/libraries/new">
                {{ t("dashboard.goToLibraries") }}
              </RouterLink>
            </EmptyState>
          </template>

          <div v-else data-testid="library-matrix" class="overflow-x-auto">
            <table class="table table-sm w-full">
              <thead>
                <tr>
                  <th>{{ t("dashboard.libraries") }}</th>
                  <th>{{ t("common.type") }}</th>
                  <th>{{ t("nav.sources") }}</th>
                  <th>{{ t("dashboard.stats") }}</th>
                  <th>{{ t("common.status") }}</th>
                  <th class="text-right">{{ t("common.actions") }}</th>
                </tr>
              </thead>
              <tbody>
                <tr
                  v-for="library in libraries"
                  :key="library.id"
                  :data-testid="`dashboard-library-row-${library.id}`"
                >
                  <td class="min-w-40">
                    <p class="font-semibold">{{ library.name }}</p>
                    <PathText :path="library.root_path" />
                  </td>
                  <td class="whitespace-nowrap">{{ t(mediaTypeLabelKey(library.media_type)) }}</td>
                  <td class="whitespace-nowrap">{{ sourceName(library.endpoint_id) }}</td>
                  <td class="whitespace-nowrap font-mono text-xs tabular-nums">
                    {{
                      t("dashboard.libraryMeta", {
                        series: formatCount(library.stats.series),
                        episodes: formatCount(library.stats.episodes),
                        pending: formatCount(library.stats.review_pending),
                      })
                    }}
                  </td>
                  <td>
                    <ReadOnlyBadge
                      :writable="library.effective_writable"
                      :reason="library.read_only_reason"
                    />
                    <p
                      v-if="!library.effective_writable && library.read_only_reason"
                      class="mt-1 max-w-36 truncate text-xs text-muted"
                      :title="library.read_only_reason"
                    >
                      {{ library.read_only_reason }}
                    </p>
                    <RelativeTime :ms="library.last_scan_at_ms" />
                  </td>
                  <td>
                    <div class="flex flex-wrap justify-end gap-1">
                      <AppButton
                        :data-testid="`dashboard-scan-${library.id}`"
                        variant="primary"
                        :title="t('dashboard.startScan')"
                        :aria-label="t('dashboard.startScan')"
                        @click="scanTarget = library"
                      >
                        <Play :size="14" aria-hidden="true" />
                      </AppButton>
                      <AppButton
                        :title="t('dashboard.viewLibrary')"
                        :aria-label="t('dashboard.viewLibrary')"
                        @click="viewLibrary(library.id)"
                      >
                        <Eye :size="14" aria-hidden="true" />
                      </AppButton>
                      <AppButton
                        :data-testid="`dashboard-shelf-review-${library.id}`"
                        :title="t('dashboard.review')"
                        @click="goReview(library.id)"
                      >
                        <ClipboardCheck :size="14" aria-hidden="true" />
                        {{ t("dashboard.review") }}
                      </AppButton>
                    </div>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>
      </div>

      <section data-testid="dashboard-tabs" class="dashboard__section">
        <div role="tablist" class="tabs tabs-border">
          <button
            type="button"
            role="tab"
            class="tab"
            :class="{ 'tab-active': activeTab === 'recent' }"
            @click="activeTab = 'recent'"
          >
            {{ t("dashboard.recentTasks") }}
          </button>
          <button
            type="button"
            role="tab"
            class="tab"
            :class="{ 'tab-active': activeTab === 'failed' }"
            @click="activeTab = 'failed'"
          >
            {{ t("dashboard.failedTasks") }}
          </button>
        </div>

        <table class="table table-sm">
          <tbody>
            <tr
              v-for="task in activeTab === 'recent' ? recentTasks : failedTasks"
              :key="task.id"
              :data-testid="`dashboard-task-row-${task.id}`"
            >
              <td class="font-mono text-xs">#{{ task.id }}</td>
              <td>{{ t(taskTypeLabelKey(task.type)) }}</td>
              <td>{{ t(taskStatusLabelKey(task.status)) }}</td>
              <td class="text-right">
                <AppButton @click="openTask(task.id)">{{ t("dashboard.viewTask") }}</AppButton>
              </td>
            </tr>
          </tbody>
        </table>
        <p
          v-if="(activeTab === 'recent' ? recentTasks : failedTasks).length === 0"
          class="text-sm text-muted"
        >
          {{ t("dashboard.noTasks") }}
        </p>
      </section>
    </template>

    <ScanDialog
      v-if="scanTarget !== null"
      :open="true"
      :library="scanTarget"
      @update:open="onScanOpen"
      @started="onScanStarted"
    />
    <TaskDrawer :open="drawerTaskId !== null" :task-id="drawerTaskId" @update:open="onDrawerOpen" />
  </div>
</template>

<style scoped>
.dashboard {
  display: grid;
  gap: var(--space-6);
}

.dashboard__header h1 {
  font-size: var(--text-2xl);
}

.dashboard__section {
  display: grid;
  gap: var(--space-3);
  padding-top: var(--space-4);
  border-top: 1px solid var(--line);
}

.dashboard__section h2 {
  font-size: var(--text-lg);
  font-weight: var(--weight-semibold);
}

.dashboard__counts {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-6);
  margin: 0;
}

.dashboard__counts dt {
  color: var(--text-muted);
  font-size: var(--text-xs);
}

.dashboard__counts dd {
  margin: 0;
  font-size: var(--text-xl);
  font-variant-numeric: tabular-nums;
}

.dashboard__queue {
  display: grid;
  margin: 0;
  padding: 0;
  list-style: none;
  border-top: 1px solid var(--line);
}

.dashboard__queue-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-3);
  padding: var(--space-3) 0;
  border-bottom: 1px solid var(--line);
  font-size: var(--text-sm);
}

.dashboard__queue-main {
  display: grid;
  gap: var(--space-1);
  min-width: 0;
}

.dashboard__shelf {
  display: grid;
  margin: 0;
  padding: 0;
  list-style: none;
  border-top: 1px solid var(--line);
}

.dashboard__shelf-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-4);
  padding: var(--space-4) 0;
  border-bottom: 1px solid var(--line);
}

.dashboard__type-bar {
  width: 2px;
  align-self: stretch;
  min-height: 48px;
  background: var(--accent);
}

.dashboard__type-bar[data-media-type="anime"] {
  background: var(--info);
}

.dashboard__type-bar[data-media-type="movie"] {
  background: var(--success);
}

.dashboard__shelf-main {
  display: grid;
  gap: var(--space-1);
  flex: 1 1 240px;
  min-width: 0;
}

.dashboard__shelf-name {
  font-family: var(--font-display);
  font-size: var(--text-md);
  font-weight: var(--weight-semibold);
}

.dashboard__shelf-meta {
  display: grid;
  gap: var(--space-1);
  flex: 1 1 220px;
  font-size: var(--text-sm);
}

.dashboard__shelf-status {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-3);
}

.dashboard__shelf-actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
}

.dashboard__muted {
  color: var(--text-muted);
  font-size: var(--text-sm);
}

.dashboard__error {
  color: var(--danger);
  font-size: var(--text-sm);
}

.dashboard__link {
  color: var(--info);
}
</style>
