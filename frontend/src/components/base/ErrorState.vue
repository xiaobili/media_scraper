<script setup lang="ts">
import { useI18n } from "vue-i18n";

defineProps<{
  code?: number | undefined;
  title: string;
  message: string;
  retryable?: boolean;
}>();

const emit = defineEmits<{ retry: [] }>();
const { t } = useI18n();
</script>

<template>
  <div class="error-state" role="alert">
    <code v-if="code !== undefined" class="error-state__code">{{ code }}</code>
    <h2 class="error-state__title">{{ title }}</h2>
    <p class="error-state__message">{{ message }}</p>
    <button v-if="retryable" type="button" class="error-state__retry" @click="emit('retry')">
      {{ t("common.retry") }}
    </button>
  </div>
</template>

<style scoped>
.error-state {
  display: grid;
  justify-items: start;
  gap: var(--space-3);
  padding: var(--space-6);
  border: 1px solid var(--danger);
  background: var(--surface-1);
}

.error-state__code {
  color: var(--danger);
  font-family: var(--font-mono);
  font-size: var(--text-xs);
}

.error-state__title {
  font-size: var(--text-lg);
  font-weight: var(--weight-semibold);
}

.error-state__message {
  max-width: 52ch;
  color: var(--text-muted);
  font-size: var(--text-sm);
}

.error-state__retry {
  min-height: var(--control);
  padding: 0 var(--space-4);
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-1);
  background: var(--surface-2);
  color: var(--text);
  cursor: pointer;
}
</style>
