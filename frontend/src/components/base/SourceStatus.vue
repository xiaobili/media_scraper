<script setup lang="ts">
import { computed } from "vue";
import { useI18n } from "vue-i18n";
import type { Source } from "@/domain/source";
import { sourceStatus } from "@/domain/source-status";
import type { Tone } from "@/lib/labels";
import StatusBadge from "./StatusBadge.vue";

const props = defineProps<{ source: Source }>();
const { t } = useI18n();

const result = computed(() => sourceStatus(props.source));
const label = computed(() => t(result.value.labelKey));
const detail = computed(() => {
  if (result.value.detail) return result.value.detail;
  if (result.value.state === "readOnly") return t("source.status.noPreflight");
  return undefined;
});
const tone = computed<Tone>(() => {
  switch (result.value.state) {
    case "writable":
      return "success";
    case "error":
      return "danger";
    case "untested":
      return "muted";
    case "readOnly":
      return "warning";
    default:
      return "muted";
  }
});
</script>

<template>
  <span class="source-status inline-flex flex-wrap items-center gap-2">
    <StatusBadge :tone="tone" :label="label" :title="detail" />
    <span v-if="detail" class="text-2xs text-faint">{{ detail }}</span>
  </span>
</template>

