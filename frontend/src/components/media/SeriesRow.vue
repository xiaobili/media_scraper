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

const props = withDefaults(
  defineProps<{
    series: Series;
    index: number;
    selected: boolean;
    selectionChecked?: boolean;
    selectionDisabled?: boolean;
  }>(),
  { selectionChecked: false, selectionDisabled: false },
);

const emit = defineEmits<{
  select: [id: number];
  toggleSelection: [id: number];
}>();

const { t } = useI18n();

const title = computed(() => seriesDisplayTitle(props.series));
const mediaTypeLabel = computed(() => t(mediaTypeLabelKey(props.series.media_type)));
const fallback = computed(() => mediaTypeLabel.value.slice(0, 1));
const displayIndex = computed(() => String(props.index).padStart(2, "0"));
const displayPath = computed(() => middleTruncate(props.series.folder_path, 44));
</script>

<template>
  <tr
    class="series-row cursor-pointer border-b border-line transition-colors hover:bg-base-300"
    :class="{ 'is-selected': selected, 'bg-base-300 ring-1 ring-primary': selected }"
    :data-testid="`series-row-${series.id}`"
    tabindex="0"
    :aria-current="selected ? 'true' : undefined"
    @click="emit('select', series.id)"
    @keydown.enter.prevent="emit('select', series.id)"
    @keydown.space.prevent="emit('select', series.id)"
  >
    <td class="w-8 px-2 py-2 align-middle" :data-label="t('review.columnSelect')">
      <input
        type="checkbox"
        class="checkbox checkbox-xs"
        :data-testid="`series-select-${series.id}`"
        :checked="selectionChecked"
        :disabled="selectionDisabled || !series.provider || !series.provider_subject_id"
        :title="
          selectionDisabled
            ? t('review.batchRunning')
            : !series.provider || !series.provider_subject_id
              ? t('review.batchUnmatched')
              : undefined
        "
        :aria-label="`${t('review.selectionCheckbox')} ${title}`"
        @click.stop
        @change="emit('toggleSelection', series.id)"
      />
    </td>
    <td
      class="w-10 px-1 py-2 align-middle font-mono text-2xs text-faint"
      :data-label="t('review.columnIndex')"
      aria-hidden="true"
    >
      {{ displayIndex }}
    </td>
    <td class="w-12 px-1 py-2 align-middle" :data-label="t('review.columnPoster')">
      <div class="w-10">
        <PosterFrame :src="series.poster_url" :alt="title" :fallback="fallback" ratio="poster" />
      </div>
    </td>
    <td class="min-w-0 px-2 py-2 align-middle" :data-label="t('review.columnSeries')">
      <div class="truncate text-sm font-medium">
        {{ title }}
        <span v-if="series.parsed_year" class="font-mono text-2xs text-muted">
          {{ series.parsed_year }}
        </span>
      </div>
      <code class="block truncate font-mono text-2xs text-faint" :title="series.folder_path">
        {{ displayPath }}
      </code>
    </td>
    <td class="px-2 py-2 align-middle" :data-label="t('review.columnConfidence')">
      <ConfidenceMeter :confidence="series.confidence" :locked="series.locked" />
    </td>
    <td class="px-2 py-2 align-middle" :data-label="t('review.columnState')">
      <MatchStatePill :state="series.match_state" />
    </td>
  </tr>
</template>
