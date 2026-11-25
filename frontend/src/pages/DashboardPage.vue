<script setup lang="ts">
import { useI18n } from "vue-i18n";
import Banner from "@/components/base/Banner.vue";

const { t } = useI18n();
</script>

<template>
  <div class="dashboard">
    <h1>{{ t("dashboard.title") }}</h1>
    <Banner tone="info">{{ t("dashboard.stageNote") }}</Banner>
  </div>
</template>

<style scoped>
.dashboard {
  display: grid;
  gap: var(--space-4);
  max-width: var(--content-max);
  margin: 0 auto;
  padding: var(--space-6) var(--gutter);
}
</style>
