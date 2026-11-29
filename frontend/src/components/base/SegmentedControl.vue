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
  <fieldset class="segmented join" :disabled="disabled">
    <legend v-if="label" class="sr-only">{{ label }}</legend>
    <label
      v-for="option in options"
      :key="option.value"
      class="segmented__option join-item btn btn-sm max-sm:min-h-11 focus-within:outline-2 focus-within:outline-focus"
      :class="{ 'btn-primary': modelValue === option.value, 'btn-disabled': disabled }"
    >
      <input
        class="sr-only"
        type="radio"
        :name="name"
        :value="option.value"
        :checked="modelValue === option.value"
        :disabled="disabled"
        :data-testid="testIdPrefix ? `${testIdPrefix}-${option.value}` : undefined"
        @change="onChange"
      />
      <span>{{ option.label }}</span>
    </label>
  </fieldset>
</template>
