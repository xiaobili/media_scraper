<script setup lang="ts">
import { computed } from "vue";
import { useI18n } from "vue-i18n";
import SegmentedControl from "@/components/base/SegmentedControl.vue";
import { useUiStore, type Density, type ThemePreference } from "@/stores/ui";

const { t } = useI18n();
const ui = useUiStore();

const themeOptions = computed(() => [
  { value: "system", label: t("settings.appearance.themeSystem") },
  { value: "dark", label: t("settings.appearance.themeDark") },
  { value: "light", label: t("settings.appearance.themeLight") },
]);

const densityOptions = computed(() => [
  { value: "compact", label: t("settings.appearance.densityCompact") },
  { value: "comfortable", label: t("settings.appearance.densityComfortable") },
]);

function onTheme(value: string): void {
  ui.setTheme(value as ThemePreference);
}

function onDensity(value: string): void {
  ui.setDensity(value as Density);
}
</script>

<template>
  <div class="appearance-settings">
    <div class="appearance-settings__row">
      <span class="appearance-settings__label">{{ t("settings.appearance.theme") }}</span>
      <SegmentedControl
        :model-value="ui.themePreference"
        :options="themeOptions"
        name="theme"
        test-id-prefix="theme"
        :label="t('settings.appearance.theme')"
        @update:model-value="onTheme"
      />
    </div>
    <div class="appearance-settings__row">
      <span class="appearance-settings__label">{{ t("settings.appearance.density") }}</span>
      <SegmentedControl
        :model-value="ui.density"
        :options="densityOptions"
        name="density"
        test-id-prefix="density"
        :label="t('settings.appearance.density')"
        @update:model-value="onDensity"
      />
    </div>
    <p class="appearance-settings__note">{{ t("settings.appearance.note") }}</p>
  </div>
</template>

<style scoped>
.appearance-settings {
  display: grid;
  gap: var(--space-3);
  max-width: 520px;
}

.appearance-settings__row {
  display: grid;
  grid-template-columns: 120px minmax(0, 1fr);
  align-items: center;
  gap: var(--space-3);
}

.appearance-settings__label {
  font-size: var(--text-sm);
  font-weight: var(--weight-medium);
}

.appearance-settings__note {
  color: var(--text-muted);
  font-size: var(--text-xs);
}
</style>
