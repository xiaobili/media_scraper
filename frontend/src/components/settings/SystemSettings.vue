<script setup lang="ts">
import { useI18n } from "vue-i18n";
import type { AuthStatus } from "@/api/auth";
import type { AppError } from "@/api/normalize";
import AppButton from "@/components/base/AppButton.vue";
import Banner from "@/components/base/Banner.vue";
import ErrorState from "@/components/base/ErrorState.vue";
import type { HealthStatus } from "@/domain/health";

defineProps<{
  status: HealthStatus | null;
  loading: boolean;
  error: AppError | null;
  authStatus: AuthStatus | null;
  authLoading: boolean;
}>();

const emit = defineEmits<{ refresh: [] }>();
const { t } = useI18n();
</script>

<template>
  <div class="grid max-w-[640px] gap-3">
    <div
      class="grid grid-cols-[120px_minmax(0,1fr)_auto] items-center gap-3 max-sm:grid-cols-1"
      data-testid="settings-health"
    >
      <span class="text-sm text-muted">{{ t("settings.system.health") }}</span>
      <p
        v-if="loading"
        class="m-0 text-sm data-[tone=ok]:text-success data-[tone=danger]:text-error"
      >
        {{ t("common.loading") }}
      </p>
      <ErrorState
        v-else-if="error"
        :code="error.code"
        :title="t('settings.system.health')"
        :message="error.message"
      />
      <p
        v-else
        class="m-0 text-sm data-[tone=ok]:text-success data-[tone=danger]:text-error"
        :data-tone="status?.status === 'ok' ? 'ok' : 'danger'"
      >
        {{
          status?.status === "ok"
            ? t("settings.system.healthOk")
            : t("settings.system.healthDegraded")
        }}
      </p>
      <AppButton data-testid="settings-health-refresh" @click="emit('refresh')">
        {{ t("settings.system.refresh") }}
      </AppButton>
    </div>

    <div class="grid grid-cols-[120px_minmax(0,1fr)_auto] items-center gap-3 max-sm:grid-cols-1">
      <span class="text-sm text-muted">{{ t("settings.system.version") }}</span>
      <p class="m-0 text-sm data-[tone=ok]:text-success data-[tone=danger]:text-error">
        {{ authLoading ? t("common.loading") : (authStatus?.version ?? "—") }}
      </p>
    </div>

    <div class="grid grid-cols-[120px_minmax(0,1fr)_auto] items-center gap-3 max-sm:grid-cols-1">
      <span class="text-sm text-muted">{{ t("settings.system.auth") }}</span>
      <p class="m-0 text-sm data-[tone=ok]:text-success data-[tone=danger]:text-error">
        {{
          authLoading
            ? t("common.loading")
            : authStatus?.auth_disabled
              ? t("settings.system.authDisabled")
              : t("settings.system.authEnabled")
        }}
      </p>
    </div>

    <Banner v-if="authStatus?.auth_disabled" tone="warning">
      <strong>{{ t("settings.system.authDisabled") }}</strong>
      {{ t("settings.system.authDisabledBody") }}
    </Banner>
  </div>
</template>
