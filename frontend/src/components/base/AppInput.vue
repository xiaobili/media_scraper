<script setup lang="ts">
import { computed, ref } from "vue";
import { useI18n } from "vue-i18n";

const props = defineProps<{
  modelValue: string;
  type?: "text" | "password";
  id?: string | undefined;
  autocomplete?: string | undefined;
  describedBy?: string | undefined;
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
  <div class="input input-sm app-input flex w-full items-center gap-2 max-sm:min-h-11">
    <input
      :id="id"
      ref="input"
      class="min-w-0 grow border-0 bg-transparent outline-none"
      :class="{ 'font-mono': mono }"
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
      class="btn btn-ghost btn-xs"
      :aria-label="visible ? t('auth.hidePassword') : t('auth.showPassword')"
      @click="visible = !visible"
    >
      {{ visible ? t("auth.hidePassword") : t("auth.showPassword") }}
    </button>
    <slot name="trailing" />
  </div>
</template>
