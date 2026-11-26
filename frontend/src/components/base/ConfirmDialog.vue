<script setup lang="ts">
import {
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogOverlay,
  AlertDialogPortal,
  AlertDialogRoot,
  AlertDialogTitle,
} from "reka-ui";
import { computed, ref, watch } from "vue";

const props = defineProps<{
  open: boolean;
  title: string;
  description: string;
  confirmLabel: string;
  cancelLabel: string;
  danger?: boolean | undefined;
  requireText?: string | undefined;
  requireTextLabel?: string | undefined;
  confirmDisabled?: boolean | undefined;
  confirmTestId?: string | undefined;
}>();

const emit = defineEmits<{
  "update:open": [value: boolean];
  confirm: [];
  cancel: [];
}>();

const text = ref("");

watch(
  () => props.open,
  (open) => {
    if (open) text.value = "";
  },
);

const canConfirm = computed(() => {
  if (props.confirmDisabled) return false;
  if (props.requireText === undefined) return true;
  return text.value === props.requireText;
});

function cancel(): void {
  emit("cancel");
  emit("update:open", false);
}

function confirm(): void {
  if (!canConfirm.value) return;
  emit("confirm");
}
</script>

<template>
  <AlertDialogRoot :open="open" @update:open="emit('update:open', $event)">
    <AlertDialogPortal>
      <AlertDialogOverlay class="confirm-overlay" />
      <AlertDialogContent class="confirm">
        <AlertDialogTitle class="confirm__title">{{ title }}</AlertDialogTitle>
        <AlertDialogDescription class="confirm__description">
          {{ description }}
        </AlertDialogDescription>
        <div v-if="$slots.default" class="confirm__extra">
          <slot />
        </div>
        <label v-if="requireText !== undefined" class="confirm__input-label">
          <span>{{ requireTextLabel ?? description }}</span>
          <input v-model="text" class="confirm__input" :placeholder="requireText" />
        </label>
        <div class="confirm__actions">
          <button type="button" class="confirm__cancel" @click="cancel">
            {{ cancelLabel }}
          </button>
          <button
            type="button"
            class="confirm__confirm"
            :data-tone="danger ? 'danger' : 'primary'"
            :data-testid="confirmTestId"
            :disabled="!canConfirm"
            @click="confirm"
          >
            {{ confirmLabel }}
          </button>
        </div>
      </AlertDialogContent>
    </AlertDialogPortal>
  </AlertDialogRoot>
</template>

<style scoped>
.confirm-overlay {
  position: fixed;
  inset: 0;
  z-index: 40;
  background: var(--overlay);
}

.confirm {
  position: fixed;
  top: 50%;
  left: 50%;
  z-index: 41;
  display: grid;
  width: min(440px, calc(100vw - 32px));
  gap: var(--space-4);
  padding: var(--space-5);
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-1);
  background: var(--surface-2);
  color: var(--text);
  transform: translate(-50%, -50%);
}

.confirm__title {
  font-family: var(--font-display);
  font-size: var(--text-lg);
  font-weight: var(--weight-semibold);
  letter-spacing: var(--tracking-display);
}

.confirm__description {
  color: var(--text-muted);
  font-size: var(--text-sm);
}

.confirm__extra {
  display: grid;
  gap: var(--space-2);
  font-size: var(--text-sm);
}

.confirm__input-label {
  display: grid;
  gap: var(--space-2);
  color: var(--text-muted);
  font-size: var(--text-xs);
}

.confirm__input {
  height: var(--control);
  padding: 0 var(--space-3);
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-1);
  background: var(--surface-1);
  color: var(--text);
  font-family: var(--font-mono);
}

.confirm__actions {
  display: flex;
  justify-content: flex-end;
  gap: var(--space-3);
}

.confirm__cancel,
.confirm__confirm {
  min-height: var(--control);
  padding: 0 var(--space-4);
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-1);
  background: var(--surface-1);
  color: var(--text);
  font-size: var(--text-sm);
  cursor: pointer;
}

.confirm__confirm[data-tone="danger"] {
  border-color: var(--danger);
  background: var(--danger);
  color: var(--accent-ink);
}

.confirm__confirm:disabled {
  cursor: not-allowed;
  opacity: 0.55;
}
</style>
