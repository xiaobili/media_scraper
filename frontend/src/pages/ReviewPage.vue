<script setup lang="ts">
import { useMutation, useQuery, useQueryClient, keepPreviousData } from "@tanstack/vue-query";
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { useI18n } from "vue-i18n";
import { RouterLink, useRoute, useRouter } from "vue-router";
import { createStrmPlan, getLibrary } from "@/api/libraries";
import { normalizeError, type AppError } from "@/api/normalize";
import { queryKeys } from "@/api/query-keys";
import {
  clearSeriesMatch,
  getSeries,
  ignoreSeries,
  listCandidates,
  listSeries,
  listSeriesFiles,
  matchLibrary,
  matchSeries,
  scrapeSeries,
  unignoreSeries,
  type CandidateParams,
  type SeriesFilters,
} from "@/api/series";
import AppButton from "@/components/base/AppButton.vue";
import ConfirmDialog from "@/components/base/ConfirmDialog.vue";
import Drawer from "@/components/base/Drawer.vue";
import ErrorState from "@/components/base/ErrorState.vue";
import ReadOnlyBadge from "@/components/base/ReadOnlyBadge.vue";
import CandidatePanel from "@/components/media/CandidatePanel.vue";
import ReviewQueue from "@/components/media/ReviewQueue.vue";
import StatStrip, { type StatItem } from "@/components/base/StatStrip.vue";
import ReviewSelectionStrip from "@/components/media/ReviewSelectionStrip.vue";
import SeriesDetailPanel from "@/components/media/SeriesDetailPanel.vue";
import PlanCreateDialog from "@/components/plans/PlanCreateDialog.vue";
import { useMediaQuery } from "@/composables/useMediaQuery";
import { MAX_BATCH_ITEMS, useReviewBatch } from "@/composables/useReviewBatch";
import { usePlanGeneration } from "@/composables/usePlanGeneration";
import type { Provider } from "@/domain/library";
import type { Candidate, Series, SeriesState } from "@/domain/series";
import type { Task } from "@/domain/task";
import { translateError } from "@/i18n/errors";
import { formatCount } from "@/lib/format";
import { seriesStateLabelKey } from "@/lib/labels";
import { isEditableTarget, nextSeriesId, sortSeriesForReview } from "@/lib/review";
import {
  changeReviewFilters,
  parseReviewFilters,
  reviewFilterQuery,
  REVIEW_STATES,
} from "@/lib/review-filters";
import { rememberReviewLibrary } from "@/lib/review-entry";
import { useToastStore } from "@/stores/toast";

const { t } = useI18n();
const translate = (key: string): string => t(key);
const route = useRoute();
const router = useRouter();
const queryClient = useQueryClient();
const toast = useToastStore();

const libraryId = Number(route.params.id);
rememberReviewLibrary(libraryId);

const filters = computed(() => parseReviewFilters(route.query as Record<string, unknown>));
const selectedId = computed<number | null>(() => filters.value.series ?? null);
const mobileDetail = ref(Boolean(filters.value.series));
const clearOpen = ref(false);
const candidateOpen = ref(false);
const candidateSearched = ref(false);
const candidateSeriesId = ref<number | null>(null);
const submittedQuery = ref("");
const submittedProvider = ref<Provider | null>(null);
const candidateActionError = ref<AppError | null>(null);
const busySubjectId = ref<string | null>(null);
const queueRef = ref<{ focusSearch: () => void } | null>(null);
const wide = useMediaQuery("(min-width: 1024px)");
const selectedSeriesById = ref(new Map<number, Series>());
const planOpen = ref(false);
const planDialogSeriesIds = ref<number[]>();
const autoMatchOpen = ref(false);

const batch = useReviewBatch({
  match: (item) =>
    matchSeries(item.id, {
      provider: item.provider as Provider,
      subject_id: item.provider_subject_id as string,
      lock: true,
    }),
  scrape: (item) => scrapeSeries(item.id, {}),
});

