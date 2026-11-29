<script setup lang="ts">
import { computed, onBeforeUnmount, reactive, ref } from "vue";
import { useI18n } from "vue-i18n";
import { useRoute, useRouter } from "vue-router";
import { normalizeError } from "@/api/normalize";
import AlertBanner from "@/components/base/AlertBanner.vue";
import AppButton from "@/components/base/AppButton.vue";
import AppInput from "@/components/base/AppInput.vue";
import Banner from "@/components/base/Banner.vue";
import Field from "@/components/base/Field.vue";
import { translateError } from "@/i18n/errors";
import { RATE_LIMIT_COOLDOWN_MS } from "@/pages/login-rate-limit";
import { safeReturnTo } from "@/router/return-to";
import { useSessionStore } from "@/stores/session";

const { t } = useI18n();
const translate = (key: string): string => t(key);
const route = useRoute();
const router = useRouter();
const session = useSessionStore();

const username = ref("");
const password = ref("");
const submitting = ref(false);
const formError = ref("");
const fieldErrors = reactive({ username: "", password: "" });
const cooldownSeconds = ref(0);
const isRateLimited = computed(() => cooldownSeconds.value > 0);

let cooldownTimer: ReturnType<typeof setInterval> | null = null;

function stopCooldown(): void {
  if (cooldownTimer !== null) {
    clearInterval(cooldownTimer);
    cooldownTimer = null;
  }
  cooldownSeconds.value = 0;
}

function startCooldown(): void {
  stopCooldown();
  cooldownSeconds.value = Math.ceil(RATE_LIMIT_COOLDOWN_MS / 1000);
  cooldownTimer = setInterval(() => {
    cooldownSeconds.value -= 1;
    if (cooldownSeconds.value <= 0) stopCooldown();
  }, 1000);
}

function validate(): boolean {
  fieldErrors.username = username.value.trim() ? "" : t("auth.usernameRequired");
  fieldErrors.password = password.value ? "" : t("auth.passwordRequired");
  return !fieldErrors.username && !fieldErrors.password;
}

async function onSubmit(): Promise<void> {
  if (isRateLimited.value || submitting.value) return;
  formError.value = "";
  if (!validate()) return;

  submitting.value = true;
  try {
    await session.login(username.value, password.value);
    await router.replace(safeReturnTo(route.query.returnTo));
  } catch (error) {
    const appError = normalizeError(error);
    if (appError.code === 42901 || appError.httpStatus === 429) {
      startCooldown();
      formError.value = t("auth.rateLimited");
    } else if (appError.code === 40101) {
      formError.value = appError.message;
    } else {
      formError.value = translateError(translate, appError.code, appError.message);
    }
  } finally {
    submitting.value = false;
  }
}

onBeforeUnmount(stopCooldown);
</script>

<template>
  <main class="auth-page console-grid">
    <div class="auth-card" data-testid="auth-panel">
      <h1 class="uppercase tracking-[0.06em]">{{ t("auth.loginTitle") }}</h1>
      <Banner v-if="route.query.initialized === '1'" tone="info">
        {{ t("auth.alreadyInitialized") }}
      </Banner>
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
              autocomplete="current-password"
              :described-by="describedBy"
              :invalid="invalid"
            />
          </template>
        </Field>
        <p v-if="isRateLimited" class="text-xs text-muted">
          {{ t("auth.rateLimitedCountdown", { seconds: cooldownSeconds }) }}
        </p>
        <AppButton type="submit" variant="primary" :loading="submitting" :disabled="isRateLimited">
          {{ t("auth.loginAction") }}
        </AppButton>
      </form>
    </div>
  </main>
</template>
