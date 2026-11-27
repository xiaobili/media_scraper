<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { useI18n } from "vue-i18n";
import { RouterLink } from "vue-router";
import type { AppError } from "@/api/normalize";
import AppInput from "@/components/base/AppInput.vue";
import EmptyState from "@/components/base/EmptyState.vue";
import ErrorState from "@/components/base/ErrorState.vue";
import type { Series, SeriesState } from "@/domain/series";
import type { ReviewFilters } from "@/lib/review-filters";
import { sortSeriesForReview } from "@/lib/review";
import ReviewStateFilter from "./ReviewStateFilter.vue";
import SeriesRow from "./SeriesRow.vue";

const props = withDefaults(
  defineProps<{
    series: Series[];
    counts: Record<SeriesState, number | null>;
    filters: ReviewFilters;
    total: number;
    loading: boolean;
    error: AppError | null;
    selectedId: number | null;
    unscanned?: boolean;
    libraryId?: number;
    batchSelectedIds?: number[];
    batchDisabled?: boolean;
    planSelectedIds?: number[];
  }>(),
  {
    unscanned: false,
    libraryId: 0,
    batchSelectedIds: () => [],
    batchDisabled: false,
    planSelectedIds: () => [],
  },
);

type ReviewQueueChange = { state?: SeriesState; q?: string; page?: number };

const emit = defineEmits<{
  select: [id: number];
  change: [patch: ReviewQueueChange];
  toggleBatch: [id: number];
  togglePlan: [id: number];
}>();

const { t } = useI18n();

const search = ref(props.filters.q ?? "");
const searchInput = ref<{ focus: () => void } | null>(null);
const revealed = ref(true);

const sorted = computed(() => sortSeriesForReview(props.series));
const pages = computed(() => Math.max(1, Math.ceil(props.total / props.filters.page_size)));

let searchTimer: ReturnType<typeof setTimeout> | null = null;
let revealTimer: ReturnType<typeof setTimeout> | null = null;

watch(search, (value) => {
  if (searchTimer !== null) clearTimeout(searchTimer);
  searchTimer = setTimeout(() => {
    searchTimer = null;
    const trimmed = value.trim();
    if (trimmed === (props.filters.q ?? "")) return;
    emit("change", { q: trimmed });
  }, 300);
});

watch(
  () => props.filters.q,
  (value) => {
    const next = value ?? "";
    if (next !== search.value.trim()) search.value = next;
  },
);

onMounted(() => {
  revealTimer = setTimeout(() => {
    revealed.value = false;
    revealTimer = null;
  }, 400);
});

onBeforeUnmount(() => {
  if (searchTimer !== null) clearTimeout(searchTimer);
  if (revealTimer !== null) clearTimeout(revealTimer);
});

function select(id: number): void {
  emit("select", id);
}

function canSelectForPlan(item: Series): boolean {
  return item.match_state === "matched" || item.match_state === "locked";
}

function focusSearch(): void {
  searchInput.value?.focus();
}

defineExpose({ focusSearch });
</script>

