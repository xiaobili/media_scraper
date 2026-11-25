<script setup lang="ts">
import { computed, reactive, ref, watch } from "vue";
import { useI18n } from "vue-i18n";
import { normalizeError } from "@/api/normalize";
import { createSource, updateSource } from "@/api/sources";
import AppButton from "@/components/base/AppButton.vue";
import AppInput from "@/components/base/AppInput.vue";
import Drawer from "@/components/base/Drawer.vue";
import Field from "@/components/base/Field.vue";
import SegmentedControl from "@/components/base/SegmentedControl.vue";
import {
  createSourceFormSchema,
  toSourcePayload,
  type AuthMode,
  type Source,
  type SourceForm,
} from "@/domain/source";
import { translateError } from "@/i18n/errors";

const props = defineProps<{ open: boolean; source?: Source }>();
const emit = defineEmits<{
  "update:open": [value: boolean];
  saved: [source: Source];
}>();

const { t } = useI18n();
const translate = (key: string): string => t(key);

interface FormState {
  name: string;
  type: "local" | "openlist";
  base_path: string;
  base_url: string;
  auth_mode: AuthMode;
  username: string;
  token: string;
  password: string;
}

type FieldKey = "name" | "base_path" | "base_url" | "auth_mode" | "token" | "username" | "password";

const BACKEND_FIELD_MESSAGES: Record<string, FieldKey[]> = {
  本地基础目录不存在或不是目录: ["base_path"],
  新的基础目录不再包含已有媒体库: ["base_path"],
  "OpenList base_url 必须是 http(s) 地址": ["base_url"],
  "token 模式必须提供 token": ["token"],
  "password 模式必须提供 username 与 password": ["username", "password"],
};

function emptyForm(): FormState {
  return {
    name: "",
    type: "local",
    base_path: "",
    base_url: "",
    auth_mode: "token",
    username: "",
    token: "",
    password: "",
  };
}

const form = reactive<FormState>(emptyForm());
const fieldErrors = reactive<Record<FieldKey, string>>({
  name: "",
  base_path: "",
  base_url: "",
  auth_mode: "",
  token: "",
  username: "",
  password: "",
});
const formError = ref("");
const submitting = ref(false);

function clearErrors(): void {
  for (const key of Object.keys(fieldErrors) as FieldKey[]) {
    fieldErrors[key] = "";
  }
  formError.value = "";
}

function resetFromSource(): void {
  Object.assign(form, emptyForm());
  clearErrors();
  if (props.source) {
    form.name = props.source.name;
    form.type = props.source.type;
    form.base_path = props.source.base_path ?? "";
    form.base_url = props.source.base_url ?? "";
    form.auth_mode = props.source.auth_mode ?? "token";
    form.username = props.source.username ?? "";
  }
}

watch(
  () => props.open,
  (open) => {
    if (open) resetFromSource();
  },
  { immediate: true },
);

const editing = computed(() => Boolean(props.source));
const title = computed(() => (editing.value ? t("source.editTitle") : t("source.createTitle")));
const typeOptions = computed(() => [
  { value: "local", label: t("source.typeLocal") },
  { value: "openlist", label: t("source.typeOpenlist") },
]);
const authOptions = computed(() => [
  { value: "token", label: t("source.authToken") },
  { value: "password", label: t("source.authPassword") },
]);
const secretHint = computed(() => (editing.value ? t("source.secretKeepHint") : undefined));
const showSecretConfigured = computed(() => editing.value && props.source?.type === "openlist");

function onTypeChange(value: string): void {
  form.type = value === "openlist" ? "openlist" : "local";
  form.base_path = "";
  form.base_url = "";
  form.username = "";
  form.token = "";
  form.password = "";
  form.auth_mode = "token";
  clearErrors();
}

function onAuthModeChange(value: string): void {
  form.auth_mode = value === "password" ? "password" : "token";
  form.username = "";
  form.token = "";
  form.password = "";
  clearErrors();
}

function close(): void {
  emit("update:open", false);
}

