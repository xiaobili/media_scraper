<script setup lang="ts">
import { Lock } from "@lucide/vue";
import { computed } from "vue";
import { useI18n } from "vue-i18n";
import { confidenceLabelKey, confidenceTone, type Tone } from "@/lib/labels";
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

const fillClass: Record<Tone, string> = {
  success: "bg-success",
  info: "bg-info",
  warning: "bg-warning",
  danger: "bg-error",
  muted: "bg-faint",
};
</script>

<template>
  <span
    class="confidence inline-flex min-w-0 items-center gap-2 whitespace-nowrap text-xs tabular-nums text-muted"
    :data-tone="tone"
    :role="confidence !== null ? 'meter' : undefined"
    :aria-valuemin="confidence !== null ? 0 : undefined"
    :aria-valuemax="confidence !== null ? 1 : undefined"
    :aria-valuenow="confidence ?? undefined"
    :aria-label="confidence !== null ? ariaLabel : `${t('review.confidence')} ${label}`"
  >
    <span class="block h-1 w-11 bg-surface-3" aria-hidden="true">
      <span class="block h-full" :class="fillClass[tone]" :style="{ width }" />
    </span>
    <span class="font-mono text-base-content">{{ value }}</span>
    <span>{{ label }}</span>
    <span v-if="locked" class="inline-flex text-info" data-testid="confidence-lock">
      <Lock :size="12" aria-hidden="true" />
      <span class="sr-only">{{ t("review.locked") }}</span>
    </span>
  </span>
</template>