const listFilters = computed<SeriesFilters>(() => {
  const next: SeriesFilters = {
    state: filters.value.state,
    page: filters.value.page,
    page_size: filters.value.page_size,
  };
  if (filters.value.q) next.q = filters.value.q;
  return next;
});

const libraryQuery = useQuery({
  queryKey: computed(() => queryKeys.library(libraryId)),
  queryFn: () => getLibrary(libraryId),
  staleTime: 60_000,
});

const countsQuery = useQuery({
  queryKey: queryKeys.seriesCounts(libraryId),
  queryFn: async ({ signal }) => {
    const entries = await Promise.all(
      REVIEW_STATES.map(async (state) => {
        const page = await listSeries(libraryId, { state, page: 1, page_size: 1 }, { signal });
        return [state, page.total] as const;
      }),
    );
    return Object.fromEntries(entries) as Record<SeriesState, number>;
  },
  staleTime: 30_000,
});

const seriesQuery = useQuery({
  queryKey: computed(() => queryKeys.seriesList(libraryId, listFilters.value)),
  queryFn: ({ signal }) => listSeries(libraryId, listFilters.value, { signal }),
  placeholderData: keepPreviousData,
  staleTime: 30_000,
});

const detailQuery = useQuery({
  queryKey: computed(() => queryKeys.series(selectedId.value ?? 0)),
  queryFn: ({ signal }) => getSeries(selectedId.value as number, { signal }),
  enabled: computed(() => selectedId.value !== null),
  staleTime: 30_000,
});

const filesQuery = useQuery({
  queryKey: computed(() => queryKeys.seriesFiles(selectedId.value ?? 0)),
  queryFn: ({ signal }) => listSeriesFiles(selectedId.value as number, { signal }),
  enabled: computed(() => selectedId.value !== null),
  staleTime: 30_000,
});

const candidateParams = computed<CandidateParams>(() => {
  const params: CandidateParams = {};
  if (submittedQuery.value) params.query = submittedQuery.value;
  if (submittedProvider.value) params.provider = submittedProvider.value;
  return params;
});

const candidateQuery = useQuery({
  queryKey: computed(() =>
    queryKeys.candidates(candidateSeriesId.value ?? 0, candidateParams.value),
  ),
  queryFn: ({ signal }) =>
    listCandidates(candidateSeriesId.value as number, candidateParams.value, { signal }),
  enabled: computed(
    () =>
      candidateSearched.value &&
      selectedId.value !== null &&
      candidateSeriesId.value === selectedId.value,
  ),
  staleTime: 30_000,
  retry: 1,
});

const library = computed(() => libraryQuery.data.value ?? null);
const series = computed<Series[]>(() => seriesQuery.data.value?.items ?? []);
const total = computed(() => seriesQuery.data.value?.total ?? 0);
const selectedQueueSeries = computed(() => [...selectedSeriesById.value.values()]);
const selectedPlanSeriesIds = computed(() =>
  selectedQueueSeries.value
    .filter((item) => item.match_state === "matched" || item.match_state === "locked")
    .map((item) => item.id),
);
const strmPlanDisabled = computed(() => {
  const value = library.value;
  return value === null || !value.strm || value.media_type === "movie";
});
const strmPlanDisabledReason = computed(() => {
  const value = library.value;
  if (value === null) return t("review.strmPlanNotConfigured");
  if (value.media_type === "movie") return t("review.strmPlanMovieUnsupported");
  if (!value.strm) return t("review.strmPlanNotConfigured");
  return "";
});
const batchDisabled = computed(
  () =>
    batch.running.value ||
    selectedQueueSeries.value.length === 0 ||
    selectedQueueSeries.value.length > MAX_BATCH_ITEMS,
);
const selectedSeries = computed<Series | null>(() => detailQuery.data.value ?? null);
const files = computed(() => filesQuery.data.value ?? []);
const candidates = computed(() =>
  candidateSearched.value && candidateSeriesId.value === selectedId.value
    ? (candidateQuery.data.value ?? [])
    : [],
);
const candidateError = computed<AppError | null>(() => {
  if (candidateActionError.value) return candidateActionError.value;
  return candidateQuery.error.value ? normalizeError(candidateQuery.error.value) : null;
});

