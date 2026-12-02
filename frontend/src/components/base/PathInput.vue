<script setup lang="ts">
import { FolderOpen } from "@lucide/vue";
import { computed, ref, useAttrs } from "vue";
import { useI18n } from "vue-i18n";
import AppInput from "./AppInput.vue";
import PathPickerDialog from "./PathPickerDialog.vue";

defineOptions({ inheritAttrs: false });

const props = withDefaults(
  defineProps<{
    modelValue: string;
    id?: string | undefined;
    describedBy?: string | undefined;
    invalid?: boolean | undefined;
    disabled?: boolean | undefined;
    mono?: boolean | undefined;
    placeholder?: string | undefined;
    mode: "source" | "server";
    sourceId?: number | null;
    rootPath?: string | null;
    startPath?: string | null;
    browseDisabled?: boolean;
  }>(),
  {
    id: undefined,
    describedBy: undefined,
    invalid: false,
    disabled: false,
    mono: false,
    placeholder: undefined,
    sourceId: null,
    rootPath: "/",
    startPath: null,
    browseDisabled: false,
  },
);

const emit = defineEmits<{ "update:modelValue": [value: string] }>();

const { t } = useI18n();
const attrs = useAttrs();
const pickerOpen = ref(false);

const canBrowse = computed(
  () =>
    !props.disabled &&
    !props.browseDisabled &&
    (props.mode === "server" || props.sourceId !== null),
);

const browseTestId = computed(() => {
  const testId = attrs["data-testid"];
  return typeof testId === "string" ? `${testId}-browse` : undefined;
});

const initialPath = computed(() => props.modelValue || props.startPath || "/");

function onSelect(path: string): void {
  emit("update:modelValue", path);
  pickerOpen.value = false;
}
</script>

<template>
  <AppInput
    v-bind="$attrs"
    :id="id"
    :model-value="modelValue"
    :described-by="describedBy"
    :invalid="invalid"
    :disabled="disabled"
    :mono="mono"
    :placeholder="placeholder"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <template #trailing>
      <button
        type="button"
        class="btn btn-ghost btn-xs gap-1"
        :data-testid="browseTestId"
        :disabled="!canBrowse"
        :aria-label="t('pathPicker.browse')"
        :title="t('pathPicker.browse')"
        @click="pickerOpen = true"
      >
        <FolderOpen :size="14" aria-hidden="true" />
        <span class="hidden sm:inline">{{ t("pathPicker.browse") }}</span>
      </button>
    </template>
  </AppInput>

  <PathPickerDialog
    :open="pickerOpen"
    :mode="mode"
    :source-id="sourceId"
    :start-path="initialPath"
    :root-path="rootPath"
    @update:open="pickerOpen = $event"
    @select="onSelect"
  />
</template>
