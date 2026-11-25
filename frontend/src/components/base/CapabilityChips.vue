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
  <div class="capability-chips">
    <span
      v-for="item in items"
      :key="item.key"
      class="capability-chip"
      :class="{ 'capability-chip--off': !item.enabled }"
      :aria-disabled="item.enabled ? undefined : 'true'"
    >
      {{ item.label }}
    </span>
    <code class="capability-chips__driver">{{ capabilities.driver }}</code>
  </div>
</template>

<style scoped>
.capability-chips {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-1);
}

.capability-chip {
  padding: 1px var(--space-2);
  border: 1px solid var(--line);
  border-radius: var(--radius-1);
  color: var(--text-muted);
  font-size: var(--text-2xs);
}

.capability-chip--off {
  color: var(--text-faint);
  text-decoration: line-through;
}

.capability-chips__driver {
  color: var(--text-faint);
  font-family: var(--font-mono);
  font-size: var(--text-2xs);
}
</style>
