<script setup lang="ts">
import { ref } from "vue";
import { useI18n } from "vue-i18n";
import { useRoute, useRouter } from "vue-router";
import { safeReturnTo } from "@/router/return-to";
import { useSessionStore } from "@/stores/session";

const { t } = useI18n();
const route = useRoute();
const router = useRouter();
const session = useSessionStore();

const retrying = ref(false);
const error = ref("");

async function retry(): Promise<void> {
  retrying.value = true;
  error.value = "";
  try {
    await session.retry();
    if (session.mode === "authenticated") {
      await router.replace(safeReturnTo(route.query.returnTo));
    } else if (session.mode === "setup") {
      await router.replace({ name: "setup" });
    } else if (session.mode === "login") {
      await router.replace({ name: "login" });
    } else {
      error.value = t("errors.network");
    }
  } finally {
    retrying.value = false;
  }
}
</script>

<template>
  <main class="auth-page console-grid">
    <div class="grid max-w-[480px] gap-3 rounded-xs border border-line bg-base-200 p-6">
      <h1 class="text-2xl uppercase tracking-[0.06em]">{{ t("auth.offlineTitle") }}</h1>
      <p class="text-sm text-muted">{{ t("auth.offlineBody") }}</p>
      <p v-if="error" class="text-sm text-error" role="alert">{{ error }}</p>
      <button
        type="button"
        class="btn btn-sm"
        data-testid="retry"
        :disabled="retrying"
        @click="retry"
      >
        {{ t("common.retry") }}
      </button>
    </div>
  </main>
</template>
