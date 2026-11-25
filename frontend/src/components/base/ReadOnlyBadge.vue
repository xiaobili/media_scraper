<script setup lang="ts">
import { computed } from "vue";
import { useI18n } from "vue-i18n";
import StatusBadge from "./StatusBadge.vue";

const props = defineProps<{
  writable: boolean;
  reason?: string | null;
}>();

const { t } = useI18n();

const label = computed(() => (props.writable ? t("common.writable") : t("common.readOnly")));
const title = computed(() => (props.writable ? undefined : (props.reason ?? undefined)));
</script>

<template>
  <StatusBadge :tone="writable ? 'success' : 'warning'" :label="label" :title="title" />
</template>
