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
    selectedIds?: number[];
    selectionDisabled?: boolean;
  }>(),
  {
    unscanned: false,
    libraryId: 0,
    selectedIds: () => [],
    selectionDisabled: false,
  },
);

type ReviewQueueChange = { state?: SeriesState; q?: string; page?: number };

const emit = defineEmits<{
  select: [id: number];
  change: [patch: ReviewQueueChange];
  toggleSelection: [id: number];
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

function focusSearch(): void {
  searchInput.value?.focus();
}

defineExpose({ focusSearch });
</script>

<template>
  <div class="review-queue grid gap-3" data-testid="review-queue">
    <ReviewStateFilter
      :model-value="filters.state"
      :counts="counts"
      @update:model-value="emit('change', { state: $event })"
    />

    <div class="flex items-center gap-2">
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
        class="btn btn-ghost btn-xs"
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

    <p v-else-if="loading" class="text-sm text-muted">{{ t("common.loading") }}</p>

    <EmptyState
      v-else-if="unscanned"
      :title="t('review.emptyLibraryTitle')"
      :description="t('review.emptyLibraryBody')"
    >
      <RouterLink
        v-if="libraryId > 0"
        class="text-sm text-info"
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
        class="btn btn-ghost btn-xs"
        data-testid="review-clear-search"
        @click="search = ''"
      >
        {{ t("review.clearSearch") }}
      </button>
    </EmptyState>

    <div v-else class="overflow-x-auto">
      <table class="data-table data-table--cards table table-sm">
        <thead>
          <tr>
            <th scope="col" class="w-8">
              <span class="sr-only">{{ t("review.columnSelect") }}</span>
            </th>
            <th scope="col" class="w-10">{{ t("review.columnIndex") }}</th>
            <th scope="col" class="w-12">{{ t("review.columnPoster") }}</th>
            <th scope="col">{{ t("review.columnSeries") }}</th>
            <th scope="col">{{ t("review.columnConfidence") }}</th>
            <th scope="col">{{ t("review.columnState") }}</th>
          </tr>
        </thead>
        <tbody :class="{ 'review-queue__reveal': revealed }">
          <SeriesRow
            v-for="(item, index) in sorted"
            :key="item.id"
            :series="item"
            :index="index + 1"
            :selected="selectedId === item.id"
            :selection-checked="selectedIds.includes(item.id)"
            :selection-disabled="selectionDisabled"
            :style="{ animationDelay: `${Math.min(index * 24, 320)}ms` }"
            @select="select"
            @toggle-selection="emit('toggleSelection', $event)"
          />
        </tbody>
      </table>
    </div>

    <footer class="grid gap-2 border-t border-line pt-2">
      <span class="text-2xs text-muted">{{ t("task.total", { total }) }}</span>
      <div class="flex items-center gap-2">
        <button
          type="button"
          class="btn btn-xs"
          data-testid="review-prev"
          :disabled="filters.page <= 1"
          @click="emit('change', { page: filters.page - 1 })"
        >
          {{ t("task.previousPage") }}
        </button>
        <span class="text-2xs text-muted">
          {{ t("task.pagination", { page: filters.page, pages }) }}
        </span>
        <button
          type="button"
          class="btn btn-xs"
          data-testid="review-next"
          :disabled="filters.page >= pages"
          @click="emit('change', { page: filters.page + 1 })"
        >
          {{ t("task.nextPage") }}
        </button>
      </div>
      <p class="text-2xs text-muted">{{ t("review.queueSortNote") }}</p>
    </footer>
  </div>
</template>
