<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { useI18n } from "vue-i18n";
import AppButton from "@/components/base/AppButton.vue";

const props = defineProps<{
  id: string;
  label: string;
  configured: boolean;
  modelValue: string | null;
  hint?: string | undefined;
}>();

const emit = defineEmits<{ "update:modelValue": [value: string | null] }>();

const { t } = useI18n();

const editing = ref(!props.configured);
const inputValue = ref(
  props.modelValue !== null && props.modelValue !== "" ? props.modelValue : "",
);

const showInput = computed(
  () =>
    !(props.configured && props.modelValue === null && !editing.value) && props.modelValue !== "",
);

watch(
  () => props.modelValue,
  (value) => {
    if (value === null) {
      editing.value = !props.configured;
      inputValue.value = "";
      return;
    }
    if (value === "") {
      editing.value = false;
      inputValue.value = "";
      return;
    }
    editing.value = true;
    inputValue.value = value;
  },
);

function onInput(event: Event): void {
  const value = (event.target as HTMLInputElement).value;
  inputValue.value = value;
  emit("update:modelValue", value === "" ? null : value);
}

function startReplace(): void {
  editing.value = true;
  inputValue.value = "";
}

function cancelReplace(): void {
  editing.value = false;
  inputValue.value = "";
  emit("update:modelValue", null);
}

function clear(): void {
  editing.value = false;
  inputValue.value = "";
  emit("update:modelValue", "");
}

function undoClear(): void {
  editing.value = !props.configured;
  inputValue.value = "";
  emit("update:modelValue", null);
}
</script>

<template>
  <div class="secret-field">
    <div class="secret-field__head">
      <label v-if="showInput" class="secret-field__label" :for="id">{{ label }}</label>
      <span v-else class="secret-field__label">{{ label }}</span>
      <span
        v-if="configured && modelValue === null && !editing"
        class="secret-field__status"
        data-tone="configured"
      >
        {{ t("settings.providers.configured") }}
      </span>
      <span
        v-else-if="!configured && modelValue === null"
        class="secret-field__status"
        data-tone="empty"
      >
        {{ t("settings.providers.notConfigured") }}
      </span>
    </div>

    <div v-if="configured && modelValue === null && !editing" class="secret-field__actions">
      <AppButton :data-testid="`${id}-replace`" @click="startReplace">
        {{ t("settings.providers.replace") }}
      </AppButton>
      <AppButton :data-testid="`${id}-clear`" @click="clear">
        {{ t("settings.providers.clear") }}
      </AppButton>
    </div>

    <div v-else-if="modelValue === ''" class="secret-field__actions">
      <span class="secret-field__will-clear">{{ t("settings.providers.willClear") }}</span>
      <AppButton :data-testid="`${id}-undo-clear`" @click="undoClear">
        {{ t("settings.providers.undoClear") }}
      </AppButton>
    </div>

    <div v-else class="secret-field__entry">
      <input
        :id="id"
        class="secret-field__input input input-sm w-full font-mono"
        :data-testid="`${id}-input`"
        type="password"
        autocomplete="off"
        spellcheck="false"
        :value="inputValue"
        @input="onInput"
      />
      <span class="secret-field__hint">{{ t("settings.providers.secretHint") }}</span>
      <AppButton v-if="configured" :data-testid="`${id}-cancel-replace`" @click="cancelReplace">
        {{ t("settings.providers.cancelReplace") }}
      </AppButton>
    </div>

    <p v-if="hint" class="secret-field__hint">{{ hint }}</p>
  </div>
</template>

<style scoped>
.secret-field {
  display: grid;
  gap: var(--space-2);
}

.secret-field__head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2);
}

.secret-field__label {
  font-size: var(--text-sm);
  font-weight: var(--weight-medium);
}

.secret-field__status {
  padding: 0 var(--space-2);
  border: 1px solid var(--line);
  border-radius: var(--radius-1);
  color: var(--text-muted);
  font-size: var(--text-xs);
}

.secret-field__status[data-tone="configured"] {
  border-color: var(--info);
  color: var(--info);
}

.secret-field__actions,
.secret-field__entry {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2);
}

.secret-field__input {
  min-width: 220px;
  height: var(--control);
  padding: 0 var(--space-2);
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-1);
  background: var(--surface-1);
  color: var(--text);
  font-family: var(--font-mono);
}

.secret-field__hint {
  color: var(--text-muted);
  font-size: var(--text-xs);
}

.secret-field__will-clear {
  color: var(--warning);
  font-size: var(--text-sm);
}
</style>
