<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { useI18n } from "vue-i18n";
import { RouterLink, useRoute, useRouter } from "vue-router";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/vue-query";
import { deleteLibrary, getLibrary } from "@/api/libraries";
import { normalizeError } from "@/api/normalize";
import { listPlanSummaries } from "@/api/plans";
import { queryKeys } from "@/api/query-keys";
import {
  clearSeriesMatch,
  getSeries,
  ignoreSeries,
  listSeries,
  listSeriesFiles,
  matchLibrary,
  scrapeSeries,
  unignoreSeries,
  type SeriesFilters,
} from "@/api/series";
import { listSources } from "@/api/sources";
import { listTasks } from "@/api/tasks";
import AppButton from "@/components/base/AppButton.vue";
import Banner from "@/components/base/Banner.vue";
import ConfirmDialog from "@/components/base/ConfirmDialog.vue";
import Drawer from "@/components/base/Drawer.vue";
import ErrorState from "@/components/base/ErrorState.vue";
import PathText from "@/components/base/PathText.vue";
import ReadOnlyBadge from "@/components/base/ReadOnlyBadge.vue";
import RelativeTime from "@/components/base/RelativeTime.vue";
import StatusBadge from "@/components/base/StatusBadge.vue";
import DangerZone from "@/components/libraries/DangerZone.vue";
import ExclusionsEditor from "@/components/libraries/ExclusionsEditor.vue";
import LibraryTabs from "@/components/libraries/LibraryTabs.vue";
import LibrarySettingsDrawer from "@/components/libraries/LibrarySettingsDrawer.vue";
import ScanDialog from "@/components/libraries/ScanDialog.vue";
import TemplateEditor from "@/components/libraries/TemplateEditor.vue";
import SeriesDetailPanel from "@/components/media/SeriesDetailPanel.vue";
import SeriesTable from "@/components/media/SeriesTable.vue";
import PlanCreateDialog from "@/components/plans/PlanCreateDialog.vue";
import { usePlanGeneration } from "@/composables/usePlanGeneration";
import type { Library } from "@/domain/library";
import type { PlanSummary } from "@/domain/plan";
import type { MediaFile, Series } from "@/domain/series";
import type { Source } from "@/domain/source";
import type { TaskSummary } from "@/domain/task";
import { translateError } from "@/i18n/errors";
import { formatCount } from "@/lib/format";
import { parseLibraryTab, tabQuery, type LibraryTab } from "@/lib/library-tabs";
import {
  librarySeriesQuery,
  parseLibrarySeriesFilters,
  type LibrarySeriesFilters,
} from "@/lib/library-series-filters";
import {
  planStatusLabelKey,
  providerLabelKey,
  taskStatusLabelKey,
  taskTypeLabelKey,
  toneForPlanStatus,
  toneForTaskStatus,
} from "@/lib/labels";
import { seriesDisplayTitle } from "@/lib/review";
import { useToastStore } from "@/stores/toast";

const { t } = useI18n();
const translate = (key: string): string => t(key);
const route = useRoute();
const router = useRouter();
const queryClient = useQueryClient();
const toast = useToastStore();

const libraryId = Number(route.params.id);
const tab = computed<LibraryTab>(() => parseLibraryTab(route.query.tab));

const libraryQuery = useQuery({
  queryKey: queryKeys.library(libraryId),
  queryFn: () => getLibrary(libraryId),
});
const sourcesQuery = useQuery({ queryKey: queryKeys.sources, queryFn: listSources });
const tasksQuery = useQuery({
  queryKey: queryKeys.recentTasks(libraryId),
  queryFn: () => listTasks({ library_id: libraryId, page_size: 5 }),
});
const runningTasksQuery = useQuery({
  queryKey: queryKeys.tasks({ library_id: libraryId, status: "running", page_size: 1 }),
  queryFn: () => listTasks({ library_id: libraryId, status: "running", page_size: 1 }),
  staleTime: 15_000,
});
const plansQuery = useQuery({
  queryKey: queryKeys.recentPlans(libraryId),
  queryFn: () => listPlanSummaries({ library_id: libraryId, page_size: 3 }),
  enabled: computed(() => tab.value === "overview"),
});
const plansTabQuery = useQuery({
  queryKey: queryKeys.plans({ library_id: libraryId, page_size: 100 }),
  queryFn: () => listPlanSummaries({ library_id: libraryId, page_size: 100 }),
  enabled: computed(() => tab.value === "plans"),
});

