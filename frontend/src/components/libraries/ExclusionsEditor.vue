<script setup lang="ts">
import { ref, watch } from "vue";
import { useI18n } from "vue-i18n";
import { updateLibrary } from "@/api/libraries";
import { normalizeError } from "@/api/normalize";
import AppButton from "@/components/base/AppButton.vue";
import AppInput from "@/components/base/AppInput.vue";
import ChipListEditor from "@/components/libraries/ChipListEditor.vue";
import type { Library } from "@/domain/library";
import { translateError } from "@/i18n/errors";
import {
  exclusionsFromLibrary,
  exclusionsPatch,
  sameExclusions,
  type ExclusionsForm,
} from "@/lib/library-exclusions";
import { useToastStore } from "@/stores/toast";

const props = defineProps<{ library: Library }>();
const emit = defineEmits<{ saved: [library: Library] }>();

const { t } = useI18n();
const translate = (key: string): string => t(key);
const toast = useToastStore();

const baseline = ref<ExclusionsForm>(exclusionsFromLibrary(props.library.exclusions));
const form = ref<ExclusionsForm>({ ...baseline.value });
const minSize = ref(String(form.value.minSizeMb));
const minSizeError = ref("");
const formError = ref("");
const saving = ref(false);

function isDirty(): boolean {
  const size = Number(minSize.value);
  const current: ExclusionsForm = {
    ...form.value,
    minSizeMb: Number.isInteger(size) && size > 0 ? size : form.value.minSizeMb,
  };
  return !sameExclusions(current, baseline.value);
}

watch(
  () => props.library,
  (value) => {
    if (isDirty()) return;
    form.value = exclusionsFromLibrary(value.exclusions);
    baseline.value = { ...form.value };
    minSize.value = String(form.value.minSizeMb);
    minSizeError.value = "";
    formError.value = "";
  },
  { deep: true },
);

async function save(): Promise<void> {
  if (saving.value) return;

  const minSizeMb = Number(minSize.value);
  if (!Number.isInteger(minSizeMb) || minSizeMb <= 0) {
    minSizeError.value = t("library.exclusions.invalidSize");
    return;
  }
  minSizeError.value = "";

  const next: ExclusionsForm = { ...form.value, minSizeMb };
  if (sameExclusions(next, exclusionsFromLibrary(props.library.exclusions))) return;

  saving.value = true;
  formError.value = "";
  try {
    const saved = await updateLibrary(props.library.id, {
      exclusions: exclusionsPatch(next),
    });
    form.value = exclusionsFromLibrary(saved.exclusions);
    baseline.value = { ...form.value };
    minSize.value = String(form.value.minSizeMb);
    emit("saved", saved);
    toast.push("success", t("library.exclusions.saved"));
  } catch (error) {
    const appError = normalizeError(error);
    formError.value = translateError(translate, appError.code, appError.message);
  } finally {
    saving.value = false;
  }
}
</script>

<template>
  <div class="exclusions-editor" data-testid="exclusions-editor">
    <p class="exclusions-editor__note">{{ t("library.exclusions.description") }}</p>
    <p class="exclusions-editor__note">{{ t("library.exclusions.defaultsNote") }}</p>
    <p class="exclusions-editor__mobile-hint">{{ t("library.exclusions.mobileHint") }}</p>
    <p v-if="formError" class="exclusions-editor__error" role="alert">{{ formError }}</p>

    <ChipListEditor
      v-model:values="form.extensions"
      field="extensions"
      :label="t('library.exclusions.extensions')"
      :add-label="t('library.exclusions.add')"
    />
    <ChipListEditor
      v-model:values="form.dirs"
      field="dirs"
      :label="t('library.exclusions.dirs')"
      :add-label="t('library.exclusions.add')"
    />
    <ChipListEditor
      v-model:values="form.keywords"
      field="keywords"
      :label="t('library.exclusions.keywords')"
      :add-label="t('library.exclusions.add')"
    />
    <ChipListEditor
      v-model:values="form.globs"
      field="globs"
      :label="t('library.exclusions.globs')"
      :add-label="t('library.exclusions.add')"
    />

    <div class="exclusions-editor__size">
      <label class="exclusions-editor__label" for="exclusions-min-size">
        {{ t("library.exclusions.minSize") }}
      </label>
      <div class="exclusions-editor__size-row">
        <AppInput
          id="exclusions-min-size"
          v-model="minSize"
          data-testid="exclusions-min-size"
          :invalid="Boolean(minSizeError)"
          :described-by="minSizeError ? 'exclusions-min-size-error' : ''"
        />
        <span class="exclusions-editor__unit">{{ t("library.exclusions.minSizeUnit") }}</span>
      </div>
      <p v-if="minSizeError" id="exclusions-min-size-error" class="exclusions-editor__error">
        {{ minSizeError }}
      </p>
    </div>

    <div class="exclusions-editor__actions">
      <AppButton
        data-testid="exclusions-save"
        type="button"
        variant="primary"
        :loading="saving"
        @click="save"
      >
        {{ t("library.exclusions.save") }}
      </AppButton>
    </div>
  </div>
</template>

<style scoped>
.exclusions-editor {
  display: grid;
  gap: var(--space-4);
  max-width: 720px;
}

.exclusions-editor__note {
  max-width: 68ch;
  color: var(--text-muted);
  font-size: var(--text-xs);
}

.exclusions-editor__mobile-hint {
  display: none;
  color: var(--warning);
  font-size: var(--text-xs);
}

.exclusions-editor__error {
  color: var(--danger);
  font-size: var(--text-sm);
}

.exclusions-editor__size {
  display: grid;
  gap: var(--space-2);
}

.exclusions-editor__label {
  font-size: var(--text-sm);
  font-weight: var(--weight-medium);
}

.exclusions-editor__size-row {
  display: flex;
  align-items: center;
  gap: var(--space-2);
}

.exclusions-editor__size-row :deep(.app-input) {
  width: 120px;
}

.exclusions-editor__unit {
  color: var(--text-muted);
  font-size: var(--text-sm);
}

.exclusions-editor__actions {
  display: flex;
  justify-content: flex-end;
}

@media (max-width: 639px) {
  .exclusions-editor__mobile-hint {
    display: block;
  }
}
</style>
