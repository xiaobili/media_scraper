<script setup lang="ts">
import { useI18n } from "vue-i18n";
import StatusBadge from "@/components/base/StatusBadge.vue";
import type { SeriesState } from "@/domain/series";
import { seriesStateLabelKey, toneForSeriesState } from "@/lib/labels";

defineProps<{ state: SeriesState }>();

const { t } = useI18n();
</script>

<template>
  <StatusBadge :tone="toneForSeriesState(state)" :label="t(seriesStateLabelKey(state))" />
</template>