const seriesFilters = computed<LibrarySeriesFilters>(() =>
  parseLibrarySeriesFilters(route.query as Record<string, unknown>),
);
const selectedSeriesId = computed<number | null>(() => seriesFilters.value.series);
const serverSeriesFilters = computed<SeriesFilters>(() => {
  const filters: SeriesFilters = {
    page: seriesFilters.value.page,
    page_size: seriesFilters.value.page_size,
  };
  if (seriesFilters.value.state !== "all") filters.state = seriesFilters.value.state;
  if (seriesFilters.value.q) filters.q = seriesFilters.value.q;
  return filters;
});
const seriesQuery = useQuery({
  queryKey: computed(() => queryKeys.seriesList(libraryId, serverSeriesFilters.value)),
  queryFn: ({ signal }) => listSeries(libraryId, serverSeriesFilters.value, { signal }),
  placeholderData: keepPreviousData,
  enabled: computed(() => tab.value === "series"),
});
const detailQuery = useQuery({
  queryKey: computed(() => queryKeys.series(selectedSeriesId.value ?? 0)),
  queryFn: ({ signal }) => getSeries(selectedSeriesId.value as number, { signal }),
  enabled: computed(() => tab.value === "series" && selectedSeriesId.value !== null),
});
const filesQuery = useQuery({
  queryKey: computed(() => queryKeys.seriesFiles(selectedSeriesId.value ?? 0)),
  queryFn: ({ signal }) => listSeriesFiles(selectedSeriesId.value as number, { signal }),
  enabled: computed(() => tab.value === "series" && selectedSeriesId.value !== null),
});

const library = computed<Library | null>(() => libraryQuery.data.value ?? null);
const sources = computed<Source[]>(() => sourcesQuery.data.value ?? []);
const tasks = computed<TaskSummary[]>(() => tasksQuery.data.value?.items.slice(0, 5) ?? []);
const plans = computed<PlanSummary[]>(() => plansQuery.data.value?.items.slice(0, 3) ?? []);
const plansTabItems = computed<PlanSummary[]>(() => plansTabQuery.data.value?.items ?? []);
const plansTabTotal = computed<number>(() => plansTabQuery.data.value?.total ?? 0);
const runningTaskCount = computed<number>(() => runningTasksQuery.data.value?.total ?? 0);
const seriesItems = computed<Series[]>(() => seriesQuery.data.value?.items ?? []);
const seriesTotal = computed<number>(() => seriesQuery.data.value?.total ?? 0);
const selectedSeries = computed<Series | null>(() => detailQuery.data.value ?? null);
const seriesFiles = computed<MediaFile[]>(() => filesQuery.data.value ?? []);
const drawerTitle = computed(() =>
  selectedSeries.value ? seriesDisplayTitle(selectedSeries.value) : "",
);

