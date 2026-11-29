<script setup lang="ts">
import { computed, useId } from "vue";

const props = defineProps<{
  label: string;
  id?: string;
  hint?: string | undefined;
  error?: string | undefined;
  required?: boolean;
}>();

const generatedId = useId();
const hintId = useId();
const errorId = useId();

const inputId = computed(() => props.id ?? generatedId);
const describedBy = computed(() => {
  const ids: string[] = [];
  if (props.hint) ids.push(hintId);
  if (props.error) ids.push(errorId);
  return ids.join(" ");
});
const invalid = computed(() => Boolean(props.error));
const slotProps = computed(() => ({
  id: inputId.value,
  describedBy: describedBy.value,
  invalid: invalid.value,
}));
</script>

<template>
  <fieldset class="fieldset">
    <label class="label text-base-content" :for="inputId">
      {{ label }}<span v-if="required" class="text-error" aria-hidden="true"> *</span>
    </label>
    <slot v-bind="slotProps" />
    <p v-if="hint" :id="hintId" class="label text-xs text-muted">{{ hint }}</p>
    <p v-if="error" :id="errorId" class="label text-xs text-error" role="alert">{{ error }}</p>
  </fieldset>
</template>
