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
  <div class="grid gap-2">
    <div class="flex flex-wrap items-center gap-2">
      <label v-if="showInput" class="text-sm font-medium" :for="id">{{ label }}</label>
      <span v-else class="text-sm font-medium">{{ label }}</span>
      <span
        v-if="configured && modelValue === null && !editing"
        class="rounded-xs border border-line px-2 text-xs text-muted"
        data-tone="configured"
      >
        {{ t("settings.providers.configured") }}
      </span>
      <span
        v-else-if="!configured && modelValue === null"
        class="rounded-xs border border-line px-2 text-xs text-muted"
        data-tone="empty"
      >
        {{ t("settings.providers.notConfigured") }}
      </span>
    </div>

    <div
      v-if="configured && modelValue === null && !editing"
      class="flex flex-wrap items-center gap-2"
    >
      <AppButton :data-testid="`${id}-replace`" @click="startReplace">
        {{ t("settings.providers.replace") }}
      </AppButton>
      <AppButton :data-testid="`${id}-clear`" @click="clear">
        {{ t("settings.providers.clear") }}
      </AppButton>
    </div>

    <div v-else-if="modelValue === ''" class="flex flex-wrap items-center gap-2">
      <span class="text-sm text-warning">{{ t("settings.providers.willClear") }}</span>
      <AppButton :data-testid="`${id}-undo-clear`" @click="undoClear">
        {{ t("settings.providers.undoClear") }}
      </AppButton>
    </div>

    <div v-else class="flex flex-wrap items-center gap-2">
      <input
        :id="id"
        class="input input-sm min-w-[220px] w-full font-mono"
        :data-testid="`${id}-input`"
        type="password"
        autocomplete="off"
        spellcheck="false"
        :value="inputValue"
        @input="onInput"
      />
      <span class="text-xs text-muted">{{ t("settings.providers.secretHint") }}</span>
      <AppButton v-if="configured" :data-testid="`${id}-cancel-replace`" @click="cancelReplace">
        {{ t("settings.providers.cancelReplace") }}
      </AppButton>
    </div>

    <p v-if="hint" class="text-xs text-muted">{{ hint }}</p>
  </div>
</template>
