<script setup lang="ts">
import {
  DialogContent,
  DialogDescription,
  DialogOverlay,
  DialogPortal,
  DialogRoot,
  DialogTitle,
} from "reka-ui";
import { useI18n } from "vue-i18n";

withDefaults(
  defineProps<{
    open: boolean;
    title: string;
    description: string;
    placement?: "right" | "bottom" | "auto";
  }>(),
  { placement: "right" },
);

const emit = defineEmits<{
  "update:open": [value: boolean];
  close: [];
}>();

const { t } = useI18n();

function onOpenChange(value: boolean): void {
  emit("update:open", value);
  if (!value) emit("close");
}

function requestClose(): void {
  emit("update:open", false);
  emit("close");
}
</script>

<template>
  <DialogRoot :open="open" @update:open="onOpenChange">
    <DialogPortal>
      <DialogOverlay class="drawer-overlay" />
      <DialogContent class="drawer" :class="`drawer--${placement}`" aria-modal="true">
        <header class="drawer__header">
          <div class="drawer__heading">
            <DialogTitle class="drawer__title">{{ title }}</DialogTitle>
            <DialogDescription class="drawer__description">
              {{ description }}
            </DialogDescription>
          </div>
          <button
            type="button"
            class="drawer__close"
            :aria-label="t('common.close')"
            @click="requestClose"
          >
            ×
          </button>
        </header>
        <div class="drawer__body">
          <slot />
        </div>
        <footer v-if="$slots.footer" class="drawer__footer">
          <slot name="footer" />
        </footer>
      </DialogContent>
    </DialogPortal>
  </DialogRoot>
</template>

<style scoped>
.drawer-overlay {
  position: fixed;
  inset: 0;
  z-index: 30;
  background: var(--overlay);
}

.drawer {
  position: fixed;
  top: 0;
  right: 0;
  bottom: 0;
  z-index: 31;
  display: flex;
  width: min(480px, 100vw);
  flex-direction: column;
  border-left: 1px solid var(--line-strong);
  background: var(--surface-2);
  color: var(--text);
}

.drawer--bottom {
  top: auto;
  left: 0;
  right: 0;
  bottom: 0;
  width: 100%;
  max-height: 80vh;
  border-top: 1px solid var(--line-strong);
  border-left: 0;
}

@media (max-width: 959px) {
  .drawer--auto {
    top: auto;
    left: 0;
    right: 0;
    bottom: 0;
    width: 100%;
    max-height: 80vh;
    border-top: 1px solid var(--line-strong);
    border-left: 0;
  }
}

.drawer__header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--space-4);
  padding: var(--space-4) var(--space-5);
  border-bottom: 1px solid var(--line);
}

.drawer__heading {
  display: grid;
  gap: var(--space-1);
}

.drawer__title {
  font-family: var(--font-display);
  font-size: var(--text-lg);
  font-weight: var(--weight-semibold);
  letter-spacing: var(--tracking-display);
}

.drawer__description {
  color: var(--text-muted);
  font-size: var(--text-sm);
}

.drawer__close {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: var(--control);
  height: var(--control);
  border: 1px solid var(--line);
  border-radius: var(--radius-1);
  background: transparent;
  color: var(--text-muted);
  font-size: var(--text-md);
  cursor: pointer;
}

.drawer__close:hover {
  background: var(--surface-1);
  color: var(--text);
}

.drawer__body {
  flex: 1;
  overflow-y: auto;
  padding: var(--space-5);
}

.drawer__footer {
  display: flex;
  justify-content: flex-end;
  gap: var(--space-3);
  padding: var(--space-4) var(--space-5);
  border-top: 1px solid var(--line);
}
</style>
