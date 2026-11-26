<script setup lang="ts">
import { computed } from "vue";
import { useI18n } from "vue-i18n";
import PosterFrame from "./PosterFrame.vue";
import ConfidenceMeter from "./ConfidenceMeter.vue";
import MatchStatePill from "./MatchStatePill.vue";
import type { Series } from "@/domain/series";
import { mediaTypeLabelKey } from "@/lib/labels";
import { middleTruncate } from "@/lib/format";
import { seriesDisplayTitle } from "@/lib/review";

const props = defineProps<{
  series: Series;
  index: number;
  selected: boolean;
}>();

const emit = defineEmits<{ select: [id: number] }>();

const { t } = useI18n();

const title = computed(() => seriesDisplayTitle(props.series));
const mediaTypeLabel = computed(() => t(mediaTypeLabelKey(props.series.media_type)));
const fallback = computed(() => mediaTypeLabel.value.slice(0, 1));
const displayIndex = computed(() => String(props.index).padStart(2, "0"));
const displayPath = computed(() => middleTruncate(props.series.folder_path, 44));
</script>

<template>
  <li class="series-row-item">
    <button
      type="button"
      class="series-row"
      :class="{ 'is-selected': selected }"
      :data-testid="`series-row-${series.id}`"
      :tabindex="selected ? 0 : -1"
      :aria-current="selected ? 'true' : undefined"
      @click="emit('select', series.id)"
    >
      <span class="series-row__index" aria-hidden="true">{{ displayIndex }}</span>
      <PosterFrame
        :src="series.poster_url"
        :alt="title"
        :fallback="fallback"
        ratio="poster"
      />
      <span class="series-row__main">
        <span class="series-row__title">
          {{ title }}
          <span v-if="series.parsed_year" class="series-row__year">{{ series.parsed_year }}</span>
        </span>
        <code class="series-row__path" :title="series.folder_path">{{ displayPath }}</code>
        <span class="series-row__meta">
          <ConfidenceMeter :confidence="series.confidence" :locked="series.locked" />
          <MatchStatePill :state="series.match_state" />
        </span>
      </span>
    </button>
  </li>
</template>

<style scoped>
.series-row-item {
  margin: 0;
  padding: 0;
  list-style: none;
}

.series-row {
  display: grid;
  grid-template-columns: 24px 40px minmax(0, 1fr);
  gap: var(--space-2);
  width: 100%;
  padding: var(--space-2);
  border: 1px solid transparent;
  border-left: 2px solid transparent;
  background: transparent;
  color: var(--text);
  text-align: left;
  cursor: pointer;
}

.series-row:hover {
  background: var(--surface-2);
}

.series-row.is-selected {
  border-color: var(--accent);
  border-left-width: 2px;
  background: var(--surface-2);
}

.series-row :deep(.poster-frame) {
  width: 40px;
}

.series-row__index {
  color: var(--text-faint);
  font-family: var(--font-mono);
  font-size: var(--text-2xs);
}

.series-row__main {
  display: grid;
  min-width: 0;
  gap: 2px;
}

.series-row__title {
  overflow: hidden;
  font-size: var(--text-sm);
  font-weight: var(--weight-medium);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.series-row__year {
  color: var(--text-muted);
  font-family: var(--font-mono);
  font-size: var(--text-2xs);
}

.series-row__path {
  overflow: hidden;
  color: var(--text-faint);
  font-family: var(--font-mono);
  font-size: var(--text-2xs);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.series-row__meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2);
}
</style>
