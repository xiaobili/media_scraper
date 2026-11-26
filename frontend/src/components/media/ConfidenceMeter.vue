<script setup lang="ts">
import { Lock } from "@lucide/vue";
import { computed } from "vue";
import { useI18n } from "vue-i18n";
import { confidenceLabelKey, confidenceTone } from "@/lib/labels";
import { formatConfidence } from "@/lib/format";

const props = withDefaults(
  defineProps<{
    confidence: number | null;
    locked?: boolean;
  }>(),
  { locked: false },
);

const { t } = useI18n();

const tone = computed(() => confidenceTone(props.confidence));
const label = computed(() => t(confidenceLabelKey(props.confidence)));
const value = computed(() => formatConfidence(props.confidence));
const width = computed(() =>
  props.confidence === null ? "0%" : `${Math.min(1, Math.max(0, props.confidence)) * 100}%`,
);
const ariaLabel = computed(() => `${t("review.confidence")} ${value.value} ${label.value}`);
</script>

<template>
  <span
    class="confidence"
    :data-tone="tone"
    :role="confidence !== null ? 'meter' : undefined"
    :aria-valuemin="confidence !== null ? 0 : undefined"
    :aria-valuemax="confidence !== null ? 1 : undefined"
    :aria-valuenow="confidence ?? undefined"
    :aria-label="confidence !== null ? ariaLabel : `${t('review.confidence')} ${label}`"
  >
    <span class="confidence__track" aria-hidden="true">
      <span class="confidence__fill" :style="{ width }" />
    </span>
    <span class="confidence__value">{{ value }}</span>
    <span class="confidence__label">{{ label }}</span>
    <span v-if="locked" class="confidence__lock" data-testid="confidence-lock">
      <Lock :size="12" aria-hidden="true" />
      <span class="sr-only">{{ t("review.locked") }}</span>
    </span>
  </span>
</template>

<style scoped>
.confidence {
  display: inline-flex;
  align-items: center;
  gap: var(--space-2);
  min-width: 0;
  color: var(--text-muted);
  font-size: var(--text-xs);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}

.confidence__track {
  display: block;
  width: 44px;
  height: 4px;
  background: var(--surface-3);
}

.confidence__fill {
  display: block;
  height: 100%;
  background: var(--text-faint);
}

.confidence[data-tone="success"] .confidence__fill {
  background: var(--success);
}

.confidence[data-tone="warning"] .confidence__fill {
  background: var(--warning);
}

.confidence[data-tone="danger"] .confidence__fill {
  background: var(--danger);
}

.confidence__value {
  color: var(--text);
  font-family: var(--font-mono);
}

.confidence__lock {
  display: inline-flex;
  color: var(--info);
}
</style>
