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
  <div class="cache-settings">
    <label class="cache-settings__label" for="cache-provider">
      {{ t("settings.cache.provider") }}
    </label>
    <div class="cache-settings__row">
      <select
        id="cache-provider"
        v-model="scope"
        data-testid="cache-provider"
        class="cache-settings__select select select-sm"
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
    <p v-if="cleared !== null" class="cache-settings__result" role="status">
      {{ t("settings.cache.cleared", { count: cleared }) }}
    </p>
    <p v-if="error" class="cache-settings__error" role="alert">{{ error }}</p>
    <p class="cache-settings__note">{{ t("settings.cache.note") }}</p>
  </div>
</template>

<style scoped>
.cache-settings {
  display: grid;
  gap: var(--space-2);
  max-width: 640px;
}

.cache-settings__label {
  font-size: var(--text-sm);
  font-weight: var(--weight-medium);
}

.cache-settings__row {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
}

.cache-settings__select {
  height: var(--control);
  padding: 0 var(--space-2);
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-1);
  background: var(--surface-1);
  color: var(--text);
}

.cache-settings__result {
  color: var(--info);
  font-size: var(--text-sm);
}

.cache-settings__error {
  color: var(--danger);
  font-size: var(--text-sm);
}

.cache-settings__note {
  color: var(--text-muted);
  font-size: var(--text-xs);
}
@media (max-width: 639px) {
  .cache-settings__select {
    min-height: 44px;
  }
}
</style>
