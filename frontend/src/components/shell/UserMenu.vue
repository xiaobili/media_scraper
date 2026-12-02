<script setup lang="ts">
import { ref, watch } from "vue";
import { useI18n } from "vue-i18n";
import { RouterLink, useRoute, useRouter } from "vue-router";
import { normalizeError } from "@/api/normalize";
import { useDismissable } from "@/composables/useDismissable";
import { translateError } from "@/i18n/errors";
import { useSessionStore } from "@/stores/session";

const { t } = useI18n();
const translate = (key: string): string => t(key);
const router = useRouter();
const route = useRoute();
const session = useSessionStore();

const menu = ref<HTMLDetailsElement | null>(null);
const summary = ref<HTMLElement | null>(null);
const error = ref("");
const loggingOut = ref(false);

function closeMenu(focusTrigger = false): void {
  const element = menu.value;
  if (!element?.open) return;
  element.open = false;
  if (focusTrigger) summary.value?.focus();
}

useDismissable(
  menu,
  () => menu.value?.open ?? false,
  (reason) => closeMenu(reason === "escape"),
);

watch(
  () => route.fullPath,
  () => closeMenu(),
);

async function logout(): Promise<void> {
  if (loggingOut.value) return;
  loggingOut.value = true;
  error.value = "";
  try {
    await session.logout();
  } catch (cause) {
    const appError = normalizeError(cause);
    error.value = translateError(translate, appError.code, appError.message);
  } finally {
    loggingOut.value = false;
    await router.push({ name: "login" });
  }
}
</script>

<template>
  <details ref="menu" class="dropdown dropdown-end">
    <summary ref="summary" class="btn btn-ghost btn-sm">
      {{ session.user?.username ?? t("auth.logout") }}
    </summary>
    <ul class="dropdown-content menu z-30 mt-2 w-52 rounded-xs border border-line bg-base-200 p-2">
      <li>
        <RouterLink data-testid="user-settings" :to="{ name: 'settings' }">
          {{ t("nav.settings") }}
        </RouterLink>
      </li>
      <li v-if="error">
        <p class="px-2 py-1 text-xs text-error" role="alert">{{ error }}</p>
      </li>
      <li v-if="!session.authDisabled">
        <button
          type="button"
          data-testid="logout"
          class="text-error"
          :disabled="loggingOut"
          @click="logout"
        >
          {{ t("auth.logout") }}
        </button>
      </li>
    </ul>
  </details>
</template>
