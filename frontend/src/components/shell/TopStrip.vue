<script setup lang="ts">
import { computed } from "vue";
import { useI18n } from "vue-i18n";
import { useRoute } from "vue-router";
import ActivityPill from "./ActivityPill.vue";
import UserMenu from "./UserMenu.vue";

const { t, te } = useI18n();
const route = useRoute();

const title = computed(() => {
  const key = route.meta.titleKey;
  return key && te(key) ? t(key) : t("app.name");
});
</script>

<template>
  <header class="top-strip">
    <p class="top-strip__breadcrumb">{{ title }}</p>
    <div class="top-strip__actions">
      <ActivityPill />
      <UserMenu />
    </div>
  </header>
</template>

<style scoped>
.top-strip {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-4);
  min-height: var(--topstrip-h);
  padding: 0 var(--gutter);
  border-bottom: 1px solid var(--line);
  background: var(--surface-1);
}

.top-strip__breadcrumb {
  color: var(--text-muted);
  font-size: var(--text-sm);
}

.top-strip__actions {
  display: flex;
  align-items: center;
  gap: var(--space-3);
}
</style>