const queryError = computed(() =>
  libraryQuery.error.value ? normalizeError(libraryQuery.error.value) : null,
);
const tasksError = computed(() =>
  tasksQuery.error.value ? normalizeError(tasksQuery.error.value) : null,
);
const plansError = computed(() =>
  plansQuery.error.value ? normalizeError(plansQuery.error.value) : null,
);
const plansTabError = computed(() =>
  plansTabQuery.error.value ? normalizeError(plansTabQuery.error.value) : null,
);
const seriesError = computed(() =>
  seriesQuery.error.value ? normalizeError(seriesQuery.error.value) : null,
);
const detailError = computed(() =>
  detailQuery.error.value ? normalizeError(detailQuery.error.value) : null,
);
const filesError = computed(() =>
  filesQuery.error.value ? normalizeError(filesQuery.error.value) : null,
);
const loading = computed(() => libraryQuery.isPending.value);
const tasksLoading = computed(() => tasksQuery.isPending.value);
const plansLoading = computed(() => plansQuery.isPending.value);
const plansTabLoading = computed(() => plansTabQuery.isPending.value);
const seriesLoading = computed(() => seriesQuery.isPending.value);
const detailLoading = computed(() => detailQuery.isPending.value);
const filesLoading = computed(() => filesQuery.isPending.value);

const sourceName = computed(() => {
  if (!library.value) return "—";
  return sources.value.find((source) => source.id === library.value?.endpoint_id)?.name ?? "—";
});
const providerLabel = computed(() =>
  library.value?.default_provider
    ? t(providerLabelKey(library.value.default_provider))
    : t("common.notAvailable"),
);
const statItems = computed(() => {
  const value = library.value;
  if (!value) return [];
  return [
    { label: t("library.stats.series"), value: value.stats.series },
    { label: t("library.stats.episodes"), value: value.stats.episodes },
    { label: t("library.stats.unrecognized"), value: value.stats.unrecognized },
    { label: t("library.stats.reviewPending"), value: value.stats.review_pending },
    { label: t("library.stats.missingFiles"), value: value.stats.missing_files },
  ];
});

const settingsOpen = ref(false);
const scanOpen = ref(false);
const planOpen = ref(false);
const deleteOpen = ref(false);
const matchOpen = ref(false);
const clearOpen = ref(false);
const deleting = ref(false);
const deleteError = ref("");
const deleteRequiresName = computed(() => Boolean(library.value && library.value.stats.series > 0));

const planGeneration = usePlanGeneration({
  onReady: (id) => void router.push({ name: "planDetail", params: { id } }),
});

const autoMatchMutation = useMutation({
  mutationFn: () => matchLibrary(libraryId),
  onSuccess: () => {
    matchOpen.value = false;
    toast.push("success", t("library.autoMatchStarted"));
    void queryClient.invalidateQueries({ queryKey: queryKeys.tasksRoot });
  },
  onError: (error) => {
    const appError = normalizeError(error);
    toast.push("error", translateError(translate, appError.code, appError.message));
  },
});

function showError(error: unknown): void {
  const appError = normalizeError(error);
  toast.push("error", translateError(translate, appError.code, appError.message));
}

const scrapeMutation = useMutation({
  mutationFn: () => scrapeSeries(selectedSeriesId.value as number, {}),
  onSuccess: () => {
    toast.push("success", t("review.scrapeStarted"));
    void queryClient.invalidateQueries({ queryKey: queryKeys.tasksRoot });
  },
  onError: showError,
});

const clearMutation = useMutation({
  mutationFn: () => clearSeriesMatch(selectedSeriesId.value as number),
  onSuccess: () => {
    clearOpen.value = false;
    toast.push("success", t("review.clearMatchDone"));
    void queryClient.invalidateQueries({ queryKey: queryKeys.seriesRoot });
  },
  onError: showError,
});

const ignoreMutation = useMutation({
  mutationFn: (ignore: boolean) => {
    const id = selectedSeriesId.value as number;
    return ignore ? ignoreSeries(id) : unignoreSeries(id);
  },
  onSuccess: (_data, ignore) => {
    toast.push("success", t(ignore ? "review.ignoreDone" : "review.unignoreDone"));
    void queryClient.invalidateQueries({ queryKey: queryKeys.seriesRoot });
  },
  onError: showError,
});

watch(
  () => route.query.plan,
  (value) => {
    if (value !== "new") return;
    planOpen.value = true;
    const query = { ...route.query };
    delete query.plan;
    void router.replace({ query });
  },
  { immediate: true },
);

