<script setup lang="ts">
import { useI18n } from "vue-i18n";
import type { SeriesState } from "@/domain/series";
import { seriesStateLabelKey } from "@/lib/labels";
import { REVIEW_STATES } from "@/lib/review-filters";

defineProps<{
  modelValue: SeriesState;
  counts: Record<SeriesState, number | null>;
}>();

const emit = defineEmits<{ "update:modelValue": [state: SeriesState] }>();

const { t } = useI18n();
</script>

<template>
  <div
    class="review-state-filter flex flex-wrap gap-1"
    role="group"
    :aria-label="t('review.queue')"
  >
    <button
      v-for="state in REVIEW_STATES"
      :key="state"
      type="button"
      class="review-state-filter__button btn btn-sm"
      :class="{ 'is-active': modelValue === state, 'btn-primary': modelValue === state }"
      :aria-pressed="modelValue === state"
      :data-testid="`review-state-${state}`"
      @click="emit('update:modelValue', state)"
    >
      <span>{{ t(seriesStateLabelKey(state)) }}</span>
      <span class="review-state-filter__count font-mono text-2xs tabular-nums">{{
        counts[state] ?? "—"
      }}</span>
    </button>
  </div>
</template>
