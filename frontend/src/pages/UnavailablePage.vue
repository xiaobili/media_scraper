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
  <main class="auth-page">
    <h1>{{ t("auth.offlineTitle") }}</h1>
    <p>{{ t("auth.offlineBody") }}</p>
    <p v-if="error" role="alert">{{ error }}</p>
    <button type="button" data-testid="retry" :disabled="retrying" @click="retry">
      {{ t("common.retry") }}
    </button>
  </main>
</template>