watch(
  () => route.query.scan,
  (value) => {
    if (value !== "new") return;
    scanOpen.value = true;
    const query = { ...route.query };
    delete query.scan;
    void router.replace({ query });
  },
  { immediate: true },
);

function changeTab(next: LibraryTab): void {
  void router.replace({ query: tabQuery({ ...route.query }, next) });
}

function onPlanStarted(task: { id: number }): void {
  planOpen.value = false;
  planGeneration.start(task.id);
  void Promise.all([
    queryClient.invalidateQueries({ queryKey: queryKeys.tasksRoot }),
    queryClient.invalidateQueries({ queryKey: queryKeys.plansRoot }),
  ]);
}

function openSettings(): void {
  settingsOpen.value = true;
}

function goReview(): void {
  void router.push({ name: "review", params: { id: libraryId } });
}

function applySeriesChange(patch: Partial<LibrarySeriesFilters>): void {
  const current = seriesFilters.value;
  const filterChanged =
    patch.state !== undefined || patch.q !== undefined || patch.page_size !== undefined;
  const next: LibrarySeriesFilters = {
    ...current,
    ...patch,
    page: patch.page ?? 1,
    series: filterChanged ? null : current.series,
  };
  const query = tabQuery({ ...route.query }, "series");
  for (const key of ["state", "q", "page", "page_size", "series"]) delete query[key];
  Object.assign(query, librarySeriesQuery(next));
  void router.replace({ query });
}

function selectSeries(id: number): void {
  void router.replace({ query: { ...route.query, series: String(id) } });
}

function closeDrawer(): void {
  const query = { ...route.query };
  delete query.series;
  void router.replace({ query });
}

function onDrawerOpen(open: boolean): void {
  if (!open) closeDrawer();
}

function reviewSeries(id: number): void {
  const query: Record<string, string> = { series: String(id) };
  if (seriesFilters.value.state !== "all") query.state = seriesFilters.value.state;
  if (seriesFilters.value.q) query.q = seriesFilters.value.q;
  void router.push({ name: "review", params: { id: libraryId }, query });
}

function goCandidates(): void {
  if (selectedSeriesId.value !== null) reviewSeries(selectedSeriesId.value);
}

function confirmClear(): void {
  if (clearMutation.isPending.value) return;
  clearMutation.mutate();
}

function openDelete(): void {
  deleteError.value = "";
  deleteOpen.value = true;
}

function onSettingsOpen(open: boolean): void {
  settingsOpen.value = open;
}

function onDeleteOpen(open: boolean): void {
  deleteOpen.value = open;
  if (!open) deleteError.value = "";
}

async function onSaved(saved: Library): Promise<void> {
  toast.push("success", t("library.updated"));
  settingsOpen.value = false;
  await Promise.all([
    queryClient.invalidateQueries({ queryKey: queryKeys.library(saved.id) }),
    queryClient.invalidateQueries({ queryKey: queryKeys.libraries }),
  ]);
}

function onLibraryContentSaved(saved: Library): void {
  queryClient.setQueryData(queryKeys.library(saved.id), saved);
  void queryClient.invalidateQueries({ queryKey: queryKeys.libraries });
}

function onScanStarted(): void {
  scanOpen.value = false;
  void Promise.all([
    queryClient.invalidateQueries({ queryKey: queryKeys.tasksRoot }),
    queryClient.invalidateQueries({ queryKey: queryKeys.library(libraryId) }),
    queryClient.invalidateQueries({ queryKey: queryKeys.libraries }),
  ]);
}

function confirmAutoMatch(): void {
  if (autoMatchMutation.isPending.value) return;
  autoMatchMutation.mutate();
}

