<script setup lang="ts">
import { useMutation, useQuery, useQueryClient, keepPreviousData } from "@tanstack/vue-query";
import { computed, ref, watch } from "vue";
import { useI18n } from "vue-i18n";
import { RouterLink, useRoute, useRouter } from "vue-router";
import { getLibrary } from "@/api/libraries";
import { normalizeError } from "@/api/normalize";
import { queryKeys } from "@/api/query-keys";
import {
  clearSeriesMatch,
  getSeries,
  ignoreSeries,
  listSeries,
  listSeriesFiles,
  scrapeSeries,
  unignoreSeries,
  type SeriesFilters,
} from "@/api/series";
import AppButton from "@/components/base/AppButton.vue";
import ConfirmDialog from "@/components/base/ConfirmDialog.vue";
import ErrorState from "@/components/base/ErrorState.vue";
import ReadOnlyBadge from "@/components/base/ReadOnlyBadge.vue";
import ReviewQueue from "@/components/media/ReviewQueue.vue";
import SeriesDetailPanel from "@/components/media/SeriesDetailPanel.vue";
import type { Series, SeriesState } from "@/domain/series";
import { translateError } from "@/i18n/errors";
import { changeReviewFilters, parseReviewFilters, reviewFilterQuery, REVIEW_STATES } from "@/lib/review-filters";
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
        const page = await listSeries(
          libraryId,
          { state, page: 1, page_size: 1 },
          { signal },
        );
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

const library = computed(() => libraryQuery.data.value ?? null);
const series = computed<Series[]>(() => seriesQuery.data.value?.items ?? []);
const total = computed(() => seriesQuery.data.value?.total ?? 0);
const selectedSeries = computed<Series | null>(() => detailQuery.data.value ?? null);
const files = computed(() => filesQuery.data.value ?? []);

const emptyCounts: Record<SeriesState, number | null> = {
  unmatched: null,
  low_confidence: null,
  matched: null,
  locked: null,
  ignored: null,
};
const counts = computed(() => countsQuery.data.value ?? emptyCounts);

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
});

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
</script>

<template>
  <div
    class="page review"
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
      <header class="review__header">
        <div class="review__heading">
          <RouterLink
            class="review__back"
            :to="{ name: 'libraryDetail', params: { id: libraryId } }"
          >
            ← {{ t("common.back") }}
          </RouterLink>
          <div class="review__title-row">
            <h1>{{ library?.name ?? t("common.loading") }} · {{ t("review.title") }}</h1>
            <ReadOnlyBadge
              v-if="library"
              :writable="library.effective_writable"
              :reason="library.read_only_reason"
            />
          </div>
          <p v-if="library && library.stats.series > 0" class="review__meta">
            {{ t("review.entryPending", { count: library.stats.review_pending }) }}
          </p>
        </div>
        <AppButton data-testid="review-refresh" @click="refresh">
          {{ t("common.refresh") }}
        </AppButton>
      </header>

      <p v-if="library && !library.effective_writable" class="review__readonly">
        {{ library.read_only_reason ?? t("common.readOnly") }} · {{ t("library.readOnlyBody") }}
      </p>

      <div class="review__grid">
        <section class="review__queue-column">
          <ReviewQueue
            :series="series"
            :counts="counts"
            :filters="filters"
            :total="total"
            :loading="seriesQuery.isPending.value"
            :error="seriesError"
            :selected-id="selectedId"
            :unscanned="library ? library.stats.series === 0 : false"
            :library-id="libraryId"
            @select="selectSeries"
            @change="updateFilters"
          />
        </section>

        <section class="review__detail" data-testid="review-detail">
          <button
            type="button"
            class="review__mobile-back"
            data-testid="review-mobile-back"
            @click="backToQueue"
          >
            {{ t("review.mobileBack") }}
          </button>

          <p v-if="selectedId === null" class="review__placeholder">
            {{ t("review.selectSeries") }}
          </p>

          <div v-else-if="detailQuery.isPending.value" class="review__skeleton" aria-busy="true">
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
            @scrape="handleScrape"
            @clear-match="clearOpen = true"
            @ignore="handleIgnore"
            @unignore="handleUnignore"
          />
        </section>

        <aside class="review__candidates">
          <h2 class="review__candidates-title">{{ t("review.candidates") }}</h2>
          <p class="review__placeholder">{{ t("review.candidateInitial") }}</p>
        </aside>
      </div>
    </template>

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
  </div>
</template>

<style scoped>
.review {
  display: grid;
  gap: var(--space-4);
}

.review__header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--space-4);
}

.review__heading {
  display: grid;
  gap: var(--space-1);
}

.review__back {
  color: var(--info);
  font-size: var(--text-xs);
  text-decoration: none;
}

.review__title-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-3);
}

.review__title-row h1 {
  font-size: var(--text-2xl);
}

.review__meta {
  color: var(--text-muted);
  font-size: var(--text-sm);
}

.review__readonly {
  padding: var(--space-2) var(--space-3);
  border: 1px solid var(--warning);
  color: var(--text-muted);
  font-size: var(--text-sm);
}

.review__grid {
  display: grid;
  grid-template-columns: 320px minmax(0, 1fr) 380px;
  gap: var(--space-4);
  align-items: start;
}

.review__queue-column,
.review__detail,
.review__candidates {
  min-width: 0;
}

.review__detail {
  display: grid;
  gap: var(--space-3);
  align-content: start;
}

.review__candidates {
  display: grid;
  gap: var(--space-2);
  align-content: start;
  padding-left: var(--space-4);
  border-left: 1px solid var(--line);
}

.review__candidates-title {
  font-size: var(--text-md);
  font-weight: var(--weight-semibold);
}

.review__placeholder {
  color: var(--text-muted);
  font-size: var(--text-sm);
}

.review__skeleton {
  display: grid;
  gap: var(--space-3);
}

.review__mobile-back {
  display: none;
  justify-self: start;
  min-height: var(--control);
  padding: 0 var(--space-3);
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-1);
  background: var(--surface-1);
  color: var(--text);
  font-size: var(--text-sm);
  cursor: pointer;
}

@media (max-width: 1279px) {
  .review__grid {
    grid-template-columns: 300px minmax(0, 1fr);
  }

  .review__candidates {
    display: none;
  }
}

@media (max-width: 959px) {
  .review__grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .review__mobile-back {
    display: inline-flex;
    align-items: center;
  }

  .review:not(.review--detail-open) .review__detail {
    display: none;
  }

  .review--detail-open .review__queue-column {
    display: none;
  }
}
</style>
