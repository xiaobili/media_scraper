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
  <div class="field">
    <label class="field__label" :for="inputId">
      {{ label }}<span v-if="required" class="field__required" aria-hidden="true"> *</span>
    </label>
    <slot v-bind="slotProps" />
    <p v-if="hint" :id="hintId" class="field__hint">{{ hint }}</p>
    <p v-if="error" :id="errorId" class="field__error" role="alert">{{ error }}</p>
  </div>
</template>

<style scoped>
.field {
  display: grid;
  gap: var(--space-2);
}

.field__label {
  font-size: var(--text-sm);
  font-weight: var(--weight-medium);
}

.field__required {
  color: var(--danger);
}

.field__hint {
  font-size: var(--text-xs);
  color: var(--text-muted);
}

.field__error {
  font-size: var(--text-xs);
  color: var(--danger);
}
</style>
