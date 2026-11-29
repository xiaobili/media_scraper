<script setup lang="ts">
import { computed } from "vue";
import { useI18n } from "vue-i18n";

interface Capabilities {
  can_list: boolean;
  can_write: boolean;
  can_upload: boolean;
  driver: string;
  checked_at_ms: number | null;
  reason: string | null;
}

const props = defineProps<{ capabilities: Capabilities }>();
const { t } = useI18n();

const items = computed(() => [
  { key: "list", label: t("source.canList"), enabled: props.capabilities.can_list },
  { key: "write", label: t("source.canWrite"), enabled: props.capabilities.can_write },
  { key: "upload", label: t("source.canUpload"), enabled: props.capabilities.can_upload },
]);
</script>

<template>
  <div class="capability-chips flex flex-wrap items-center gap-1">
    <span
      v-for="item in items"
      :key="item.key"
      class="badge badge-sm"
      :class="item.enabled ? 'badge-outline' : 'badge-ghost line-through'"
      :aria-disabled="item.enabled ? undefined : 'true'"
    >
      {{ item.label }}
    </span>
    <code class="font-mono text-2xs text-faint">{{ capabilities.driver }}</code>
  </div>
</template>
