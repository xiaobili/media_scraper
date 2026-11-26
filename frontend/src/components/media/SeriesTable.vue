<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from "vue";
import { useI18n } from "vue-i18n";
import type { AppError } from "@/api/normalize";
import AppInput from "@/components/base/AppInput.vue";
import EmptyState from "@/components/base/EmptyState.vue";
import ErrorState from "@/components/base/ErrorState.vue";
import ConfidenceMeter from "@/components/media/ConfidenceMeter.vue";
import MatchStatePill from "@/components/media/MatchStatePill.vue";
import PosterFrame from "@/components/media/PosterFrame.vue";
import type { Series, SeriesState } from "@/domain/series";
import { formatCount } from "@/lib/format";
import {
  LIBRARY_PAGE_SIZES,
  type LibrarySeriesFilters,
} from "@/lib/library-series-filters";
import { providerLabelKey, seriesStateLabelKey } from "@/lib/labels";
import { seriesDisplayTitle } from "@/lib/review";
import RelativeTime from "@/components/base/RelativeTime.vue";

const props = defineProps<{
  series: Series[];
  loading: boolean;
  error: AppError | null;
  filters: LibrarySeriesFilters;
  total: number;
}>();

const emit = defineEmits<{
  select: [id: number];
  change: [patch: Partial<LibrarySeriesFilters>];
  review: [id: number];
}>();

const { t } = useI18n();

const search = ref(props.filters.q);
const stateOptions = computed(() => [
  { value: "all", label: t("library.series.filterAll") },
  ...(["unmatched", "low_confidence", "matched", "locked", "ignored"] as SeriesState[]).map(
    (state) => ({ value: state, label: t(seriesStateLabelKey(state)) }),
  ),
]);

const pageCount = computed(() =>
  Math.max(1, Math.ceil(props.total / props.filters.page_size)),
);
const hasFilters = computed(() => props.filters.q !== "" || props.filters.state !== "all");

let searchTimer: ReturnType<typeof setTimeout> | null = null;

watch(search, (value) => {
  if (searchTimer !== null) clearTimeout(searchTimer);
  searchTimer = setTimeout(() => {
    searchTimer = null;
    const trimmed = value.trim();
    if (trimmed === props.filters.q) return;
    emit("change", { q: trimmed, page: 1 });
  }, 300);
});

watch(
  () => props.filters.q,
  (value) => {
    if (value !== search.value.trim()) search.value = value;
  },
);

onBeforeUnmount(() => {
  if (searchTimer !== null) clearTimeout(searchTimer);
});

function onStateChange(event: Event): void {
  emit("change", {
    state: (event.target as HTMLSelectElement).value as LibrarySeriesFilters["state"],
    page: 1,
  });
}

function onPageSizeChange(event: Event): void {
  emit("change", {
    page_size: Number((event.target as HTMLSelectElement).value) as LibrarySeriesFilters["page_size"],
    page: 1,
  });
}

function clearFilters(): void {
  search.value = "";
  emit("change", { state: "all", q: "", page: 1 });
}

function review(id: number): void {
  emit("review", id);
}

function providerName(item: Series): string {
  return item.provider ? t(providerLabelKey(item.provider)) : "—";
}

function seasonCount(item: Series): string {
  if (item.total_seasons === null && item.total_episodes === null) return "—";
  const seasons = item.total_seasons === null ? "—" : formatCount(item.total_seasons);
  const episodes = item.total_episodes === null ? "—" : formatCount(item.total_episodes);
  return `${seasons} / ${episodes}`;
}

function titleOf(item: Series): string {
  return seriesDisplayTitle(item);
}
</script>

