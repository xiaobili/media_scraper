<script setup lang="ts">
import { useI18n } from "vue-i18n";
import { useToastStore } from "@/stores/toast";

const toast = useToastStore();
const { t } = useI18n();
</script>

<template>
  <div class="toast-host" aria-live="polite">
    <div
      v-for="item in toast.toasts"
      :key="item.id"
      class="toast"
      :class="`toast--${item.tone}`"
      :role="item.tone === 'error' ? 'alert' : 'status'"
    >
      <span class="toast__message">{{ item.message }}</span>
      <button
        type="button"
        class="toast__close"
        :aria-label="t('common.close')"
        @click="toast.dismiss(item.id)"
      >
        ×
      </button>
    </div>
  </div>
</template>

<style scoped>
.toast-host {
  position: fixed;
  right: var(--space-4);
  bottom: calc(var(--space-4) + env(safe-area-inset-bottom));
  z-index: 50;
  display: grid;
  width: min(360px, calc(100vw - 32px));
  gap: var(--space-2);
  pointer-events: none;
}

.toast {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--space-3);
  padding: var(--space-3) var(--space-4);
  border: 1px solid var(--line-strong);
  border-left-width: 3px;
  background: var(--surface-2);
  font-size: var(--text-sm);
  pointer-events: auto;
}

.toast--success {
  border-left-color: var(--success);
}

.toast--info {
  border-left-color: var(--info);
}

.toast--error {
  border-left-color: var(--danger);
}

.toast__close {
  border: 0;
  background: transparent;
  color: var(--text-muted);
  cursor: pointer;
}
</style>
