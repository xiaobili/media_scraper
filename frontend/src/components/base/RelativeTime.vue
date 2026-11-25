<script setup lang="ts">
import { computed } from "vue";
import { useI18n } from "vue-i18n";
import { formatDateTime, relativeTime } from "@/lib/format";

const props = defineProps<{ ms: number | null }>();
const { t } = useI18n();

const text = computed(() => {
  const value = relativeTime(props.ms);
  return value.key === "relative.date" ? formatDateTime(value.ms) : t(value.key, value);
});
</script>

<template>
  <time class="relative-time" :datetime="ms ? new Date(ms).toISOString() : undefined">
    {{ text }}
  </time>
</template>