const emptyCounts: Record<SeriesState, number | null> = {
  unmatched: null,
  low_confidence: null,
  matched: null,
  locked: null,
  ignored: null,
};
const counts = computed(() => countsQuery.data.value ?? emptyCounts);

const kpiItems = computed<StatItem[]>(() =>
  REVIEW_STATES.map((state) => ({
    key: state,
    label: t(seriesStateLabelKey(state)),
    value: counts.value[state] === null ? "—" : formatCount(counts.value[state] ?? 0),
    tone: state === "low_confidence" ? "warning" : state === "unmatched" ? "danger" : "default",
  })),
);
const planGeneration = usePlanGeneration({
  onReady: (id) => void router.push({ name: "planDetail", params: { id } }),
  onNoChanges: (message) => toast.push("info", message),
});

watch(series, (current) => {
  const next = new Map(selectedSeriesById.value);
  let changed = false;
  for (const item of current) {
    if (next.has(item.id)) {
      next.set(item.id, item);
      changed = true;
    }
  }
  if (changed) selectedSeriesById.value = next;
});

const libraryError = computed(() =>
  libraryQuery.error.value ? normalizeError(libraryQuery.error.value) : null,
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

watch(selectedId, (id) => {
  mobileDetail.value = id !== null;
  candidateSearched.value = false;
  candidateSeriesId.value = null;
  submittedQuery.value = "";
  submittedProvider.value = null;
  candidateOpen.value = false;
  candidateActionError.value = null;
});

watch(
  () => route.query.auto_match,
  (value) => {
    if (value !== "1") return;
    autoMatchOpen.value = true;
    const query = { ...route.query };
    delete query.auto_match;
    void router.replace({ query });
  },
  { immediate: true },
);

function updateFilters(patch: Partial<ReturnType<typeof parseReviewFilters>>): void {
  const next = changeReviewFilters(filters.value, patch);
  void router.push({ query: reviewFilterQuery(next) });
}

function selectSeries(id: number): void {
  mobileDetail.value = true;
  void router.push({
    query: reviewFilterQuery({ ...filters.value, series: id }),
  });
}

function backToQueue(): void {
  mobileDetail.value = false;
}

function refresh(): void {
  void queryClient.invalidateQueries({ queryKey: queryKeys.seriesRoot });
}

function showError(error: unknown): void {
  const appError = normalizeError(error);
  toast.push("error", translateError(translate, appError.code, appError.message));
}

const autoMatchMutation = useMutation({
  mutationFn: () => matchLibrary(libraryId),
  onSuccess: () => {
    autoMatchOpen.value = false;
    toast.push("success", t("review.autoMatchStarted"));
    void queryClient.invalidateQueries({ queryKey: queryKeys.tasksRoot });
  },
  onError: showError,
});

function toggleSelection(id: number): void {
  if (batch.running.value) return;
  const item = series.value.find((entry) => entry.id === id);
  if (!item || !item.provider || !item.provider_subject_id) return;

  const next = new Map(selectedSeriesById.value);
  if (next.has(id)) {
    next.delete(id);
  } else {
    next.set(id, item);
  }
  selectedSeriesById.value = next;
}

function openSelectedPlan(): void {
  if (selectedPlanSeriesIds.value.length === 0) return;
  planDialogSeriesIds.value = [...selectedPlanSeriesIds.value];
  planOpen.value = true;
}

function openFocusedSeriesPlan(): void {
  if (selectedId.value === null) return;
  planDialogSeriesIds.value = [selectedId.value];
  planOpen.value = true;
}

function onPlanStarted(task: Task): void {
  planOpen.value = false;
  planGeneration.start(task.id);
  void Promise.all([
    queryClient.invalidateQueries({ queryKey: queryKeys.tasksRoot }),
    queryClient.invalidateQueries({ queryKey: queryKeys.plansRoot }),
  ]);
}

async function startSelectedStrmPlan(): Promise<void> {
  if (selectedPlanSeriesIds.value.length === 0) return;
  try {
    const task = await createStrmPlan(libraryId, [...selectedPlanSeriesIds.value]);
    planGeneration.start(task.id);
    void Promise.all([
      queryClient.invalidateQueries({ queryKey: queryKeys.tasksRoot }),
      queryClient.invalidateQueries({ queryKey: queryKeys.plansRoot }),
    ]);
  } catch (error) {
    const appError = normalizeError(error);
    toast.push("error", translateError(translate, appError.code, appError.message));
  }
}

function clearSelection(): void {
  if (batch.running.value) return;
  selectedSeriesById.value = new Map();
  batch.reset();
}

async function startBatch(): Promise<void> {
  if (batchDisabled.value) return;
  const items = selectedQueueSeries.value;

  await batch.start(items);
  await Promise.all([
    queryClient.invalidateQueries({ queryKey: queryKeys.seriesRoot }),
    queryClient.invalidateQueries({ queryKey: queryKeys.tasksRoot }),
  ]);

  const done = batch.items.value.filter((item) => item.status === "done").length;
  const failed = batch.items.value.filter((item) => item.status === "failed").length;
  toast.push(failed > 0 ? "error" : "success", t("review.batchSummary", { done, failed }));
}

function stopBatch(): void {
  batch.stop();
  toast.push("info", t("review.batchStopped"));
}

function openAutoMatch(): void {
  autoMatchOpen.value = true;
}

function confirmAutoMatch(): void {
  if (autoMatchMutation.isPending.value) return;
  autoMatchMutation.mutate();
}

const scrapeMutation = useMutation({
  mutationFn: () => scrapeSeries(selectedId.value as number, {}),
  onSuccess: () => {
    toast.push("success", t("review.scrapeStarted"));
    void queryClient.invalidateQueries({ queryKey: queryKeys.tasksRoot });
  },
  onError: showError,
});

const clearMutation = useMutation({
  mutationFn: () => clearSeriesMatch(selectedId.value as number),
  onSuccess: () => {
    clearOpen.value = false;
    toast.push("success", t("review.clearMatchDone"));
    void queryClient.invalidateQueries({ queryKey: queryKeys.seriesRoot });
  },
  onError: showError,
});

const ignoreMutation = useMutation({
  mutationFn: (ignore: boolean) => {
    const id = selectedId.value as number;
    return ignore ? ignoreSeries(id) : unignoreSeries(id);
  },
  onSuccess: (_data, ignore) => {
    toast.push("success", ignore ? t("review.ignoreDone") : t("review.unignoreDone"));
    void queryClient.invalidateQueries({ queryKey: queryKeys.seriesRoot });
  },
  onError: showError,
});

function handleScrape(): void {
  if (selectedId.value === null || scrapeMutation.isPending.value) return;
  scrapeMutation.mutate();
}

function handleClear(): void {
  if (selectedId.value === null) return;
  clearMutation.mutate();
}

function handleIgnore(): void {
  if (selectedId.value === null) return;
  ignoreMutation.mutate(true);
}

function handleUnignore(): void {
  if (selectedId.value === null) return;
  ignoreMutation.mutate(false);
}

function onSearch(payload: { query: string; provider: Provider | null }): void {
  candidateSeriesId.value = selectedId.value;
  submittedQuery.value = payload.query;
  submittedProvider.value = payload.provider;
  candidateSearched.value = true;
  candidateActionError.value = null;
}

function retryCandidates(): void {
  candidateActionError.value = null;
  void candidateQuery.refetch();
}

const lockMutation = useMutation({
  mutationFn: (payload: { provider: Provider; subjectId: string }) =>
    matchSeries(selectedId.value as number, {
      provider: payload.provider,
      subject_id: payload.subjectId,
      lock: true,
    }),
  onSuccess: () => {
    candidateActionError.value = null;
    toast.push("success", t("review.candidateLocked"));
    void queryClient.invalidateQueries({ queryKey: queryKeys.seriesRoot });
  },
  onError: (error) => {
    candidateActionError.value = normalizeError(error);
  },
  onSettled: () => {
    busySubjectId.value = null;
  },
});

function lockCandidate(candidate: Candidate): void {
  if (selectedId.value === null || busySubjectId.value !== null) return;
  busySubjectId.value = candidate.subject_id;
  candidateActionError.value = null;
  lockMutation.mutate({ provider: candidate.provider, subjectId: candidate.subject_id });
}

function manualLock(payload: { provider: Provider; subjectId: string }): void {
  if (selectedId.value === null || busySubjectId.value !== null) return;
  busySubjectId.value = payload.subjectId;
  candidateActionError.value = null;
  lockMutation.mutate(payload);
}

async function lockAndScrape(candidate: Candidate): Promise<void> {
  const id = selectedId.value;
  if (id === null || busySubjectId.value !== null) return;

  busySubjectId.value = candidate.subject_id;
  candidateActionError.value = null;

  try {
    await matchSeries(id, {
      provider: candidate.provider,
      subject_id: candidate.subject_id,
      lock: true,
    });
  } catch (error) {
    candidateActionError.value = normalizeError(error);
    busySubjectId.value = null;
    return;
  }

  toast.push("success", t("review.candidateLocked"));
  void queryClient.invalidateQueries({ queryKey: queryKeys.seriesRoot });

  try {
    await scrapeSeries(id, {});
    toast.push("success", t("review.scrapeStarted"));
    void queryClient.invalidateQueries({ queryKey: queryKeys.tasksRoot });
  } catch (error) {
    const appError = normalizeError(error);
    candidateActionError.value = appError;
    toast.push("error", t("review.candidateScrapeFailed", { message: appError.message }));
  } finally {
    busySubjectId.value = null;
  }
}

function moveSelection(direction: 1 | -1): void {
  const ids = sortSeriesForReview(series.value).map((item) => item.id);
  const next = nextSeriesId(ids, selectedId.value, direction);
  if (next === null || next === selectedId.value) return;
  selectSeries(next);
  void nextTick(() => {
    document.querySelector<HTMLElement>(`[data-testid="series-row-${next}"]`)?.focus();
  });
}

function handleKeydown(event: KeyboardEvent): void {
  if (document.querySelector('[role="alertdialog"]') !== null) return;

  const key = event.key;
  if (isEditableTarget(event.target) && key !== "Escape") return;
  if (event.metaKey || event.ctrlKey || event.altKey) return;

  if (key === "Escape") {
    if (candidateOpen.value) {
      candidateOpen.value = false;
    } else if (mobileDetail.value) {
      backToQueue();
    }
    return;
  }

  if (document.querySelector('[role="dialog"]') !== null) return;

  if (key === "j" || key === "J") {
    moveSelection(1);
    return;
  }
  if (key === "k" || key === "K") {
    moveSelection(-1);
    return;
  }
  if (key === "Enter") {
    if (selectedId.value !== null) mobileDetail.value = true;
    return;
  }
  if (key === "l" || key === "L") {
    const first = candidates.value[0];
    if (!first) {
      toast.push("info", t("review.keyboard.noCandidate"));
    } else {
      lockCandidate(first);
    }
    return;
  }
  if (key === "s" || key === "S") {
    if (!selectedSeries.value?.provider) {
      toast.push("info", t("review.keyboard.unmatched"));
    } else {
      handleScrape();
    }
    return;
  }
  if (key === "/") {
    event.preventDefault();
    queueRef.value?.focusSearch();
  }
}

onMounted(() => {
  window.addEventListener("keydown", handleKeydown);
});

onBeforeUnmount(() => {
  window.removeEventListener("keydown", handleKeydown);
});
</script>

<template>
  <div
    class="page review grid gap-4"
    :class="{ 'review--detail-open': mobileDetail }"
    data-testid="review-root"
  >
    <ErrorState
      v-if="libraryError"
      :code="libraryError.code"
      :title="t('review.title')"
      :message="libraryError.message"
      retryable
      @retry="libraryQuery.refetch()"
    />

    <template v-else>
      <header class="review__header flex items-start justify-between gap-4">
        <div class="review__heading grid gap-1">
          <RouterLink
            class="review__back text-xs text-info no-underline"
            :to="{ name: 'libraryDetail', params: { id: libraryId } }"
          >
            ← {{ t("common.back") }}
          </RouterLink>
          <div class="review__title-row flex flex-wrap items-center gap-3">
            <h1 class="text-[32px]">
              {{ library?.name ?? t("common.loading") }} · {{ t("review.title") }}
            </h1>
            <ReadOnlyBadge
              v-if="library"
              :writable="library.effective_writable"
              :reason="library.read_only_reason"
            />
          </div>
          <p v-if="library && library.stats.series > 0" class="review__meta text-sm text-muted">
            {{ t("review.entryPending", { count: library.stats.review_pending }) }}
          </p>
        </div>
        <div class="review__header-actions flex flex-wrap gap-2">
          <AppButton
            data-testid="review-auto-match"
            :disabled="autoMatchMutation.isPending.value"
            @click="openAutoMatch"
          >
            {{ t("review.autoMatch") }}
          </AppButton>
          <AppButton data-testid="review-refresh" @click="refresh">
            {{ t("common.refresh") }}
          </AppButton>
        </div>
      </header>

      <p
        v-if="library && !library.effective_writable"
        class="review__readonly border border-warning px-3 py-2 text-sm text-muted"
      >
        {{ library.read_only_reason ?? t("common.readOnly") }} · {{ t("library.readOnlyBody") }}
      </p>

      <StatStrip :items="kpiItems" test-id-prefix="review-kpi" />

      <ReviewSelectionStrip
        v-if="selectedSeriesById.size > 0 || batch.items.value.length > 0"
        :items="batch.items.value"
        :selected-count="selectedQueueSeries.length"
        :plan-eligible-count="selectedPlanSeriesIds.length"
        :running="batch.running.value"
        :batch-disabled="batchDisabled"
        :strm-plan-disabled="strmPlanDisabled"
        :strm-plan-title="strmPlanDisabledReason"
        @start="startBatch"
        @generate-plan="openSelectedPlan"
        @generate-strm-plan="startSelectedStrmPlan"
        @stop="stopBatch"
        @clear="clearSelection"
      />

      <div class="review__grid grid items-start gap-4 lg:grid-cols-[minmax(0,1fr)_360px]">
        <section class="review__queue-column min-w-0" :class="{ 'max-lg:hidden': mobileDetail }">
          <ReviewQueue
            ref="queueRef"
            :series="series"
            :counts="counts"
            :filters="filters"
            :total="total"
            :loading="seriesQuery.isPending.value"
            :error="seriesError"
            :selected-id="selectedId"
            :unscanned="library ? library.stats.series === 0 : false"
            :library-id="libraryId"
            :selected-ids="[...selectedSeriesById.keys()]"
            :selection-disabled="batch.running.value"
            @select="selectSeries"
            @change="updateFilters"
            @toggle-selection="toggleSelection"
          />
        </section>

        <section
          class="review__detail grid min-w-0 content-start gap-3"
          :class="{ 'max-lg:hidden': !mobileDetail }"
          data-testid="review-detail"
        >
          <button
            type="button"
            class="review__mobile-back inline-flex min-h-8 items-center border border-line-strong bg-base-200 px-3 text-sm lg:hidden"
            data-testid="review-mobile-back"
            @click="backToQueue"
          >
            {{ t("review.mobileBack") }}
          </button>

          <p v-if="selectedId === null" class="review__placeholder text-sm text-muted">
            {{ t("review.selectSeries") }}
          </p>

          <div
            v-else-if="detailQuery.isPending.value"
            class="review__skeleton grid gap-3"
            aria-busy="true"
          >
            <div class="skeleton skeleton--title" />
            <div class="skeleton skeleton--line" />
            <div class="skeleton skeleton--block" />
          </div>

          <ErrorState
            v-else-if="detailError"
            :code="detailError.code"
            :title="t('review.title')"
            :message="detailError.message"
            retryable
            @retry="detailQuery.refetch()"
          />

          <SeriesDetailPanel
            v-else-if="selectedSeries"
            :series="selectedSeries"
            :files="files"
            :files-loading="filesQuery.isPending.value"
            :files-error="filesError"
            :show-candidates-action="!wide"
            @scrape="handleScrape"
            @clear-match="clearOpen = true"
            @ignore="handleIgnore"
            @unignore="handleUnignore"
            @open-candidates="candidateOpen = true"
            @generate-plan="openFocusedSeriesPlan"
          >
            <template #candidates>
              <div v-if="wide" class="grid gap-2">
                <CandidatePanel
                  :series="selectedSeries"
                  :candidates="candidates"
                  :loading="candidateQuery.isFetching.value"
                  :error="candidateError"
                  :searched="candidateSearched"
                  :searched-query="submittedQuery"
                  :searched-provider="submittedProvider"
                  :busy-subject-id="busySubjectId"
                  @search="onSearch"
                  @lock="lockCandidate"
                  @lock-and-scrape="lockAndScrape"
                  @manual-lock="manualLock"
                  @retry="retryCandidates"
                />
              </div>
            </template>
          </SeriesDetailPanel>
        </section>
      </div>
    </template>

    <Drawer
      v-if="!wide"
      :open="candidateOpen"
      :title="t('review.candidates')"
      :description="t('review.candidateSearch')"
      placement="auto"
      @update:open="candidateOpen = $event"
    >
      <div v-if="selectedSeries" data-testid="candidate-drawer">
        <CandidatePanel
          :series="selectedSeries"
          :candidates="candidates"
          :loading="candidateQuery.isFetching.value"
          :error="candidateError"
          :searched="candidateSearched"
          :searched-query="submittedQuery"
          :searched-provider="submittedProvider"
          :busy-subject-id="busySubjectId"
          @search="onSearch"
          @lock="lockCandidate"
          @lock-and-scrape="lockAndScrape"
          @manual-lock="manualLock"
          @retry="retryCandidates"
        />
      </div>
    </Drawer>

    <PlanCreateDialog
      v-if="library"
      :open="planOpen"
      :library="library"
      :series-ids="planDialogSeriesIds"
      @update:open="planOpen = $event"
      @started="onPlanStarted"
    />

    <ConfirmDialog
      :open="clearOpen"
      :title="t('review.clearMatchTitle')"
      :description="t('review.clearMatchBody')"
      :confirm-label="t('review.clearMatch')"
      :cancel-label="t('common.cancel')"
      confirm-test-id="confirm-clear"
      @update:open="clearOpen = $event"
      @confirm="handleClear"
      @cancel="clearOpen = false"
    />

    <ConfirmDialog
      :open="autoMatchOpen"
      :title="t('review.autoMatchTitle')"
      :description="t('review.autoMatchBody')"
      :confirm-label="t('review.autoMatch')"
      :cancel-label="t('common.cancel')"
      confirm-test-id="confirm-auto-match"
      :confirm-disabled="autoMatchMutation.isPending.value"
      @update:open="autoMatchOpen = $event"
      @confirm="confirmAutoMatch"
      @cancel="autoMatchOpen = false"
    />
  </div>
</template>
