<script setup lang="ts">
import { ref } from "vue";
import { useI18n } from "vue-i18n";
import { useRouter } from "vue-router";
import { changePassword } from "@/api/auth";
import { normalizeError } from "@/api/normalize";
import AppButton from "@/components/base/AppButton.vue";
import AppInput from "@/components/base/AppInput.vue";
import Banner from "@/components/base/Banner.vue";
import Field from "@/components/base/Field.vue";
import { translateError } from "@/i18n/errors";
import { useSessionStore } from "@/stores/session";
import { useToastStore } from "@/stores/toast";

const { t } = useI18n();
const translate = (key: string): string => t(key);
const router = useRouter();
const session = useSessionStore();
const toast = useToastStore();

const currentPassword = ref("");
const newPassword = ref("");
const confirmPassword = ref("");
const currentError = ref("");
const newError = ref("");
const confirmError = ref("");
const formError = ref("");
const successMessage = ref("");
const submitting = ref(false);

function resetErrors(): void {
  currentError.value = "";
  newError.value = "";
  confirmError.value = "";
  formError.value = "";
}

function validate(): boolean {
  resetErrors();
  successMessage.value = "";
  currentError.value = currentPassword.value
    ? ""
    : t("settings.account.currentPasswordRequired");
  newError.value =
    newPassword.value.length >= 8 ? "" : t("settings.account.passwordTooShort");
  confirmError.value =
    newPassword.value === confirmPassword.value
      ? ""
      : t("settings.account.passwordMismatch");
  return !currentError.value && !newError.value && !confirmError.value;
}

async function submit(): Promise<void> {
  if (submitting.value || !validate()) return;
  submitting.value = true;
  try {
    await changePassword(currentPassword.value, newPassword.value);
    currentPassword.value = "";
    newPassword.value = "";
    confirmPassword.value = "";
    resetErrors();
    successMessage.value = t("settings.account.passwordChanged");
    toast.push("success", t("settings.account.passwordChanged"));
  } catch (error) {
    const appError = normalizeError(error);
    formError.value = translateError(translate, appError.code, appError.message);
  } finally {
    submitting.value = false;
  }
}

async function logout(): Promise<void> {
  await session.logout();
  await router.push({ name: "login" });
}
</script>

<template>
  <div class="account-settings">
    <Banner v-if="session.authDisabled" tone="warning">
      <strong>{{ t("settings.system.authDisabled") }}</strong>
      {{ t("settings.system.authDisabledBody") }}
    </Banner>

    <dl class="account-settings__facts">
      <div>
        <dt>{{ t("settings.account.username") }}</dt>
        <dd data-testid="settings-username">{{ session.user?.username ?? "—" }}</dd>
      </div>
    </dl>

    <form class="account-settings__form" @submit.prevent="submit">
      <h3 class="account-settings__title">{{ t("settings.account.passwordTitle") }}</h3>
      <p class="account-settings__hint">{{ t("settings.account.passwordHint") }}</p>
      <p v-if="formError" class="account-settings__error" role="alert">{{ formError }}</p>
      <p v-if="successMessage" class="account-settings__success" role="status">
        {{ successMessage }}
      </p>

      <Field
        id="password-current"
        :label="t('settings.account.currentPassword')"
        :error="currentError"
        required
      >
        <template #default="{ id, describedBy, invalid }">
          <AppInput
            :id="id"
            v-model="currentPassword"
            data-testid="password-current"
            type="password"
            autocomplete="current-password"
            :described-by="describedBy"
            :invalid="invalid"
          />
        </template>
      </Field>

      <Field
        id="password-new"
        :label="t('settings.account.newPassword')"
        :error="newError"
        required
      >
        <template #default="{ id, describedBy, invalid }">
          <AppInput
            :id="id"
            v-model="newPassword"
            data-testid="password-new"
            type="password"
            autocomplete="new-password"
            :described-by="describedBy"
            :invalid="invalid"
          />
        </template>
      </Field>

      <Field
        id="password-confirm"
        :label="t('settings.account.confirmPassword')"
        :error="confirmError"
        required
      >
        <template #default="{ id, describedBy, invalid }">
          <AppInput
            :id="id"
            v-model="confirmPassword"
            data-testid="password-confirm"
            type="password"
            autocomplete="new-password"
            :described-by="describedBy"
            :invalid="invalid"
          />
        </template>
      </Field>

      <div class="account-settings__actions">
        <AppButton
          data-testid="password-submit"
          type="button"
          variant="primary"
          :loading="submitting"
          @click="submit"
        >
          {{ t("settings.account.changePassword") }}
        </AppButton>
        <AppButton
          v-if="!session.authDisabled"
          data-testid="settings-logout"
          type="button"
          @click="logout"
        >
          {{ t("settings.account.logout") }}
        </AppButton>
      </div>
    </form>
  </div>
</template>

<style scoped>
.account-settings,
.account-settings__form {
  display: grid;
  gap: var(--space-4);
}

.account-settings__facts {
  display: flex;
  gap: var(--space-5);
  margin: 0;
}

.account-settings__facts dt {
  color: var(--text-muted);
  font-size: var(--text-xs);
}

.account-settings__facts dd {
  margin: 0;
  font-size: var(--text-md);
}

.account-settings__form {
  max-width: 420px;
  padding-top: var(--space-3);
  border-top: 1px solid var(--line);
}

.account-settings__title {
  font-size: var(--text-md);
  font-weight: var(--weight-semibold);
}

.account-settings__hint {
  color: var(--text-muted);
  font-size: var(--text-xs);
}

.account-settings__error {
  color: var(--danger);
  font-size: var(--text-sm);
}

.account-settings__success {
  color: var(--info);
  font-size: var(--text-sm);
}

.account-settings__actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-3);
}
</style>
