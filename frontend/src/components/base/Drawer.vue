<script setup lang="ts">
import {
  DialogContent,
  DialogDescription,
  DialogOverlay,
  DialogPortal,
  DialogRoot,
  DialogTitle,
} from "reka-ui";
import { computed } from "vue";
import { useI18n } from "vue-i18n";

const props = withDefaults(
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

const placementClass = computed(() => {
  if (props.placement === "bottom") return "modal-bottom";
  if (props.placement === "auto") return "modal-bottom lg:modal-end";
  return "modal-end";
});

const boxClass = computed(() => {
  if (props.placement === "bottom") {
    return "w-full max-w-none rounded-t-xs border-t border-line";
  }
  if (props.placement === "auto") {
    return "w-full max-w-none rounded-t-xs border-t border-line lg:h-full lg:max-h-none lg:max-w-md lg:rounded-xs lg:border-t-0 lg:border-l";
  }
  return "h-full max-h-none w-full max-w-md rounded-xs border-l border-line";
});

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
      <DialogOverlay class="drawer-overlay fixed inset-0 z-30 bg-base-100/80" />
      <DialogContent
        class="modal modal-open"
        :class="[`drawer--${placement}`, placementClass]"
        aria-modal="true"
        @click.self="requestClose"
      >
        <div class="modal-box flex flex-col bg-base-300 p-0 shadow-none" :class="boxClass">
          <header class="flex items-start justify-between gap-4 border-b border-line px-5 py-4">
            <div class="grid gap-1">
              <DialogTitle class="text-lg font-semibold">{{ title }}</DialogTitle>
              <DialogDescription class="text-sm text-muted">
                {{ description }}
              </DialogDescription>
            </div>
            <button
              type="button"
              class="btn btn-ghost btn-sm btn-square"
              :aria-label="t('common.close')"
              @click="requestClose"
            >
              ×
            </button>
          </header>
          <div class="flex-1 overflow-y-auto p-5">
            <slot />
          </div>
          <footer
            v-if="$slots.footer"
            class="flex justify-end gap-3 border-t border-line px-5 py-4"
          >
            <slot name="footer" />
          </footer>
        </div>
      </DialogContent>
    </DialogPortal>
  </DialogRoot>
</template>
