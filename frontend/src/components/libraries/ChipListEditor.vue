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
  <div class="grid gap-2">
    <span class="text-sm font-medium">{{ label }}</span>
    <div class="flex flex-wrap gap-1">
      <span
        v-for="value in values"
        :key="value"
        class="inline-flex items-center gap-1 rounded-xs border border-line-strong bg-base-200 px-2 py-0.5 font-mono text-xs"
        :data-testid="`exclusions-chip-${field}-${value}`"
      >
        {{ value }}
        <button
          type="button"
          class="inline-flex h-[18px] w-[18px] items-center justify-center border-0 bg-transparent text-muted hover:text-error max-sm:h-11 max-sm:w-11"
          :aria-label="t('library.exclusions.remove', { value })"
          :data-testid="`exclusions-chip-remove-${field}-${value}`"
          @click="remove(value)"
        >
          ×
        </button>
      </span>
      <span v-if="values.length === 0" class="text-xs text-muted">
        {{ t("library.exclusions.default") }}
      </span>
    </div>
    <div class="flex flex-wrap gap-2 [&_.app-input]:min-w-[180px] [&_.app-input]:flex-1">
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

