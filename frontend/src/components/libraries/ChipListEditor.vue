<script setup lang="ts">
import { ref } from "vue";
import { useI18n } from "vue-i18n";
import AppButton from "@/components/base/AppButton.vue";
import AppInput from "@/components/base/AppInput.vue";

const props = defineProps<{
  field: string;
  label: string;
  values: string[];
  addLabel: string;
  placeholder?: string | undefined;
}>();

const emit = defineEmits<{ "update:values": [values: string[]] }>();

const { t } = useI18n();
const draft = ref("");

function add(): void {
  const value = draft.value.trim();
  if (!value || props.values.includes(value)) {
    draft.value = "";
    return;
  }
  emit("update:values", [...props.values, value]);
  draft.value = "";
}

function remove(value: string): void {
  emit(
    "update:values",
    props.values.filter((item) => item !== value),
  );
}
</script>

<template>
  <div class="chip-editor">
    <span class="chip-editor__label">{{ label }}</span>
    <div class="chip-editor__chips">
      <span
        v-for="value in values"
        :key="value"
        class="chip-editor__chip"
        :data-testid="`exclusions-chip-${field}-${value}`"
      >
        {{ value }}
        <button
          type="button"
          class="chip-editor__remove"
          :aria-label="t('library.exclusions.remove', { value })"
          :data-testid="`exclusions-chip-remove-${field}-${value}`"
          @click="remove(value)"
        >
          ×
        </button>
      </span>
      <span v-if="values.length === 0" class="chip-editor__empty">
        {{ t("library.exclusions.default") }}
      </span>
    </div>
    <div class="chip-editor__entry">
      <AppInput
        v-model="draft"
        :data-testid="`exclusions-${field}-input`"
        :aria-label="`${addLabel} ${label}`"
        :placeholder="placeholder ?? t('library.exclusions.addPlaceholder')"
        @keydown.enter.prevent="add"
      />
      <AppButton :data-testid="`exclusions-${field}-add`" type="button" @click="add">
        {{ addLabel }}
      </AppButton>
    </div>
  </div>
</template>

<style scoped>
.chip-editor {
  display: grid;
  gap: var(--space-2);
}

.chip-editor__label {
  font-size: var(--text-sm);
  font-weight: var(--weight-medium);
}

.chip-editor__chips {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-1);
}

.chip-editor__chip {
  display: inline-flex;
  align-items: center;
  gap: var(--space-1);
  padding: 2px var(--space-2);
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-1);
  background: var(--surface-1);
  font-family: var(--font-mono);
  font-size: var(--text-xs);
}

.chip-editor__remove {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 18px;
  height: 18px;
  border: 0;
  background: transparent;
  color: var(--text-muted);
  cursor: pointer;
}

.chip-editor__remove:hover {
  color: var(--danger);
}

.chip-editor__empty {
  color: var(--text-muted);
  font-size: var(--text-xs);
}

.chip-editor__entry {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
}

.chip-editor__entry :deep(.app-input) {
  flex: 1;
  min-width: 180px;
}
@media (max-width: 639px) {
  .chip-editor__remove {
    width: 44px;
    height: 44px;
  }
}
</style>
