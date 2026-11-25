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
  <span class="path-text" data-testid="path-text" :title="path">
    <code class="path-text__value" data-testid="path-value">{{ display }}</code>
    <button
      type="button"
      class="path-text__copy"
      data-testid="path-copy"
      :aria-label="`${t('common.copy')} ${path}`"
      @click.stop="copy"
    >
      {{ copied ? t("common.copied") : t("common.copy") }}
    </button>
  </span>
</template>

<style scoped>
.path-text {
  display: inline-flex;
  max-width: 100%;
  align-items: center;
  gap: var(--space-2);
  vertical-align: bottom;
}

.path-text__value {
  min-width: 0;
  overflow: hidden;
  color: var(--text);
  font-family: var(--font-mono);
  font-size: var(--text-xs);
  white-space: nowrap;
  text-overflow: ellipsis;
}

.path-text__copy {
  flex: 0 0 auto;
  min-height: 24px;
  padding: 0 var(--space-2);
  border: 1px solid var(--line);
  border-radius: var(--radius-1);
  background: transparent;
  color: var(--info);
  font-size: var(--text-2xs);
  cursor: pointer;
}

.path-text__copy:hover {
  background: var(--surface-1);
}
</style>
