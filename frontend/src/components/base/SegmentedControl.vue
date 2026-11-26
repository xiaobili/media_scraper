<script setup lang="ts">
defineProps<{
  modelValue: string;
  options: { value: string; label: string }[];
  name: string;
  label?: string;
  disabled?: boolean;
  testIdPrefix?: string;
}>();

const emit = defineEmits<{ "update:modelValue": [value: string] }>();

function onChange(event: Event): void {
  const target = event.target as HTMLInputElement;
  if (target.checked) emit("update:modelValue", target.value);
}
</script>

<template>
  <fieldset class="segmented" :disabled="disabled">
    <legend v-if="label" class="sr-only">{{ label }}</legend>
    <label v-for="option in options" :key="option.value" class="segmented__option">
      <input
        type="radio"
        :name="name"
        :value="option.value"
        :checked="modelValue === option.value"
        :disabled="disabled"
        :data-testid="testIdPrefix ? `${testIdPrefix}-${option.value}` : undefined"
        @change="onChange"
      />
      <span class="segmented__label">{{ option.label }}</span>
    </label>
  </fieldset>
</template>

<style scoped>
.segmented {
  display: flex;
  gap: 0;
  margin: 0;
  padding: 0;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-1);
  overflow: hidden;
}

.segmented__option {
  position: relative;
  flex: 1;
  margin: 0;
}

.segmented__option input {
  position: absolute;
  width: 1px;
  height: 1px;
  opacity: 0;
}

.segmented__label {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: var(--control);
  padding: 0 var(--space-3);
  border-left: 1px solid var(--line);
  background: var(--surface-1);
  color: var(--text-muted);
  font-size: var(--text-sm);
  cursor: pointer;
}

.segmented__option:first-of-type .segmented__label {
  border-left: 0;
}

.segmented__option input:checked + .segmented__label {
  background: var(--accent);
  color: var(--accent-ink);
}

.segmented__option input:focus-visible + .segmented__label {
  outline: 2px solid var(--focus);
  outline-offset: -2px;
}

.segmented:disabled .segmented__label {
  cursor: not-allowed;
  opacity: 0.55;
}
@media (max-width: 639px) {
  .segmented__label {
    min-height: 44px;
  }
}
</style>
