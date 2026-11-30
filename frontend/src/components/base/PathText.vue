<script setup lang="ts">
import { computed, onBeforeUnmount, ref } from "vue";
import { useI18n } from "vue-i18n";
import { middleTruncate } from "@/lib/format";

const props = defineProps<{ path: string; max?: number }>();
const { t } = useI18n();

const copied = ref(false);
let timer: ReturnType<typeof setTimeout> | null = null;

const display = computed(() => middleTruncate(props.path, props.max ?? 48));

async function copy(): Promise<void> {
  try {
    await navigator.clipboard.writeText(props.path);
    copied.value = true;
    if (timer !== null) clearTimeout(timer);
    timer = setTimeout(() => {
      copied.value = false;
      timer = null;
    }, 1500);
  } catch {
    copied.value = false;
  }
}

onBeforeUnmount(() => {
  if (timer !== null) clearTimeout(timer);
});
</script>

<template>
  <span
    class="path-text inline-flex max-w-full items-center gap-2 align-bottom"
    data-testid="path-text"
    :title="path"
  >
    <code
      class="min-w-0 overflow-hidden text-ellipsis whitespace-nowrap font-mono text-xs text-base-content"
      data-testid="path-value"
      >{{ display }}</code
    >
    <button
      type="button"
      class="btn btn-ghost btn-xs shrink-0"
      data-testid="path-copy"
      :aria-label="`${t('common.copy')} ${path}`"
      @click.stop="copy"
    >
      {{ copied ? t("common.copied") : t("common.copy") }}
    </button>
  </span>
</template>
