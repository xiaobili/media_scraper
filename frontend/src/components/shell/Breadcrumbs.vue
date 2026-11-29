<script setup lang="ts">
import { computed } from "vue";
import { useI18n } from "vue-i18n";
import { RouterLink, useRoute } from "vue-router";
import { isNavItemActive, navSections, type NavSection } from "@/navigation";

const { t, te } = useI18n();
const route = useRoute();

const routeName = computed(() => (typeof route.name === "string" ? route.name : ""));

const section = computed<NavSection | undefined>(() =>
  navSections.find((candidate) =>
    candidate.items.some((item) => isNavItemActive(item, routeName.value, route.path)),
  ),
);

const title = computed(() => {
  const key = route.meta.titleKey;
  return key && te(key) ? t(key) : t("app.name");
});
</script>

<template>
  <nav class="breadcrumbs px-4 py-1 text-2xs" aria-label="Breadcrumb">
    <ul>
      <li>
        <RouterLink :to="section?.items[0]?.path ?? '/'">
          {{ section ? t(section.key) : t("app.name") }}
        </RouterLink>
      </li>
      <li class="text-muted">{{ title }}</li>
    </ul>
  </nav>
</template>