<template>
  <div class="series-table" data-testid="series-table">
    <div class="series-table__filters">
      <label class="series-table__field">
        <span class="series-table__label">{{ t("common.status") }}</span>
        <select
          class="series-table__select"
          data-testid="series-state"
          :value="filters.state"
          @change="onStateChange"
        >
          <option v-for="option in stateOptions" :key="option.value" :value="option.value">
            {{ option.label }}
          </option>
        </select>
      </label>

      <div class="series-table__field series-table__field--grow">
        <AppInput
          v-model="search"
          data-testid="series-search"
          :aria-label="t('library.series.searchPlaceholder')"
          :placeholder="t('library.series.searchPlaceholder')"
        />
      </div>

      <label class="series-table__field">
        <span class="series-table__label">{{ t("library.series.pageSize") }}</span>
        <select
          class="series-table__select"
          data-testid="series-page-size"
          :value="String(filters.page_size)"
          @change="onPageSizeChange"
        >
          <option v-for="size in LIBRARY_PAGE_SIZES" :key="size" :value="String(size)">
            {{ size }}
          </option>
        </select>
      </label>
    </div>

    <ErrorState
      v-if="error"
      :code="error.code"
      :title="t('library.tabs.series')"
      :message="error.message"
    />

    <p v-else-if="loading" class="series-table__state">{{ t("library.series.loading") }}</p>

    <EmptyState
      v-else-if="series.length === 0"
      :title="t('library.series.emptyTitle')"
      :description="t('library.series.emptyBody')"
    >
      <button
        v-if="hasFilters"
        type="button"
        class="series-table__clear"
        data-testid="series-clear-filters"
        @click="clearFilters"
      >
        {{ t("review.clearSearch") }}
      </button>
    </EmptyState>

    <template v-else>
      <div class="series-table__wrap">
        <table class="series-table__table">
          <thead>
            <tr>
              <th scope="col">{{ t("library.series.columns.poster") }}</th>
              <th scope="col">{{ t("library.series.columns.title") }}</th>
              <th scope="col">{{ t("library.series.columns.state") }}</th>
              <th scope="col">{{ t("library.series.columns.confidence") }}</th>
              <th scope="col">{{ t("library.series.columns.provider") }}</th>
              <th scope="col">{{ t("library.series.columns.seasons") }}</th>
              <th scope="col">{{ t("library.series.columns.lastScraped") }}</th>
              <th scope="col">{{ t("library.series.columns.actions") }}</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="item in series"
              :key="item.id"
              class="series-table__row"
              :data-testid="`series-table-row-${item.id}`"
              tabindex="0"
              @click="emit('select', item.id)"
              @keydown.enter="emit('select', item.id)"
            >
              <td :data-label="t('library.series.columns.poster')">
                <PosterFrame
                  :src="item.poster_url"
                  :alt="titleOf(item)"
                  :fallback="t('mediaType.' + item.media_type).slice(0, 1)"
                  ratio="poster"
                />
              </td>
              <td :data-label="t('library.series.columns.title')">
                <span class="series-table__title">{{ titleOf(item) }}</span>
                <span v-if="item.parsed_year" class="series-table__year">
                  {{ item.parsed_year }}
                </span>
              </td>
              <td :data-label="t('library.series.columns.state')">
                <MatchStatePill :state="item.match_state" />
              </td>
              <td :data-label="t('library.series.columns.confidence')">
                <ConfidenceMeter :confidence="item.confidence" :locked="item.locked" />
              </td>
              <td :data-label="t('library.series.columns.provider')">
                {{ providerName(item) }}
              </td>
              <td :data-label="t('library.series.columns.seasons')" class="series-table__number">
                {{ seasonCount(item) }}
              </td>
              <td :data-label="t('library.series.columns.lastScraped')">
                <RelativeTime :ms="item.last_scraped_at_ms" />
              </td>
              <td :data-label="t('library.series.columns.actions')">
                <button
                  type="button"
                  class="series-table__review"
                  :data-testid="`series-review-${item.id}`"
                  @click.stop="review(item.id)"
                >
                  {{ t("library.series.review") }}
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <div class="series-table__pagination">
        <button
          type="button"
          class="series-table__page"
          data-testid="series-prev"
          :disabled="filters.page <= 1"
          @click="emit('change', { page: filters.page - 1 })"
        >
          {{ t("library.series.previous") }}
        </button>
        <span class="series-table__count">
          {{ t("library.series.pagination", { page: filters.page, pages: pageCount }) }}
          · {{ t("library.series.total", { total: formatCount(total) }) }}
        </span>
        <button
          type="button"
          class="series-table__page"
          data-testid="series-next"
          :disabled="filters.page >= pageCount"
          @click="emit('change', { page: filters.page + 1 })"
        >
          {{ t("library.series.next") }}
        </button>
      </div>
    </template>
  </div>
