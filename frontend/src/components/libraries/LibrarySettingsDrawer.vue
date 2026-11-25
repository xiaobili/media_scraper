<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { useI18n } from "vue-i18n";
import { updateLibrary, type LibraryUpdate } from "@/api/libraries";
import { normalizeError } from "@/api/normalize";
import AppButton from "@/components/base/AppButton.vue";
import AppInput from "@/components/base/AppInput.vue";
import Drawer from "@/components/base/Drawer.vue";
import Field from "@/components/base/Field.vue";
import {
  choiceFromFallback,
  defaultProviderFor,
  fallbackFromChoice,
  type FallbackChoice,
  type Library,
  type Provider,
} from "@/domain/library";
import { translateError } from "@/i18n/errors";

const props = defineProps<{ open: boolean; library: Library }>();
const emit = defineEmits<{
  "update:open": [value: boolean];
  saved: [library: Library];
}>();

const { t } = useI18n();
const translate = (key: string): string => t(key);

const name = ref("");
const provider = ref<Provider>("tmdb");
const fallback = ref<FallbackChoice>("none");
const language = ref("zh-CN");
const autoExecute = ref(false);
const nameError = ref("");
const formError = ref("");
const submitting = ref(false);

const providerOptions = computed(() => [
  { value: "tmdb", label: t("provider.tmdb") },
  { value: "bangumi", label: t("provider.bangumi") },
]);
const fallbackOptions = computed(() => [
  { value: "none", label: t("library.fallbackNone") },
  { value: "tmdb", label: t("provider.tmdb") },
  { value: "bangumi", label: t("provider.bangumi") },
  { value: "bangumi_tmdb", label: t("library.fallbackBangumiTmdb") },
]);

function reset(): void {
  name.value = props.library.name;
  provider.value = props.library.default_provider ?? defaultProviderFor(props.library.media_type);
  fallback.value = choiceFromFallback(props.library.provider_fallback);
  language.value = props.library.language;
  autoExecute.value = props.library.auto_execute;
  nameError.value = "";
  formError.value = "";
}

watch(
  () => props.open,
  (open) => {
    if (open) reset();
  },
  { immediate: true },
);

function onProviderChange(event: Event): void {
  provider.value = (event.target as HTMLSelectElement).value as Provider;
}

function onFallbackChange(event: Event): void {
  fallback.value = (event.target as HTMLSelectElement).value as FallbackChoice;
}

function close(): void {
  emit("update:open", false);
}

async function save(): Promise<void> {
  const trimmedName = name.value.trim();
  nameError.value = !trimmedName
    ? t("validation.nameRequired")
    : trimmedName.length > 128
      ? t("validation.nameTooLong")
      : "";
  if (nameError.value) return;

  const changes: LibraryUpdate = {};
  if (trimmedName !== props.library.name) changes.name = trimmedName;

  const originalProvider =
    props.library.default_provider ?? defaultProviderFor(props.library.media_type);
  if (provider.value !== originalProvider) changes.default_provider = provider.value;
  if (fallback.value !== choiceFromFallback(props.library.provider_fallback)) {
    changes.provider_fallback = fallbackFromChoice(fallback.value);
  }
  if (language.value !== props.library.language) changes.language = language.value;
  if (autoExecute.value !== props.library.auto_execute) {
    changes.auto_execute = autoExecute.value;
  }

  if (Object.keys(changes).length === 0) {
    emit("saved", props.library);
    emit("update:open", false);
    return;
  }

  submitting.value = true;
  formError.value = "";
  try {
    const saved = await updateLibrary(props.library.id, changes);
    emit("saved", saved);
    emit("update:open", false);
  } catch (error) {
    const appError = normalizeError(error);
    formError.value = translateError(translate, appError.code, appError.message);
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <Drawer
    :open="open"
    :title="t('library.editTitle')"
    :description="t('library.description')"
    @update:open="emit('update:open', $event)"
  >
    <form class="settings" @submit.prevent="save">
      <p v-if="formError" class="settings__error" role="alert">{{ formError }}</p>

      <Field id="settings-name" :label="t('library.name')" :error="nameError" required>
        <template #default="{ id, describedBy, invalid }">
          <AppInput
            :id="id"
            v-model="name"
            data-testid="settings-name"
            :described-by="describedBy"
            :invalid="invalid"
          />
        </template>
      </Field>

      <div class="settings__field">
        <label class="settings__label" for="settings-provider">
          {{ t("library.defaultProvider") }}
        </label>
        <select
          id="settings-provider"
          data-testid="settings-provider"
          class="settings__select"
          :value="provider"
          @change="onProviderChange"
        >
          <option v-for="option in providerOptions" :key="option.value" :value="option.value">
            {{ option.label }}
          </option>
        </select>
      </div>

      <div class="settings__field">
        <label class="settings__label" for="settings-fallback">{{ t("library.fallback") }}</label>
        <select
          id="settings-fallback"
          data-testid="settings-fallback"
          class="settings__select"
          :value="fallback"
          @change="onFallbackChange"
        >
          <option v-for="option in fallbackOptions" :key="option.value" :value="option.value">
            {{ option.label }}
          </option>
        </select>
      </div>

      <Field id="settings-language" :label="t('library.language')" required>
        <template #default="{ id, describedBy, invalid }">
          <AppInput
            :id="id"
            v-model="language"
            data-testid="settings-language"
            :described-by="describedBy"
            :invalid="invalid"
          />
        </template>
      </Field>

      <label class="settings__check">
        <input
          id="settings-auto-execute"
          v-model="autoExecute"
          data-testid="settings-auto-execute"
          type="checkbox"
        />
        <span>{{ t("library.autoExecute") }}</span>
      </label>
      <p class="settings__note">{{ t("library.autoExecuteNote") }}</p>

      <div class="settings__actions">
        <AppButton type="button" @click="close">{{ t("common.cancel") }}</AppButton>
        <AppButton
          data-testid="settings-save"
          type="button"
          variant="primary"
          :loading="submitting"
          @click="save"
        >
          {{ t("common.save") }}
        </AppButton>
      </div>
    </form>
  </Drawer>
</template>

<style scoped>
.settings,
.settings__field {
  display: grid;
  gap: var(--space-4);
}

.settings__field {
  gap: var(--space-2);
}

.settings__label {
  font-size: var(--text-sm);
  font-weight: var(--weight-medium);
}

.settings__select {
  height: var(--control);
  padding: 0 var(--space-2);
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-1);
  background: var(--surface-2);
  color: var(--text);
}

.settings__check {
  display: inline-flex;
  align-items: center;
  gap: var(--space-2);
  font-size: var(--text-sm);
}

.settings__note,
.settings__error {
  color: var(--text-muted);
  font-size: var(--text-xs);
}

.settings__error {
  color: var(--danger);
  font-size: var(--text-sm);
}

.settings__actions {
  display: flex;
  justify-content: flex-end;
  gap: var(--space-3);
  padding-top: var(--space-3);
  border-top: 1px solid var(--line);
}
</style>
