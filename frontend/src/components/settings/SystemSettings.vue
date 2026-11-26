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
  <div class="system-settings">
    <div class="system-settings__row" data-testid="settings-health">
      <span class="system-settings__label">{{ t("settings.system.health") }}</span>
      <p v-if="loading" class="system-settings__value">{{ t("common.loading") }}</p>
      <ErrorState
        v-else-if="error"
        :code="error.code"
        :title="t('settings.system.health')"
        :message="error.message"
      />
      <p
        v-else
        class="system-settings__value"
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

    <div class="system-settings__row">
      <span class="system-settings__label">{{ t("settings.system.version") }}</span>
      <p class="system-settings__value">
        {{ authLoading ? t("common.loading") : (authStatus?.version ?? "—") }}
      </p>
    </div>

    <div class="system-settings__row">
      <span class="system-settings__label">{{ t("settings.system.auth") }}</span>
      <p class="system-settings__value">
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

<style scoped>
.system-settings {
  display: grid;
  gap: var(--space-3);
  max-width: 640px;
}

.system-settings__row {
  display: grid;
  grid-template-columns: 120px minmax(0, 1fr) auto;
  align-items: center;
  gap: var(--space-3);
}

.system-settings__label {
  color: var(--text-muted);
  font-size: var(--text-sm);
}

.system-settings__value {
  margin: 0;
  font-size: var(--text-sm);
}

.system-settings__value[data-tone="ok"] {
  color: var(--success, var(--text));
}

.system-settings__value[data-tone="danger"] {
  color: var(--danger);
}

@media (max-width: 639px) {
  .system-settings__row {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
