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
  <div class="grid max-w-[720px] gap-4" data-testid="exclusions-editor">
    <p class="max-w-[68ch] text-xs text-muted">{{ t("library.exclusions.description") }}</p>
    <p class="max-w-[68ch] text-xs text-muted">{{ t("library.exclusions.defaultsNote") }}</p>
    <p class="hidden text-xs text-warning max-sm:block">{{ t("library.exclusions.mobileHint") }}</p>
    <p v-if="formError" class="text-sm text-error" role="alert">{{ formError }}</p>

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

    <div class="grid gap-2">
      <label class="text-sm font-medium" for="exclusions-min-size">
        {{ t("library.exclusions.minSize") }}
      </label>
      <div class="flex items-center gap-2 [&_.app-input]:w-[120px]">
        <AppInput
          id="exclusions-min-size"
          v-model="minSize"
          data-testid="exclusions-min-size"
          :invalid="Boolean(minSizeError)"
          :described-by="minSizeError ? 'exclusions-min-size-error' : ''"
        />
        <span class="text-sm text-muted">{{ t("library.exclusions.minSizeUnit") }}</span>
      </div>
      <p v-if="minSizeError" id="exclusions-min-size-error" class="text-sm text-error">
        {{ minSizeError }}
      </p>
    </div>

    <div class="flex justify-end">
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

