<script setup lang="ts">
import { computed } from "vue";
import { useI18n } from "vue-i18n";
import {
  DialogContent,
  DialogDescription,
  DialogOverlay,
  DialogPortal,
  DialogRoot,
  DialogTitle,
} from "reka-ui";

defineProps<{ open: boolean }>();
const emit = defineEmits<{ "update:open": [value: boolean] }>();

const { t } = useI18n();

const globalRows = computed(() => [
  { keys: "⌘K / Ctrl+K", label: t("shortcuts.openPalette") },
  { keys: "/", label: t("shortcuts.focusSearch") },
  { keys: "Esc", label: t("shortcuts.close") },
  { keys: "?", label: t("shortcuts.help") },
]);

const reviewRows = computed(() => [
  { keys: "J", label: t("shortcuts.queueNext") },
  { keys: "K", label: t("shortcuts.queuePrev") },
  { keys: "Enter", label: t("shortcuts.openItem") },
  { keys: "L", label: t("shortcuts.lock") },
  { keys: "S", label: t("shortcuts.scrape") },
]);
</script>

<template>
  <DialogRoot :open="open" @update:open="emit('update:open', $event)">
    <DialogPortal>
      <DialogOverlay class="shortcuts-overlay" />
      <DialogContent
        class="shortcuts-dialog"
        data-testid="shortcuts-dialog"
        @keydown.escape="emit('update:open', false)"
      >
        <DialogTitle class="shortcuts-dialog__title">{{ t("shortcuts.title") }}</DialogTitle>
        <DialogDescription class="shortcuts-dialog__description">
          {{ t("shortcuts.description") }}
        </DialogDescription>

        <section class="shortcuts-dialog__section">
          <h3 class="shortcuts-dialog__group">{{ t("shortcuts.group.global") }}</h3>
          <table class="shortcuts-dialog__table">
            <tbody>
              <tr v-for="row in globalRows" :key="row.keys">
                <th scope="row">
                  <kbd>{{ row.keys }}</kbd>
                </th>
                <td>{{ row.label }}</td>
              </tr>
            </tbody>
          </table>
        </section>

        <section class="shortcuts-dialog__section">
          <h3 class="shortcuts-dialog__group">{{ t("shortcuts.group.review") }}</h3>
          <table class="shortcuts-dialog__table">
            <tbody>
              <tr v-for="row in reviewRows" :key="row.keys">
                <th scope="row">
                  <kbd>{{ row.keys }}</kbd>
                </th>
                <td>{{ row.label }}</td>
              </tr>
            </tbody>
          </table>
        </section>
      </DialogContent>
    </DialogPortal>
  </DialogRoot>
</template>

<style scoped>
.shortcuts-overlay {
  position: fixed;
  inset: 0;
  z-index: 50;
  background: var(--overlay);
}

.shortcuts-dialog {
  position: fixed;
  top: 50%;
  left: 50%;
  z-index: 51;
  display: grid;
  gap: var(--space-4);
  width: min(520px, calc(100vw - 32px));
  max-height: 80vh;
  overflow-y: auto;
  padding: var(--space-5);
  border: 1px solid var(--line-strong);
  background: var(--surface-2);
  color: var(--text);
  transform: translate(-50%, -50%);
}

.shortcuts-dialog__title {
  font-family: var(--font-display);
  font-size: var(--text-lg);
  font-weight: var(--weight-semibold);
}

.shortcuts-dialog__description {
  color: var(--text-muted);
  font-size: var(--text-sm);
}

.shortcuts-dialog__section {
  display: grid;
  gap: var(--space-2);
}

.shortcuts-dialog__group {
  color: var(--text-muted);
  font-size: var(--text-xs);
  font-weight: var(--weight-medium);
}

.shortcuts-dialog__table {
  width: 100%;
  border-collapse: collapse;
  font-size: var(--text-sm);
}

.shortcuts-dialog__table th,
.shortcuts-dialog__table td {
  padding: var(--space-2);
  border-bottom: 1px solid var(--line);
  text-align: left;
}

.shortcuts-dialog__table th {
  width: 40%;
}

kbd {
  padding: 1px var(--space-2);
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-1);
  background: var(--surface-1);
  font-family: var(--font-mono);
  font-size: var(--text-xs);
}
</style>
