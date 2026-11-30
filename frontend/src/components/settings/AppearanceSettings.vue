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
  <div class="grid max-w-[520px] gap-3">
    <div class="grid grid-cols-[120px_minmax(0,1fr)] items-center gap-3">
      <span class="text-sm font-medium">{{ t("settings.appearance.theme") }}</span>
      <SegmentedControl
        :model-value="ui.themePreference"
        :options="themeOptions"
        name="theme"
        test-id-prefix="theme"
        :label="t('settings.appearance.theme')"
        @update:model-value="onTheme"
      />
    </div>
    <div class="grid grid-cols-[120px_minmax(0,1fr)] items-center gap-3">
      <span class="text-sm font-medium">{{ t("settings.appearance.density") }}</span>
      <SegmentedControl
        :model-value="ui.density"
        :options="densityOptions"
        name="density"
        test-id-prefix="density"
        :label="t('settings.appearance.density')"
        @update:model-value="onDensity"
      />
    </div>
    <p class="text-xs text-muted">{{ t("settings.appearance.note") }}</p>
  </div>
</template>

