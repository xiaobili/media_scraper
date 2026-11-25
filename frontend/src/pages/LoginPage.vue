<script setup lang="ts">
import { useI18n } from "vue-i18n";

const { t } = useI18n();
</script>

<template>
  <main class="auth-page">
    <h1>{{ t("auth.loginTitle") }}</h1>
  </main>
</template>
