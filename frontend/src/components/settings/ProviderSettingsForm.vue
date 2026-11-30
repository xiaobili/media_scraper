<script setup lang="ts">
import { ref, watch } from "vue";
import { useI18n } from "vue-i18n";
import { normalizeError } from "@/api/normalize";
import { updateSettings } from "@/api/settings";
import AppButton from "@/components/base/AppButton.vue";
import AppInput from "@/components/base/AppInput.vue";
import Field from "@/components/base/Field.vue";
import SecretField from "@/components/settings/SecretField.vue";
import type { Settings } from "@/domain/settings";
import { translateError } from "@/i18n/errors";
import { diffSettings, draftFromSettings, type SettingsDraft } from "@/lib/settings";
import { useToastStore } from "@/stores/toast";

const props = defineProps<{ settings: Settings }>();
const emit = defineEmits<{ saved: [settings: Settings] }>();

const { t } = useI18n();
const translate = (key: string): string => t(key);
const toast = useToastStore();

const baseline = ref<Settings>(props.settings);
const draft = ref<SettingsDraft>(draftFromSettings(baseline.value));
const formError = ref("");
const userAgentError = ref("");
const submitting = ref(false);

function isDirty(): boolean {
  return Object.keys(diffSettings(baseline.value, draft.value)).length > 0;
}

watch(
  () => props.settings,
  (value) => {
    if (isDirty()) return;
    draft.value = draftFromSettings(value);
    baseline.value = value;
    formError.value = "";
    userAgentError.value = "";
  },
  { deep: true },
);

async function save(): Promise<void> {
  if (submitting.value) return;
  userAgentError.value = draft.value.bangumiUserAgent.trim()
    ? ""
    : t("settings.providers.userAgentRequired");
  if (userAgentError.value) return;

  const changes = diffSettings(props.settings, draft.value);
  if (Object.keys(changes).length === 0) {
    emit("saved", props.settings);
    return;
  }

  submitting.value = true;
  formError.value = "";
  try {
    const saved = await updateSettings(changes);
    draft.value = draftFromSettings(saved);
    baseline.value = saved;
    emit("saved", saved);
    toast.push("success", t("settings.providers.saved"));
  } catch (error) {
    const appError = normalizeError(error);
    formError.value = translateError(translate, appError.code, appError.message);
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <form class="grid max-w-[640px] gap-4" @submit.prevent="save">
    <p class="text-xs text-muted">{{ t("settings.providers.secretHint") }}</p>
    <p class="text-xs text-muted">{{ t("settings.providers.envHint") }}</p>
    <p v-if="formError" class="text-sm text-error" role="alert">{{ formError }}</p>

    <fieldset class="m-0 grid gap-3 border-0 border-t border-line pt-3">
      <legend class="p-0 text-base font-semibold text-base-content">
        {{ t("settings.providers.tmdb") }}
      </legend>
      <SecretField
        id="tmdb-api-key"
        v-model="draft.tmdbApiKey"
        :label="t('settings.providers.tmdbApiKey')"
        :configured="props.settings.tmdb.api_key_configured"
      />
      <SecretField
        id="tmdb-bearer"
        v-model="draft.tmdbBearerToken"
        :label="t('settings.providers.tmdbBearer')"
        :configured="props.settings.tmdb.bearer_token_configured"
      />
      <Field id="tmdb-base-url" :label="t('settings.providers.tmdbBaseUrl')">
        <template #default="{ id, describedBy, invalid }">
          <AppInput
            :id="id"
            v-model="draft.tmdbBaseUrl"
            data-testid="tmdb-base-url"
            :described-by="describedBy"
            :invalid="invalid"
          />
        </template>
      </Field>
      <Field id="tmdb-language" :label="t('settings.providers.tmdbLanguage')">
        <template #default="{ id, describedBy, invalid }">
          <AppInput
            :id="id"
            v-model="draft.tmdbLanguage"
            data-testid="tmdb-language"
            :described-by="describedBy"
            :invalid="invalid"
          />
        </template>
      </Field>
      <Field id="tmdb-fallback-language" :label="t('settings.providers.tmdbFallbackLanguage')">
        <template #default="{ id, describedBy, invalid }">
          <AppInput
            :id="id"
            v-model="draft.tmdbFallbackLanguage"
            data-testid="tmdb-fallback-language"
            :described-by="describedBy"
            :invalid="invalid"
          />
        </template>
      </Field>
    </fieldset>

    <fieldset class="m-0 grid gap-3 border-0 border-t border-line pt-3">
      <legend class="p-0 text-base font-semibold text-base-content">
        {{ t("settings.providers.bangumi") }}
      </legend>
      <SecretField
        id="bangumi-access-token"
        v-model="draft.bangumiAccessToken"
        :label="t('settings.providers.bangumiToken')"
        :configured="props.settings.bangumi.access_token_configured"
      />
      <Field
        id="bangumi-user-agent"
        :label="t('settings.providers.bangumiUserAgent')"
        :error="userAgentError"
      >
        <template #default="{ id, describedBy, invalid }">
          <AppInput
            :id="id"
            v-model="draft.bangumiUserAgent"
            data-testid="bangumi-user-agent"
            :described-by="describedBy"
            :invalid="invalid"
          />
        </template>
      </Field>
      <Field id="bangumi-base-url" :label="t('settings.providers.bangumiBaseUrl')">
        <template #default="{ id, describedBy, invalid }">
          <AppInput
            :id="id"
            v-model="draft.bangumiBaseUrl"
            data-testid="bangumi-base-url"
            :described-by="describedBy"
            :invalid="invalid"
          />
        </template>
      </Field>
    </fieldset>

    <div class="flex justify-end">
      <AppButton
        data-testid="providers-save"
        type="button"
        variant="primary"
        :loading="submitting"
        @click="save"
      >
        {{ t("settings.providers.save") }}
      </AppButton>
    </div>
  </form>
</template>
