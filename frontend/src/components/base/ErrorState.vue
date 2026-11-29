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
  <div
    class="error-state grid justify-items-start gap-3 rounded-xs border border-error bg-base-200 p-6"
    role="alert"
  >
    <code v-if="code !== undefined" class="font-mono text-xs text-error">{{ code }}</code>
    <h2 class="text-lg font-semibold">{{ title }}</h2>
    <p class="max-w-[52ch] text-sm text-muted">{{ message }}</p>
    <button v-if="retryable" type="button" class="btn btn-sm" @click="emit('retry')">
      {{ t("common.retry") }}
    </button>
  </div>
</template>
