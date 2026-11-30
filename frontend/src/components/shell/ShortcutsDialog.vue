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
      <DialogOverlay class="fixed inset-0 z-50 bg-base-100/80" />
      <DialogContent
        class="fixed left-1/2 top-1/2 z-[51] grid max-h-[80vh] w-[min(520px,calc(100vw-32px))] -translate-x-1/2 -translate-y-1/2 gap-4 overflow-y-auto rounded-xs border border-line-strong bg-base-300 p-6 text-base-content"
        data-testid="shortcuts-dialog"
        @keydown.escape="emit('update:open', false)"
      >
        <DialogTitle class="text-lg font-semibold">{{ t("shortcuts.title") }}</DialogTitle>
        <DialogDescription class="text-sm text-muted">
          {{ t("shortcuts.description") }}
        </DialogDescription>

        <section class="grid gap-2">
          <h3 class="text-xs font-medium text-muted">{{ t("shortcuts.group.global") }}</h3>
          <table class="table table-sm w-full">
            <tbody>
              <tr v-for="row in globalRows" :key="row.keys">
                <th scope="row">
                  <kbd class="kbd kbd-xs">{{ row.keys }}</kbd>
                </th>
                <td>{{ row.label }}</td>
              </tr>
            </tbody>
          </table>
        </section>

        <section class="grid gap-2">
          <h3 class="text-xs font-medium text-muted">{{ t("shortcuts.group.review") }}</h3>
          <table class="table table-sm w-full">
            <tbody>
              <tr v-for="row in reviewRows" :key="row.keys">
                <th scope="row">
                  <kbd class="kbd kbd-xs">{{ row.keys }}</kbd>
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

