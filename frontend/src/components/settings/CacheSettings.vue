<script setup lang="ts">
import { ref } from "vue";
import { useI18n } from "vue-i18n";
import { clearProviderCache, type CacheProvider } from "@/api/cache";
import { normalizeError } from "@/api/normalize";
import AppButton from "@/components/base/AppButton.vue";
import { translateError } from "@/i18n/errors";

type CacheScope = "all" | CacheProvider;

const { t } = useI18n();
const translate = (key: string): string => t(key);

const scope = ref<CacheScope>("all");
const clearing = ref(false);
const cleared = ref<number | null>(null);
const error = ref("");

async function clear(): Promise<void> {
  if (clearing.value) return;
  clearing.value = true;
  cleared.value = null;
  error.value = "";
  try {
    const result = await clearProviderCache(scope.value === "all" ? undefined : scope.value);
    cleared.value = result;
  } catch (cause) {
    const appError = normalizeError(cause);
    error.value = translateError(translate, appError.code, appError.message);
  } finally {
    clearing.value = false;
  }
}
</script>

<template>
  <div class="grid max-w-[640px] gap-2">
    <label class="text-sm font-medium" for="cache-provider">
      {{ t("settings.cache.provider") }}
    </label>
    <div class="flex flex-wrap gap-2">
      <select
        id="cache-provider"
        v-model="scope"
        data-testid="cache-provider"
        class="select select-sm max-sm:min-h-11"
      >
        <option value="all">{{ t("settings.cache.all") }}</option>
        <option value="tmdb">{{ t("settings.cache.tmdb") }}</option>
        <option value="bangumi">{{ t("settings.cache.bangumi") }}</option>
      </select>
      <AppButton
        data-testid="cache-clear"
        type="button"
        :loading="clearing"
        :disabled="clearing"
        @click="clear"
      >
        {{ t("settings.cache.clear") }}
      </AppButton>
    </div>
    <p v-if="cleared !== null" class="text-sm text-info" role="status">
      {{ t("settings.cache.cleared", { count: cleared }) }}
    </p>
    <p v-if="error" class="text-sm text-error" role="alert">{{ error }}</p>
    <p class="text-xs text-muted">{{ t("settings.cache.note") }}</p>
  </div>
</template>

