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
      <AlertDialogOverlay class="confirm-overlay fixed inset-0 z-40 bg-base-100/80" />
      <AlertDialogContent class="confirm modal modal-open modal-middle">
        <div class="modal-box grid gap-4 rounded-xs border border-line bg-base-300 shadow-none">
          <AlertDialogTitle class="text-lg font-semibold">{{ title }}</AlertDialogTitle>
          <AlertDialogDescription class="text-sm text-muted">
            {{ description }}
          </AlertDialogDescription>
          <div v-if="$slots.default" class="grid gap-2 text-sm">
            <slot />
          </div>
          <label v-if="requireText !== undefined" class="grid gap-2 text-xs text-muted">
            <span>{{ requireTextLabel ?? description }}</span>
            <input
              v-model="text"
              class="input input-sm w-full font-mono"
              :placeholder="requireText"
            />
          </label>
          <div class="modal-action">
            <button type="button" class="btn btn-sm" @click="cancel">
              {{ cancelLabel }}
            </button>
            <button
              type="button"
              class="btn btn-sm"
              :class="danger ? 'btn-error' : 'btn-primary'"
              :data-tone="danger ? 'danger' : 'primary'"
              :data-testid="confirmTestId"
              :disabled="!canConfirm"
              @click="confirm"
            >
              {{ confirmLabel }}
            </button>
          </div>
        </div>
      </AlertDialogContent>
    </AlertDialogPortal>
  </AlertDialogRoot>
</template>