<template>
  <div class="review-queue" data-testid="review-queue">
    <ReviewStateFilter
      :model-value="filters.state"
      :counts="counts"
      @update:model-value="emit('change', { state: $event })"
    />

    <div class="review-queue__search">
      <AppInput
        ref="searchInput"
        v-model="search"
        data-testid="review-search"
        :aria-label="t('review.searchPlaceholder')"
        :placeholder="t('review.searchPlaceholder')"
      />
      <button
        v-if="search"
        type="button"
        class="review-queue__clear"
        data-testid="review-clear-search"
        @click="search = ''"
      >
        {{ t("review.clearSearch") }}
      </button>
    </div>

    <ErrorState
      v-if="error"
      :code="error.code"
      :title="t('review.queue')"
      :message="error.message"
    />

    <p v-else-if="loading" class="review-queue__loading">{{ t("common.loading") }}</p>

    <EmptyState
      v-else-if="unscanned"
      :title="t('review.emptyLibraryTitle')"
      :description="t('review.emptyLibraryBody')"
    >
      <RouterLink
        v-if="libraryId > 0"
        class="review-queue__link"
        :to="{ name: 'libraryDetail', params: { id: libraryId } }"
      >
        {{ t("review.scanLibrary") }}
      </RouterLink>
    </EmptyState>

    <EmptyState
      v-else-if="sorted.length === 0"
      :title="t('review.emptyFilterTitle')"
      :description="t('review.emptyFilterBody')"
    >
      <button
        v-if="filters.q"
        type="button"
        class="review-queue__clear"
        data-testid="review-clear-search"
        @click="search = ''"
      >
        {{ t("review.clearSearch") }}
      </button>
    </EmptyState>

    <ul v-else class="review-queue__list" :class="{ 'review-queue__list--reveal': revealed }">
      <SeriesRow
        v-for="(item, index) in sorted"
        :key="item.id"
        :series="item"
        :index="index + 1"
        :selected="selectedId === item.id"
        :batch-selected="batchSelectedIds.includes(item.id)"
        :batch-disabled="batchDisabled || !item.provider || !item.provider_subject_id"
        :plan-selected="planSelectedIds.includes(item.id)"
        :plan-disabled="!canSelectForPlan(item)"
        :style="{ animationDelay: `${Math.min(index * 24, 320)}ms` }"
        @select="select"
        @toggle-batch="emit('toggleBatch', $event)"
        @toggle-plan="emit('togglePlan', $event)"
      />
    </ul>

    <footer class="review-queue__footer">
      <span class="review-queue__total">{{ t("task.total", { total }) }}</span>
      <div class="review-queue__pager">
        <button
          type="button"
          class="review-queue__page"
          data-testid="review-prev"
          :disabled="filters.page <= 1"
          @click="emit('change', { page: filters.page - 1 })"
        >
          {{ t("task.previousPage") }}
        </button>
        <span class="review-queue__page-label">
          {{ t("task.pagination", { page: filters.page, pages }) }}
        </span>
        <button
          type="button"
          class="review-queue__page"
          data-testid="review-next"
          :disabled="filters.page >= pages"
          @click="emit('change', { page: filters.page + 1 })"
        >
          {{ t("task.nextPage") }}
        </button>
      </div>
      <p class="review-queue__note">{{ t("review.queueSortNote") }}</p>
    </footer>
  </div>
</template>

<style scoped>
.review-queue {
  display: grid;
  gap: var(--space-3);
  align-content: start;
}

.review-queue__search {
  display: flex;
  align-items: center;
  gap: var(--space-2);
}

.review-queue__clear {
  flex: 0 0 auto;
  min-height: var(--control);
  padding: 0 var(--space-2);
  border: 1px solid var(--line);
  border-radius: var(--radius-1);
  background: transparent;
  color: var(--info);
  font-size: var(--text-2xs);
  cursor: pointer;
}

.review-queue__loading {
  color: var(--text-muted);
  font-size: var(--text-sm);
}

.review-queue__link {
  color: var(--info);
  font-size: var(--text-sm);
}

.review-queue__list {
  display: grid;
  margin: 0;
  padding: 0;
  border-top: 1px solid var(--line);
  list-style: none;
}

.review-queue__list--reveal :deep(.series-row-item) {
  animation: review-row-reveal 320ms ease-out both;
}

@keyframes review-row-reveal {
  from {
    transform: translateY(8px);
  }

  to {
    transform: translateY(0);
  }
}

.review-queue__footer {
  display: grid;
  gap: var(--space-2);
  padding-top: var(--space-2);
  border-top: 1px solid var(--line);
}

.review-queue__total,
.review-queue__page-label,
.review-queue__note {
  color: var(--text-muted);
  font-size: var(--text-2xs);
}

.review-queue__pager {
  display: flex;
  align-items: center;
  gap: var(--space-2);
}

.review-queue__page {
  min-height: var(--control);
  padding: 0 var(--space-2);
  border: 1px solid var(--line);
  border-radius: var(--radius-1);
  background: var(--surface-1);
  color: var(--text);
  font-size: var(--text-xs);
  cursor: pointer;
}

.review-queue__page:disabled {
  cursor: not-allowed;
  opacity: 0.55;
}

@media (prefers-reduced-motion: reduce) {
  .review-queue__list--reveal :deep(.series-row-item) {
    animation: none;
  }
}
</style>
