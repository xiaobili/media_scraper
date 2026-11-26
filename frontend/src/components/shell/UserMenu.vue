<script setup lang="ts">
import { ref } from "vue";
import { useI18n } from "vue-i18n";
import { RouterLink, useRouter } from "vue-router";
import { normalizeError } from "@/api/normalize";
import { translateError } from "@/i18n/errors";
import { useSessionStore } from "@/stores/session";

const { t } = useI18n();
const translate = (key: string): string => t(key);
const router = useRouter();
const session = useSessionStore();

const error = ref("");
const loggingOut = ref(false);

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
  <details class="user-menu">
    <summary class="user-menu__summary">{{ session.user?.username ?? t("auth.logout") }}</summary>
    <div class="user-menu__panel">
      <RouterLink
        class="user-menu__settings"
        data-testid="user-settings"
        :to="{ name: 'settings' }"
      >
        {{ t("nav.settings") }}
      </RouterLink>
      <p v-if="error" class="user-menu__error" role="alert">{{ error }}</p>
      <button
        v-if="!session.authDisabled"
        type="button"
        class="user-menu__logout"
        data-testid="logout"
        :disabled="loggingOut"
        @click="logout"
      >
        {{ t("auth.logout") }}
      </button>
    </div>
  </details>
</template>

<style scoped>
.user-menu {
  position: relative;
}

.user-menu__summary {
  display: flex;
  align-items: center;
  min-height: var(--control);
  padding: 0 var(--space-3);
  border: 1px solid var(--line);
  border-radius: var(--radius-1);
  background: var(--surface-2);
  font-size: var(--text-sm);
  cursor: pointer;
  list-style: none;
}

.user-menu__summary::-webkit-details-marker {
  display: none;
}

.user-menu__panel {
  position: absolute;
  top: calc(100% + var(--space-2));
  right: 0;
  z-index: 20;
  display: grid;
  min-width: 180px;
  gap: var(--space-1);
  padding: var(--space-2);
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-1);
  background: var(--surface-2);
}

.user-menu__settings {
  padding: var(--space-2);
  color: var(--text-muted);
  font-size: var(--text-sm);
  text-decoration: none;
}

.user-menu__settings:hover {
  background: var(--surface-1);
  color: var(--text);
}

.user-menu__logout {
  min-height: var(--control);
  padding: 0 var(--space-2);
  border: 1px solid transparent;
  border-radius: var(--radius-1);
  background: transparent;
  color: var(--danger);
  text-align: left;
  cursor: pointer;
}

.user-menu__logout:hover:not(:disabled) {
  background: var(--surface-1);
}

.user-menu__logout:disabled {
  cursor: not-allowed;
  opacity: 0.6;
}

.user-menu__error {
  padding: 0 var(--space-2);
  color: var(--danger);
  font-size: var(--text-xs);
}
</style>