async function onSubmit(): Promise<void> {
  if (submitting.value) return;
  clearErrors();

  const schema = createSourceFormSchema({
    editing: editing.value,
    originalAuthMode: props.source?.auth_mode ?? undefined,
  });
  const parsed = schema.safeParse(form);
  if (!parsed.success) {
    for (const issue of parsed.error.issues) {
      const field = issue.path[0];
      if (typeof field === "string" && field in fieldErrors && !fieldErrors[field as FieldKey]) {
        fieldErrors[field as FieldKey] = t(issue.message);
      }
    }
    return;
  }

  submitting.value = true;
  try {
    if (props.source) {
      const payload = toSourcePayload(form as SourceForm, props.source);
      const saved = await updateSource(props.source.id, payload);
      emit("saved", saved);
    } else {
      const payload = toSourcePayload(form as SourceForm);
      const saved = await createSource(payload);
      emit("saved", saved);
    }
    emit("update:open", false);
  } catch (error) {
    const appError = normalizeError(error);
    const fields = BACKEND_FIELD_MESSAGES[appError.message];
    if (fields) {
      for (const field of fields) fieldErrors[field] = appError.message;
    } else {
      formError.value = translateError(translate, appError.code, appError.message);
    }
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <Drawer
    :open="open"
    :title="title"
    :description="t('source.description')"
    @update:open="emit('update:open', $event)"
  >
    <form class="source-form" @submit.prevent="onSubmit">
      <p v-if="formError" class="source-form__error" role="alert">{{ formError }}</p>

      <div class="source-form__field">
        <span class="source-form__label">{{ t("source.type") }}</span>
        <SegmentedControl
          data-testid="source-type"
          :model-value="form.type"
          :options="typeOptions"
          name="source-type"
          :label="t('source.type')"
          :disabled="editing"
          @update:model-value="onTypeChange"
        />
      </div>

      <Field id="source-name" :label="t('source.name')" :error="fieldErrors.name" required>
        <template #default="{ id, describedBy, invalid }">
          <AppInput
            :id="id"
            v-model="form.name"
            data-testid="source-name"
            :described-by="describedBy"
            :invalid="invalid"
            autofocus
          />
        </template>
      </Field>

      <template v-if="form.type === 'local'">
        <Field
          id="source-base-path"
          :label="t('source.basePath')"
          :hint="t('source.basePathHint')"
          :error="fieldErrors.base_path"
          required
        >
          <template #default="{ id, describedBy, invalid }">
            <AppInput
              :id="id"
              v-model="form.base_path"
              data-testid="source-base-path"
              mono
              :described-by="describedBy"
              :invalid="invalid"
            />
          </template>
        </Field>
      </template>

      <template v-else>
        <Field
          id="source-base-url"
          :label="t('source.baseUrl')"
          :error="fieldErrors.base_url"
          required
        >
          <template #default="{ id, describedBy, invalid }">
            <AppInput
              :id="id"
              v-model="form.base_url"
              data-testid="source-base-url"
              mono
              :described-by="describedBy"
              :invalid="invalid"
            />
          </template>
        </Field>

        <div class="source-form__field">
          <span class="source-form__label">{{ t("source.authMode") }}</span>
          <SegmentedControl
            data-testid="source-auth-mode"
            :model-value="form.auth_mode"
            :options="authOptions"
            name="source-auth-mode"
            :label="t('source.authMode')"
            @update:model-value="onAuthModeChange"
          />
          <p v-if="fieldErrors.auth_mode" class="source-form__error" role="alert">
            {{ fieldErrors.auth_mode }}
          </p>
        </div>

        <template v-if="form.auth_mode === 'token'">
          <Field
            id="source-token"
            :label="t('source.authToken')"
            :hint="secretHint"
            :error="fieldErrors.token"
            required
          >
            <template #default="{ id, describedBy, invalid }">
              <AppInput
                :id="id"
                v-model="form.token"
                data-testid="source-token"
                type="password"
                autocomplete="off"
                :described-by="describedBy"
                :invalid="invalid"
              />
            </template>
          </Field>
        </template>

        <template v-else>
          <Field
            id="source-username"
            :label="t('source.username')"
            :error="fieldErrors.username"
            required
          >
            <template #default="{ id, describedBy, invalid }">
              <AppInput
                :id="id"
                v-model="form.username"
                data-testid="source-username"
                autocomplete="username"
                :described-by="describedBy"
                :invalid="invalid"
              />
            </template>
          </Field>
          <Field
            id="source-password"
            :label="t('source.password')"
            :hint="secretHint"
            :error="fieldErrors.password"
            required
          >
            <template #default="{ id, describedBy, invalid }">
              <AppInput
                :id="id"
                v-model="form.password"
                data-testid="source-password"
                type="password"
                autocomplete="new-password"
                :described-by="describedBy"
                :invalid="invalid"
              />
            </template>
          </Field>
        </template>

        <p v-if="showSecretConfigured" class="source-form__configured">
          {{ t("source.secretConfigured") }} · {{ t("source.secretKeepHint") }}
        </p>
      </template>

      <div class="source-form__actions">
        <AppButton type="button" @click="close">{{ t("common.cancel") }}</AppButton>
        <AppButton type="submit" variant="primary" :loading="submitting">
          {{ t("common.save") }}
        </AppButton>
      </div>
    </form>
  </Drawer>
</template>

<style scoped>
.source-form {
  display: grid;
  gap: var(--space-4);
}

.source-form__field {
  display: grid;
  gap: var(--space-2);
}

.source-form__label {
  font-size: var(--text-sm);
  font-weight: var(--weight-medium);
}

.source-form__error {
  color: var(--danger);
  font-size: var(--text-sm);
}

.source-form__configured {
  color: var(--text-muted);
  font-size: var(--text-xs);
}

.source-form__actions {
  display: flex;
  justify-content: flex-end;
  gap: var(--space-3);
  padding-top: var(--space-3);
  border-top: 1px solid var(--line);
}
</style>
