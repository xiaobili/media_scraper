<script setup lang="ts">
import { useI18n } from "vue-i18n";
import { useToastStore } from "@/stores/toast";

const toast = useToastStore();
const { t } = useI18n();

const toneClass = {
  success: "alert-success",
  info: "alert-info",
  error: "alert-error",
} as const;
</script>

<template>
  <div class="toast toast-end toast-bottom toast-host" aria-live="polite">
    <div
      v-for="item in toast.toasts"
      :key="item.id"
      class="alert rounded-xs border border-line"
      :class="toneClass[item.tone]"
      :role="item.tone === 'error' ? 'alert' : 'status'"
    >
      <span class="grow text-sm">{{ item.message }}</span>
      <button
        type="button"
        class="btn btn-ghost btn-xs"
        :aria-label="t('common.close')"
        @click="toast.dismiss(item.id)"
      >
        ×
      </button>
    </div>
  </div>
</template>
