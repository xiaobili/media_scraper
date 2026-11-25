<script setup lang="ts">
import { useI18n } from "vue-i18n";

const { t } = useI18n();
</script>

<template>
  <button
    type="button"
    class="activity-pill"
    data-testid="activity-pill"
    :aria-label="t('activity.idle')"
  >
    <span class="activity-pill__dot" aria-hidden="true" />
    {{ t("activity.idle") }}
  </button>
</template>

<style scoped>
.activity-pill {
  display: inline-flex;
  align-items: center;
  gap: var(--space-2);
  min-height: var(--control);
  padding: 0 var(--space-3);
  border: 1px solid var(--line);
  border-radius: var(--radius-2);
  background: var(--surface-2);
  color: var(--text-muted);
  font-size: var(--text-xs);
  cursor: pointer;
}

.activity-pill:hover {
  color: var(--text);
}

.activity-pill__dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--text-faint);
}
</style>
