<script setup lang="ts">
import { computed, ref } from "vue";
import { useI18n } from "vue-i18n";
import { RouterLink, useRoute, useRouter } from "vue-router";
import {
  ClipboardCheck,
  ClipboardList,
  ListTodo,
  MoreHorizontal,
} from "@lucide/vue";
import Drawer from "@/components/base/Drawer.vue";
import { useSessionStore } from "@/stores/session";

const { t } = useI18n();
const route = useRoute();
const router = useRouter();
const session = useSessionStore();

const moreOpen = ref(false);

const mainItems = computed(() => [
  { id: "review", labelKey: "nav.review", icon: ClipboardCheck, path: "/review" },
  { id: "plans", labelKey: "nav.plans", icon: ClipboardList, path: "/plans" },
  { id: "tasks", labelKey: "nav.tasks", icon: ListTodo, path: "/tasks" },
]);

const moreLinks = [
  { id: "dashboard", labelKey: "nav.dashboard", path: "/" },
  { id: "libraries", labelKey: "nav.libraries", path: "/libraries" },
  { id: "sources", labelKey: "nav.sources", path: "/sources" },
  { id: "settings", labelKey: "nav.settings", path: "/settings" },
];

function isActive(id: string): boolean {
  const path = route.path;
  if (id === "review") {
    return path === "/review" || /^\/libraries\/\d+\/review/.test(path);
  }
  if (id === "plans") {
    return path === "/plans" || path.startsWith("/plans/");
  }
  if (id === "tasks") return path === "/tasks";
  return false;
}

function closeMore(): void {
  moreOpen.value = false;
}

async function logout(): Promise<void> {
  await session.logout();
  moreOpen.value = false;
  await router.push({ name: "login" });
}
</script>

<template>
  <nav class="mobile-tab-bar" data-testid="mobile-tab-bar" :aria-label="t('mobile.menu')">
    <RouterLink
      v-for="item in mainItems"
      :key="item.id"
      :to="item.path"
      class="mobile-tab-bar__item"
      :class="{ 'is-active': isActive(item.id) }"
      :data-testid="`mobile-tab-${item.id}`"
      :aria-current="isActive(item.id) ? 'page' : undefined"
    >
      <component :is="item.icon" :size="20" aria-hidden="true" />
      <span>{{ t(item.labelKey) }}</span>
    </RouterLink>

    <button
      type="button"
      class="mobile-tab-bar__item"
      data-testid="mobile-tab-more"
      :aria-expanded="moreOpen"
      aria-controls="mobile-more"
      @click="moreOpen = true"
    >
      <MoreHorizontal :size="20" aria-hidden="true" />
      <span>{{ t("mobile.more") }}</span>
    </button>
  </nav>

  <Drawer
    :open="moreOpen"
    :title="t('mobile.more')"
    :description="t('mobile.menu')"
    placement="bottom"
    @update:open="moreOpen = $event"
  >
    <nav id="mobile-more" class="mobile-more" :aria-label="t('mobile.menu')">
      <RouterLink
        v-for="link in moreLinks"
        :key="link.id"
        :to="link.path"
        class="mobile-more__link"
        :data-testid="`mobile-more-${link.id}`"
        @click="closeMore"
      >
        {{ t(link.labelKey) }}
      </RouterLink>
      <button
        v-if="!session.authDisabled"
        type="button"
        class="mobile-more__logout"
        data-testid="mobile-more-logout"
        @click="logout"
      >
        {{ t("auth.logout") }}
      </button>
    </nav>
  </Drawer>
</template>

<style scoped>
.mobile-tab-bar {
  display: none;
}

.mobile-more {
  display: grid;
  gap: var(--space-1);
}

.mobile-more__link {
  display: flex;
  align-items: center;
  min-height: 44px;
  padding: 0 var(--space-3);
  border-bottom: 1px solid var(--line);
  color: var(--text);
  font-size: var(--text-sm);
  text-decoration: none;
}

.mobile-more__link:hover {
  background: var(--surface-1);
}

.mobile-more__logout {
  min-height: 44px;
  margin-top: var(--space-2);
  padding: 0 var(--space-3);
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-1);
  background: transparent;
  color: var(--danger);
  text-align: left;
  cursor: pointer;
}

@media (max-width: 639px) {
  .mobile-tab-bar {
    position: fixed;
    inset: auto 0 0 0;
    z-index: 15;
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    border-top: 1px solid var(--line);
    background: var(--surface-1);
    padding-bottom: env(safe-area-inset-bottom);
  }

  .mobile-tab-bar__item {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 2px;
    min-height: 56px;
    padding: var(--space-1);
    border: 0;
    background: transparent;
    color: var(--text-muted);
    font-size: var(--text-2xs);
    text-decoration: none;
    cursor: pointer;
  }

  .mobile-tab-bar__item.is-active {
    color: var(--text);
  }

  .mobile-tab-bar__item.is-active::before {
    content: "";
    position: absolute;
    top: 0;
    width: 24px;
    height: 2px;
    background: var(--accent);
  }

  .mobile-tab-bar__item {
    position: relative;
  }
}
</style>
