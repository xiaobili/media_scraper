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
  },
  { deep: true },
);

async function save(): Promise<void> {
  if (submitting.value) return;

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
    <p class="text-xs text-muted">{{ t("settings.proxy.note") }}</p>
    <p v-if="formError" class="text-sm text-error" role="alert">{{ formError }}</p>

    <SecretField
      id="http-proxy"
      v-model="draft.httpProxy"
      :label="t('settings.proxy.httpProxy')"
      :configured="props.settings.proxy.http_proxy_configured"
    />

    <Field id="no-proxy" :label="t('settings.proxy.noProxy')">
      <template #default="{ id, describedBy, invalid }">
        <AppInput
          :id="id"
          v-model="draft.noProxy"
          data-testid="no-proxy"
          :described-by="describedBy"
          :invalid="invalid"
        />
      </template>
    </Field>

    <div class="flex justify-end">
      <AppButton
        data-testid="proxy-save"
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

