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
  <div class="review-state-filter" role="group" :aria-label="t('review.queue')">
    <button
      v-for="state in REVIEW_STATES"
      :key="state"
      type="button"
      class="review-state-filter__button"
      :class="{ 'is-active': modelValue === state }"
      :aria-pressed="modelValue === state"
      :data-testid="`review-state-${state}`"
      @click="emit('update:modelValue', state)"
    >
      <span>{{ t(seriesStateLabelKey(state)) }}</span>
      <span class="review-state-filter__count">{{ counts[state] ?? "—" }}</span>
    </button>
  </div>
</template>

<style scoped>
.review-state-filter {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-1);
}

.review-state-filter__button {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: var(--space-1);
  flex: 0 0 auto;
  min-height: var(--control);
  padding: 0 var(--space-2);
  border: 1px solid var(--line);
  border-radius: var(--radius-1);
  background: var(--surface-1);
  color: var(--text-muted);
  font-size: var(--text-xs);
  text-align: left;
  cursor: pointer;
}

.review-state-filter__button:hover {
  background: var(--surface-2);
  color: var(--text);
}

.review-state-filter__button.is-active {
  border-color: var(--accent);
  background: var(--accent);
  color: var(--accent-ink);
}

.review-state-filter__count {
  font-family: var(--font-mono);
  font-size: var(--text-2xs);
  font-variant-numeric: tabular-nums;
}
</style>
