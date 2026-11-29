<script setup lang="ts">
import { reactive, ref } from "vue";
import { useI18n } from "vue-i18n";
import { useRoute, useRouter } from "vue-router";
import { normalizeError } from "@/api/normalize";
import AlertBanner from "@/components/base/AlertBanner.vue";
import AppButton from "@/components/base/AppButton.vue";
import AppInput from "@/components/base/AppInput.vue";
import Banner from "@/components/base/Banner.vue";
import Field from "@/components/base/Field.vue";
import { translateError } from "@/i18n/errors";
import { safeReturnTo } from "@/router/return-to";
import { useSessionStore } from "@/stores/session";

const { t } = useI18n();
const translate = (key: string): string => t(key);
const route = useRoute();
const router = useRouter();
const session = useSessionStore();

const username = ref("");
const password = ref("");
const confirmPassword = ref("");
const submitting = ref(false);
const formError = ref("");
const fieldErrors = reactive({ username: "", password: "", confirmPassword: "" });

function validate(): boolean {
  fieldErrors.username = username.value.trim() ? "" : t("auth.usernameRequired");
  fieldErrors.password = password.value.length >= 8 ? "" : t("auth.passwordTooShort");
  fieldErrors.confirmPassword =
    password.value === confirmPassword.value ? "" : t("auth.passwordMismatch");
  return !fieldErrors.username && !fieldErrors.password && !fieldErrors.confirmPassword;
}

async function onSubmit(): Promise<void> {
  if (submitting.value) return;
  formError.value = "";
  if (!validate()) return;

  submitting.value = true;
  try {
    await session.setup(username.value, password.value);
    await router.replace(safeReturnTo(route.query.returnTo));
  } catch (error) {
    const appError = normalizeError(error);
    if (appError.code === 40901) {
      // Another client initialized the system after this tab booted. Move the
      // session out of "setup" mode, otherwise the guard bounces /login back.
      session.clear();
      await router.replace({ name: "login", query: { initialized: "1" } });
      return;
    }
    formError.value = translateError(translate, appError.code, appError.message);
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <main class="auth-page console-grid">
    <div class="auth-card" data-testid="auth-panel">
      <h1 class="uppercase tracking-[0.06em]">{{ t("auth.setupTitle") }}</h1>
      <form class="auth-form" novalidate @submit.prevent="onSubmit">
        <AlertBanner v-if="formError" tone="danger">{{ formError }}</AlertBanner>
        <Field id="username" :label="t('auth.username')" :error="fieldErrors.username" required>
          <template #default="{ id, describedBy, invalid }">
            <AppInput
              :id="id"
              v-model="username"
              autocomplete="username"
              :described-by="describedBy"
              :invalid="invalid"
              autofocus
            />
          </template>
        </Field>
        <Field id="password" :label="t('auth.password')" :error="fieldErrors.password" required>
          <template #default="{ id, describedBy, invalid }">
            <AppInput
              :id="id"
              v-model="password"
              type="password"
              autocomplete="new-password"
              :described-by="describedBy"
              :invalid="invalid"
            />
          </template>
        </Field>
        <Field
          id="confirmPassword"
          :label="t('auth.confirmPassword')"
          :error="fieldErrors.confirmPassword"
          required
        >
          <template #default="{ id, describedBy, invalid }">
            <AppInput
              :id="id"
              v-model="confirmPassword"
              type="password"
              autocomplete="new-password"
              :described-by="describedBy"
              :invalid="invalid"
            />
          </template>
        </Field>
        <AppButton type="submit" variant="primary" :loading="submitting">
          {{ t("auth.setupAction") }}
        </AppButton>
        <Banner tone="warning">{{ t("auth.secretKeyWarning") }}</Banner>
      </form>
    </div>
  </main>
</template>