</template>

<style scoped>
.series-table {
  display: grid;
  gap: var(--space-3);
}

.series-table__filters {
  display: flex;
  flex-wrap: wrap;
  align-items: end;
  gap: var(--space-3);
}

.series-table__field {
  display: grid;
  gap: var(--space-1);
}

.series-table__field--grow {
  flex: 1;
  min-width: 200px;
}

.series-table__label {
  color: var(--text-muted);
  font-size: var(--text-xs);
}

.series-table__select {
  height: var(--control);
  padding: 0 var(--space-2);
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-1);
  background: var(--surface-1);
  color: var(--text);
}

.series-table__state {
  color: var(--text-muted);
  font-size: var(--text-sm);
}

.series-table__clear {
  min-height: var(--control);
  padding: 0 var(--space-3);
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-1);
  background: var(--surface-2);
  color: var(--text);
  cursor: pointer;
}

.series-table__wrap {
  overflow-x: auto;
}

.series-table__table {
  width: 100%;
  border-collapse: collapse;
  font-size: var(--text-sm);
}

.series-table__table th,
.series-table__table td {
  padding: var(--space-2) var(--space-3);
  border-bottom: 1px solid var(--line);
  text-align: left;
  vertical-align: middle;
}

.series-table__table th {
  color: var(--text-muted);
  font-size: var(--text-xs);
  font-weight: var(--weight-medium);
  white-space: nowrap;
}

.series-table__row {
  cursor: pointer;
}

.series-table__row:hover {
  background: var(--surface-2);
}

.series-table__row:focus-visible {
  outline: 2px solid var(--focus);
  outline-offset: -2px;
}

.series-table__row :deep(.poster-frame) {
  width: 40px;
}

.series-table__title {
  font-weight: var(--weight-medium);
}

.series-table__year {
  margin-left: var(--space-2);
  color: var(--text-muted);
  font-family: var(--font-mono);
  font-size: var(--text-2xs);
}

.series-table__number {
  font-family: var(--font-mono);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}

.series-table__review {
  min-height: var(--control);
  padding: 0 var(--space-2);
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-1);
  background: var(--surface-2);
  color: var(--text);
  font-size: var(--text-xs);
  cursor: pointer;
}

.series-table__pagination {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-2);
}

.series-table__page {
  min-height: var(--control);
  padding: 0 var(--space-3);
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-1);
  background: var(--surface-2);
  color: var(--text);
  cursor: pointer;
}

.series-table__page:disabled {
  cursor: not-allowed;
  opacity: 0.6;
}

.series-table__count {
  color: var(--text-muted);
  font-size: var(--text-xs);
}

@media (max-width: 639px) {
  .series-table__table thead {
    display: none;
  }

  .series-table__table,
  .series-table__table tbody,
  .series-table__table tr,
  .series-table__table td {
    display: block;
    width: 100%;
  }

  .series-table__row {
    display: grid;
    gap: var(--space-1);
    padding: var(--space-3) 0;
    border-bottom: 1px solid var(--line);
  }

  .series-table__table td {
    display: grid;
    grid-template-columns: 96px minmax(0, 1fr);
    gap: var(--space-2);
    min-height: 44px;
    padding: 0;
    border: 0;
    align-items: center;
  }

  .series-table__table td::before {
    content: attr(data-label);
    color: var(--text-muted);
    font-size: var(--text-xs);
  }
}
</style>
