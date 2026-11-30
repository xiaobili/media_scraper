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
import { LIBRARY_PAGE_SIZES, type LibrarySeriesFilters } from "@/lib/library-series-filters";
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

const pageCount = computed(() => Math.max(1, Math.ceil(props.total / props.filters.page_size)));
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
    page_size: Number(
      (event.target as HTMLSelectElement).value,
    ) as LibrarySeriesFilters["page_size"],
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
  <div class="grid gap-3" data-testid="series-table">
    <div class="flex flex-wrap items-end gap-3">
      <label class="grid gap-1">
        <span class="text-xs text-muted">{{ t("common.status") }}</span>
        <select
          class="select select-sm max-sm:min-h-11"
          data-testid="series-state"
          :value="filters.state"
          @change="onStateChange"
        >
          <option v-for="option in stateOptions" :key="option.value" :value="option.value">
            {{ option.label }}
          </option>
        </select>
      </label>

      <div class="grid min-w-[200px] flex-1 gap-1">
        <AppInput
          v-model="search"
          data-testid="series-search"
          :aria-label="t('library.series.searchPlaceholder')"
          :placeholder="t('library.series.searchPlaceholder')"
        />
      </div>

      <label class="grid gap-1">
        <span class="text-xs text-muted">{{ t("library.series.pageSize") }}</span>
        <select
          class="select select-sm max-sm:min-h-11"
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

    <p v-else-if="loading" class="text-sm text-muted">{{ t("library.series.loading") }}</p>

    <EmptyState
      v-else-if="series.length === 0"
      :title="t('library.series.emptyTitle')"
      :description="t('library.series.emptyBody')"
    >
      <button
        v-if="hasFilters"
        type="button"
        class="btn btn-sm max-sm:min-h-11"
        data-testid="series-clear-filters"
        @click="clearFilters"
      >
        {{ t("review.clearSearch") }}
      </button>
    </EmptyState>

    <template v-else>
      <div class="overflow-x-auto">
        <table
          class="table table-sm w-full data-table--cards [&_th]:whitespace-nowrap [&_th]:text-xs [&_th]:font-medium [&_th]:text-muted"
        >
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
              class="cursor-pointer hover:bg-base-300"
              :data-testid="`series-table-row-${item.id}`"
              tabindex="0"
              @click="emit('select', item.id)"
              @keydown.enter="emit('select', item.id)"
            >
              <td :data-label="t('library.series.columns.poster')">
                <PosterFrame
                  class="w-10"
                  :src="item.poster_url"
                  :alt="titleOf(item)"
                  :fallback="t('mediaType.' + item.media_type).slice(0, 1)"
                  ratio="poster"
                />
              </td>
              <td :data-label="t('library.series.columns.title')">
                <span class="font-medium">{{ titleOf(item) }}</span>
                <span v-if="item.parsed_year" class="ml-2 font-mono text-2xs text-muted">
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
              <td
                :data-label="t('library.series.columns.seasons')"
                class="whitespace-nowrap font-mono tabular-nums"
              >
                {{ seasonCount(item) }}
              </td>
              <td :data-label="t('library.series.columns.lastScraped')">
                <RelativeTime :ms="item.last_scraped_at_ms" />
              </td>
              <td :data-label="t('library.series.columns.actions')">
                <button
                  type="button"
                  class="btn btn-xs max-sm:min-h-11"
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

      <div class="flex flex-wrap items-center justify-between gap-2">
        <button
          type="button"
          class="btn btn-sm max-sm:min-h-11"
          data-testid="series-prev"
          :disabled="filters.page <= 1"
          @click="emit('change', { page: filters.page - 1 })"
        >
          {{ t("library.series.previous") }}
        </button>
        <span class="text-xs text-muted">
          {{ t("library.series.pagination", { page: filters.page, pages: pageCount }) }}
          · {{ t("library.series.total", { total: formatCount(total) }) }}
        </span>
        <button
          type="button"
          class="btn btn-sm max-sm:min-h-11"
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