async function confirmDelete(): Promise<void> {
  const target = library.value;
  if (!target || deleting.value) return;
  deleting.value = true;
  deleteError.value = "";
  try {
    await deleteLibrary(target.id);
    toast.push("success", t("library.deleted"));
    deleteOpen.value = false;
    queryClient.removeQueries({ queryKey: queryKeys.library(target.id) });
    await queryClient.invalidateQueries({ queryKey: queryKeys.libraries });
    await router.push({ name: "libraries" });
  } catch (error) {
    const appError = normalizeError(error);
    deleteError.value =
      appError.code === 40901
        ? appError.message
        : translateError(translate, appError.code, appError.message);
  } finally {
    deleting.value = false;
  }
}
</script>

<template>
  <div class="page library-detail">
    <ErrorState
      v-if="queryError"
      :code="queryError.code"
      :title="t('library.detailTitle')"
      :message="queryError.message"
      retryable
      @retry="libraryQuery.refetch()"
    />

    <div
      v-else-if="loading"
      class="library-detail__skeleton"
      data-testid="library-skeleton"
      aria-busy="true"
    >
      <div class="skeleton skeleton--title" />
      <div class="skeleton skeleton--line" />
      <div class="skeleton skeleton--block" />
    </div>

    <template v-else-if="library">
      <header class="library-detail__header">
        <div class="library-detail__heading">
          <h1>{{ library.name }}</h1>
          <ReadOnlyBadge
            :writable="library.effective_writable"
            :reason="library.read_only_reason"
          />
        </div>

        <dl class="library-detail__meta">
          <div>
            <dt>{{ t("library.source") }}</dt>
            <dd>{{ sourceName }}</dd>
          </div>
          <div>
            <dt>{{ t("library.rootPath") }}</dt>
            <dd><PathText :path="library.root_path" /></dd>
          </div>
          <div>
            <dt>{{ t("library.defaultProvider") }}</dt>
            <dd>{{ providerLabel }}</dd>
          </div>
          <div>
            <dt>{{ t("library.language") }}</dt>
            <dd>{{ library.language }}</dd>
          </div>
          <div>
            <dt>{{ t("library.lastScan") }}</dt>
            <dd><RelativeTime :ms="library.last_scan_at_ms" /></dd>
          </div>
        </dl>

        <div class="library-detail__actions">
          <AppButton data-testid="library-scan" variant="primary" @click="scanOpen = true">
            {{ t("library.scan") }}
          </AppButton>
          <AppButton data-testid="library-auto-match" @click="matchOpen = true">
            {{ t("library.autoMatch") }}
          </AppButton>
          <AppButton data-testid="library-generate-plan" variant="primary" @click="planOpen = true">
            {{ t("library.generatePlan") }}
          </AppButton>
          <AppButton data-testid="library-edit" @click="openSettings">
            {{ t("common.edit") }}
          </AppButton>
          <AppButton data-testid="library-delete" variant="danger" @click="openDelete">
            {{ t("common.delete") }}
          </AppButton>
        </div>
      </header>

      <Banner v-if="!library.effective_writable" tone="warning">
        <strong>{{ t("library.readOnlyTitle") }}</strong>
        {{ library.read_only_reason ?? t("errors.unknown") }} · {{ t("library.readOnlyBody") }}
      </Banner>

      <LibraryTabs :model-value="tab" @update:model-value="changeTab" />

      <section
        v-if="tab === 'overview'"
        class="library-detail__section"
        data-testid="library-overview-tab"
      >
        <div class="library-detail__section-head">
          <h2>{{ t("library.overview") }}</h2>
          <AppButton data-testid="library-review" @click="goReview">
            {{ t("library.review") }}
          </AppButton>
        </div>
        <dl class="library-detail__stats" data-testid="library-stats">
          <div v-for="item in statItems" :key="item.label">
            <dt>{{ item.label }}</dt>
            <dd>{{ formatCount(item.value) }}</dd>
          </div>
        </dl>
      </section>

      <section v-if="tab === 'overview'" class="library-detail__section">
        <h2>{{ t("library.recentTasks") }}</h2>
        <p v-if="tasksLoading" class="library-detail__muted">{{ t("common.loading") }}</p>
        <p v-else-if="tasksError" class="library-detail__inline-error">
          {{ tasksError.message }}
        </p>
        <p v-else-if="tasks.length === 0" class="library-detail__muted">
          {{ t("library.noTasks") }}
        </p>
        <div v-else class="table-wrap">
          <table class="data-table data-table--cards table table-sm">
            <thead>
              <tr>
                <th>{{ t("common.type") }}</th>
                <th>{{ t("common.status") }}</th>
                <th>{{ t("common.progress") }}</th>
                <th>{{ t("common.createdAt") }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="task in tasks" :key="task.id">
                <td :data-label="t('common.type')">{{ t(taskTypeLabelKey(task.type)) }}</td>
                <td :data-label="t('common.status')">
                  <StatusBadge
                    :tone="toneForTaskStatus(task.status)"
                    :label="t(taskStatusLabelKey(task.status))"
                  />
                </td>
                <td class="library-detail__number" :data-label="t('common.progress')">
                  {{ Math.round(task.progress * 100) }}%
                  <span v-if="task.counts.total !== undefined">
                    · {{ task.counts.done ?? 0 }} / {{ task.counts.total }}
                  </span>
                </td>
                <td :data-label="t('common.createdAt')">
                  <RelativeTime :ms="task.created_at_ms" />
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section v-if="tab === 'overview'" class="library-detail__section">
        <div class="library-detail__section-head">
          <h2>{{ t("library.recentPlans") }}</h2>
          <div class="library-detail__section-actions">
            <RouterLink
              class="library-detail__link"
              data-testid="library-all-plans"
              :to="{ name: 'plans', query: { library_id: libraryId } }"
            >
              {{ t("library.allPlans") }}
            </RouterLink>
          </div>
        </div>
        <p v-if="plansLoading" class="library-detail__muted">{{ t("common.loading") }}</p>
        <p v-else-if="plansError" class="library-detail__inline-error">
          {{ plansError.message }}
        </p>
        <p v-else-if="plans.length === 0" class="library-detail__muted">
          {{ t("library.noPlans") }}
        </p>
        <div v-else class="table-wrap">
          <table class="data-table data-table--cards table table-sm">
            <thead>
              <tr>
                <th>ID</th>
                <th>{{ t("library.planMode") }}</th>
                <th>{{ t("common.status") }}</th>
                <th>{{ t("library.planItems") }}</th>
                <th>{{ t("common.createdAt") }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="plan in plans" :key="plan.id">
                <td class="library-detail__number" data-label="ID">#{{ plan.id }}</td>
                <td :data-label="t('library.planMode')">{{ t(`planMode.${plan.mode}`) }}</td>
                <td :data-label="t('common.status')">
                  <StatusBadge
                    :tone="toneForPlanStatus(plan.status)"
                    :label="t(planStatusLabelKey(plan.status))"
                  />
                </td>
                <td class="library-detail__number" :data-label="t('library.planItems')">
                  {{
                    plan.summary.items !== undefined
                      ? formatCount(plan.summary.items)
                      : t("common.notAvailable")
                  }}
                </td>
                <td :data-label="t('common.createdAt')">
                  <RelativeTime :ms="plan.created_at_ms" />
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section
        v-else-if="tab === 'series'"
        class="library-detail__section"
        data-testid="library-series-tab"
      >
        <SeriesTable
          :series="seriesItems"
          :loading="seriesLoading"
          :error="seriesError"
          :filters="seriesFilters"
          :total="seriesTotal"
          @select="selectSeries"
          @change="applySeriesChange"
          @review="reviewSeries"
        />
      </section>

      <section
        v-else-if="tab === 'exclusions'"
        class="library-detail__section"
        data-testid="library-exclusions-tab"
      >
        <ExclusionsEditor :library="library" @saved="onLibraryContentSaved" />
      </section>

      <section
        v-else-if="tab === 'templates'"
        class="library-detail__section"
        data-testid="library-templates-tab"
      >
        <TemplateEditor :library="library" @saved="onLibraryContentSaved" />
      </section>

      <section
        v-else-if="tab === 'plans'"
        class="library-detail__section"
        data-testid="library-plans-tab"
      >
        <div class="library-detail__section-head">
          <h2>{{ t("library.tabs.plans") }}</h2>
          <div class="library-detail__section-actions">
            <AppButton
              data-testid="library-plans-generate"
              variant="primary"
              @click="planOpen = true"
            >
              {{ t("library.generatePlan") }}
            </AppButton>
            <RouterLink
              class="library-detail__link"
              :to="{ name: 'plans', query: { library_id: libraryId } }"
            >
              {{ t("library.allPlans") }}
            </RouterLink>
          </div>
        </div>
        <p v-if="plansTabTotal > 100" class="library-detail__muted">
          {{ t("library.planLimit") }}
        </p>
        <p v-if="plansTabLoading" class="library-detail__muted">{{ t("common.loading") }}</p>
        <p v-else-if="plansTabError" class="library-detail__inline-error">
          {{ plansTabError.message }}
        </p>
        <p v-else-if="plansTabItems.length === 0" class="library-detail__muted">
          {{ t("library.noPlans") }}
        </p>
        <div v-else class="table-wrap">
          <table class="data-table data-table--cards table table-sm">
            <thead>
              <tr>
                <th>ID</th>
                <th>{{ t("library.planMode") }}</th>
                <th>{{ t("common.status") }}</th>
                <th>{{ t("library.planItems") }}</th>
                <th>{{ t("common.createdAt") }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="plan in plansTabItems" :key="plan.id">
                <td class="library-detail__number" data-label="ID">#{{ plan.id }}</td>
                <td :data-label="t('library.planMode')">{{ t(`planMode.${plan.mode}`) }}</td>
                <td :data-label="t('common.status')">
                  <StatusBadge
                    :tone="toneForPlanStatus(plan.status)"
                    :label="t(planStatusLabelKey(plan.status))"
                  />
                </td>
                <td class="library-detail__number" :data-label="t('library.planItems')">
                  {{
                    plan.summary.items !== undefined
                      ? formatCount(plan.summary.items)
                      : t("common.notAvailable")
                  }}
                </td>
                <td :data-label="t('common.createdAt')">
                  <RelativeTime :ms="plan.created_at_ms" />
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section
        v-else-if="tab === 'danger'"
        class="library-detail__section"
        data-testid="library-danger-tab"
      >
        <DangerZone
          :library="library"
          :running-task-count="runningTaskCount"
          @request-delete="openDelete"
        />
      </section>

      <ScanDialog
        :open="scanOpen"
        :library="library"
        @update:open="scanOpen = $event"
        @started="onScanStarted"
      />

      <PlanCreateDialog
        :open="planOpen"
        :library="library"
        @update:open="planOpen = $event"
        @started="onPlanStarted"
      />

      <LibrarySettingsDrawer
        :open="settingsOpen"
        :library="library"
        @update:open="onSettingsOpen"
        @saved="onSaved"
      />

      <Drawer
        :open="selectedSeriesId !== null"
        :title="drawerTitle || t('library.series.openDetail')"
        :description="t('library.series.openDetail')"
        @update:open="onDrawerOpen"
      >
        <p v-if="detailLoading" class="library-detail__muted">{{ t("common.loading") }}</p>
        <ErrorState
          v-else-if="detailError"
          :code="detailError.code"
          :title="t('library.series.openDetail')"
          :message="detailError.message"
          retryable
          @retry="detailQuery.refetch()"
        />
        <SeriesDetailPanel
          v-else-if="selectedSeries"
          :series="selectedSeries"
          :files="seriesFiles"
          :files-loading="filesLoading"
          :files-error="filesError"
          @scrape="scrapeMutation.mutate()"
          @clear-match="clearOpen = true"
          @ignore="ignoreMutation.mutate(true)"
          @unignore="ignoreMutation.mutate(false)"
          @open-candidates="goCandidates"
          @generate-plan="planOpen = true"
        />
      </Drawer>

      <ConfirmDialog
        :open="clearOpen"
        :title="t('review.clearMatchTitle')"
        :description="t('review.clearMatchBody')"
        :confirm-label="t('review.clearMatch')"
        :cancel-label="t('common.cancel')"
        danger
        :confirm-disabled="clearMutation.isPending.value"
        @update:open="clearOpen = $event"
        @confirm="confirmClear"
      />

      <ConfirmDialog
        :open="matchOpen"
        :title="t('library.autoMatchTitle')"
        :description="t('library.autoMatchBody')"
        :confirm-label="t('library.autoMatchConfirm')"
        :cancel-label="t('common.cancel')"
        :confirm-disabled="autoMatchMutation.isPending.value"
        confirm-test-id="confirm-auto-match"
        @update:open="matchOpen = $event"
        @confirm="confirmAutoMatch"
      />

      <ConfirmDialog
        :open="deleteOpen"
        :title="t('library.deleteTitle')"
        :description="t('library.deleteBody')"
        :confirm-label="t('common.delete')"
        :cancel-label="t('common.cancel')"
        danger
        :require-text="deleteRequiresName ? library.name : undefined"
        :require-text-label="t('library.deleteNamePrompt')"
        :confirm-disabled="deleting"
        @update:open="onDeleteOpen"
        @confirm="confirmDelete"
      >
        <p v-if="deleteError" class="library-detail__inline-error" role="alert">
          {{ deleteError }}
        </p>
      </ConfirmDialog>
    </template>
  </div>
</template>

<style scoped>
.library-detail {
  display: grid;
  gap: var(--space-5);
}

.library-detail__header {
  display: grid;
  gap: var(--space-4);
}

.library-detail__heading {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-3);
}

.library-detail__heading h1 {
  font-size: var(--text-2xl);
}

.library-detail__meta {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-5);
  margin: 0;
  font-size: var(--text-sm);
}

.library-detail__meta dt {
  color: var(--text-muted);
  font-size: var(--text-xs);
}

.library-detail__meta dd {
  margin: 0;
}

.library-detail__actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-3);
}

