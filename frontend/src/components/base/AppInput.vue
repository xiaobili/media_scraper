<script setup lang="ts">
import { computed, ref } from "vue";
import { useI18n } from "vue-i18n";

const props = defineProps<{
  modelValue: string;
  type?: "text" | "password";
  id?: string;
  autocomplete?: string;
  describedBy?: string;
  invalid?: boolean;
  disabled?: boolean;
  autofocus?: boolean;
  mono?: boolean;
  list?: string | undefined;
  placeholder?: string | undefined;
  ariaLabel?: string | undefined;
}>();

const emit = defineEmits<{ "update:modelValue": [value: string] }>();
const { t } = useI18n();
const visible = ref(false);
const input = ref<HTMLInputElement | null>(null);

defineExpose({
  focus: () => input.value?.focus(),
});

const inputType = computed<"text" | "password">(() => {
  if (props.type === "password" && !visible.value) return "password";
  return props.type === "password" ? "text" : "text";
});

function onInput(event: Event): void {
  emit("update:modelValue", (event.target as HTMLInputElement).value);
}
</script>

<template>
  <div class="app-input">
    <input
      :id="id"
      ref="input"
      class="app-input__control"
      :class="{ mono }"
      :type="inputType"
      :value="modelValue"
      :autocomplete="autocomplete"
      :disabled="disabled"
      :autofocus="autofocus"
      :list="list"
      :placeholder="placeholder"
      :aria-label="ariaLabel || undefined"
      :aria-invalid="invalid ? 'true' : undefined"
      :aria-describedby="describedBy || undefined"
      @input="onInput"
    />
    <button
      v-if="type === 'password'"
      type="button"
      class="app-input__toggle"
      :aria-label="visible ? t('auth.hidePassword') : t('auth.showPassword')"
      @click="visible = !visible"
    >
      {{ visible ? t("auth.hidePassword") : t("auth.showPassword") }}
    </button>
  </div>
</template>

<style scoped>
.app-input {
  display: flex;
  align-items: stretch;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-1);
  background: var(--surface-2);
}

.app-input:focus-within {
  border-color: var(--focus);
  outline: 2px solid var(--focus);
  outline-offset: 2px;
}

.app-input__control {
  flex: 1;
  min-width: 0;
  height: var(--control);
  padding: 0 var(--space-3);
  border: 0;
  border-radius: var(--radius-1);
  background: transparent;
  color: var(--text);
}

.app-input__control:focus-visible {
  outline: none;
}

.app-input__control.mono {
  font-family: var(--font-mono);
}

.app-input__toggle {
  border: 0;
  border-left: 1px solid var(--line);
  background: transparent;
  color: var(--info);
  padding: 0 var(--space-3);
  font-size: var(--text-xs);
  cursor: pointer;
}

.app-input__toggle:hover {
  background: var(--surface-1);
}
@media (max-width: 639px) {
  .app-input__control {
    min-height: 44px;
  }
}
</style>
