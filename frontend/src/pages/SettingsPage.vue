<script setup lang="ts">
import { computed } from "vue";
import { useI18n } from "vue-i18n";
import { useQuery, useQueryClient } from "@tanstack/vue-query";
import { getAuthStatus } from "@/api/auth";
import { normalizeError } from "@/api/normalize";
import { getSettings } from "@/api/settings";
import { getHealth } from "@/api/system";
import { queryKeys } from "@/api/query-keys";
import AccountSettings from "@/components/settings/AccountSettings.vue";
import AppearanceSettings from "@/components/settings/AppearanceSettings.vue";
import CacheSettings from "@/components/settings/CacheSettings.vue";
import ProviderSettingsForm from "@/components/settings/ProviderSettingsForm.vue";
import ProxySettingsForm from "@/components/settings/ProxySettingsForm.vue";
import SettingsSection from "@/components/settings/SettingsSection.vue";
import SystemSettings from "@/components/settings/SystemSettings.vue";
import ErrorState from "@/components/base/ErrorState.vue";
import type { Settings } from "@/domain/settings";

const { t } = useI18n();
const queryClient = useQueryClient();

const settingsQuery = useQuery({
  queryKey: queryKeys.settings,
  queryFn: getSettings,
  retry: false,
  staleTime: 30_000,
});

const healthQuery = useQuery({
  queryKey: queryKeys.health,
  queryFn: getHealth,
  retry: false,
  staleTime: 15_000,
});

const authStatusQuery = useQuery({
  queryKey: queryKeys.authStatus,
  queryFn: getAuthStatus,
  retry: false,
  staleTime: 60_000,
});

const healthError = computed(() =>
  healthQuery.error.value ? normalizeError(healthQuery.error.value) : null,
);

const settings = computed<Settings | null>(() => settingsQuery.data.value ?? null);
const settingsError = computed(() =>
  settingsQuery.error.value ? normalizeError(settingsQuery.error.value) : null,
);

const settingsSections = [
  { id: "account", labelKey: "settings.sections.account" },
  { id: "providers", labelKey: "settings.sections.providers" },
  { id: "proxy", labelKey: "settings.sections.proxy" },
  { id: "cache", labelKey: "settings.sections.cache" },
  { id: "appearance", labelKey: "settings.sections.appearance" },
  { id: "system", labelKey: "settings.sections.system" },
  { id: "about", labelKey: "settings.sections.about" },
];

function onSettingsSaved(saved: Settings): void {
  queryClient.setQueryData(queryKeys.settings, saved);
}
</script>

<template>
  <div
    class="settings-page mx-auto grid max-w-[960px] gap-5 px-6 pt-6 pb-12"
    data-testid="settings-page"
  >
    <header class="grid gap-2">
      <h1 class="text-[32px]">{{ t("settings.title") }}</h1>
      <p class="max-w-[62ch] text-sm text-muted">{{ t("settings.description") }}</p>
    </header>

    <nav data-testid="settings-nav" class="overflow-x-auto">
      <ul class="menu menu-horizontal gap-1 rounded-xs border border-line bg-base-200 p-1">
        <li v-for="section in settingsSections" :key="section.id">
          <a :href="`#${section.id}`" class="text-xs">{{ t(section.labelKey) }}</a>
        </li>
      </ul>
    </nav>

    <SettingsSection id="account" :title="t('settings.sections.account')">
      <AccountSettings />
    </SettingsSection>

    <SettingsSection id="providers" :title="t('settings.sections.providers')">
      <ProviderSettingsForm v-if="settings" :settings="settings" @saved="onSettingsSaved" />
      <ErrorState
        v-else-if="settingsError"
        :code="settingsError.code"
        :title="t('settings.loadError')"
        :message="settingsError.message"
        retryable
        @retry="settingsQuery.refetch()"
      />
      <p v-else class="text-sm text-muted">{{ t("settings.loading") }}</p>
    </SettingsSection>

    <SettingsSection id="proxy" :title="t('settings.sections.proxy')">
      <ProxySettingsForm v-if="settings" :settings="settings" @saved="onSettingsSaved" />
      <ErrorState
        v-else-if="settingsError"
        :code="settingsError.code"
        :title="t('settings.loadError')"
        :message="settingsError.message"
        retryable
        @retry="settingsQuery.refetch()"
      />
      <p v-else class="text-sm text-muted">{{ t("settings.loading") }}</p>
    </SettingsSection>

    <SettingsSection id="cache" :title="t('settings.sections.cache')">
      <CacheSettings />
    </SettingsSection>

    <SettingsSection id="appearance" :title="t('settings.sections.appearance')">
      <AppearanceSettings />
    </SettingsSection>

    <SettingsSection id="system" :title="t('settings.sections.system')">
      <SystemSettings
        :status="healthQuery.data.value ?? null"
        :loading="healthQuery.isPending.value"
        :error="healthError"
        :auth-status="authStatusQuery.data.value ?? null"
        :auth-loading="authStatusQuery.isPending.value"
        @refresh="healthQuery.refetch()"
      />
    </SettingsSection>

    <SettingsSection id="about" :title="t('settings.sections.about')">
      <p class="max-w-[72ch] text-sm">{{ t("settings.about.body") }}</p>
      <p class="max-w-[72ch] text-xs text-muted">
        {{ t("settings.about.license") }}
      </p>
    </SettingsSection>
  </div>
</template>