.library-detail__section {
  display: grid;
  gap: var(--space-3);
  padding-top: var(--space-4);
  border-top: 1px solid var(--line);
}

.library-detail__section h2 {
  font-size: var(--text-lg);
  font-weight: var(--weight-semibold);
}

.library-detail__section-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-3);
}

.library-detail__section-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-3);
}

.library-detail__link {
  color: var(--info);
  font-size: var(--text-sm);
}

.library-detail__stats {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-6);
  margin: 0;
}

.library-detail__stats dt {
  color: var(--text-muted);
  font-size: var(--text-xs);
}

.library-detail__stats dd {
  margin: 0;
  font-size: var(--text-xl);
  font-variant-numeric: tabular-nums;
}

.library-detail__muted {
  color: var(--text-muted);
  font-size: var(--text-sm);
}

.library-detail__inline-error {
  color: var(--danger);
  font-size: var(--text-sm);
}

.library-detail__number {
  font-family: var(--font-mono);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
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

.library-detail__skeleton {
  display: grid;
  gap: var(--space-4);
}

.skeleton {
  background: var(--surface-2);
  border: 1px solid var(--line);
}

.skeleton--title {
  width: 220px;
  height: 32px;
}

.skeleton--line {
  width: 420px;
  max-width: 100%;
  height: 16px;
}

.skeleton--block {
  width: 100%;
  height: 120px;
}
</style>
