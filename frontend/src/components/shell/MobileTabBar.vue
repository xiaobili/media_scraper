<script setup lang="ts">
import { computed, ref } from "vue";
import { useI18n } from "vue-i18n";
import { RouterLink, useRoute, useRouter } from "vue-router";
import { ClipboardCheck, ClipboardList, ListTodo, MoreHorizontal } from "@lucide/vue";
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
  <nav
    data-testid="mobile-tab-bar"
    class="mobile-tab-bar fixed inset-x-0 bottom-0 z-20 grid grid-cols-4 border-t border-line bg-base-100 pb-[env(safe-area-inset-bottom)] sm:hidden"
    :aria-label="t('mobile.menu')"
  >
    <RouterLink
      v-for="item in mainItems"
      :key="item.id"
      :to="item.path"
      class="mobile-tab-bar__item flex min-h-14 flex-col items-center justify-center gap-0.5 text-2xs"
      :class="isActive(item.id) ? 'text-primary' : 'text-muted'"
      :data-testid="`mobile-tab-${item.id}`"
      :aria-current="isActive(item.id) ? 'page' : undefined"
    >
      <component :is="item.icon" :size="20" aria-hidden="true" />
      <span>{{ t(item.labelKey) }}</span>
    </RouterLink>

    <button
      type="button"
      class="mobile-tab-bar__item flex min-h-14 flex-col items-center justify-center gap-0.5 text-2xs text-muted"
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
    <nav id="mobile-more" class="grid gap-1" :aria-label="t('mobile.menu')">
      <RouterLink
        v-for="link in moreLinks"
        :key="link.id"
        :to="link.path"
        class="flex min-h-11 items-center rounded-xs px-3 text-sm hover:bg-base-300"
        :data-testid="`mobile-more-${link.id}`"
        @click="closeMore"
      >
        {{ t(link.labelKey) }}
      </RouterLink>
      <button
        v-if="!session.authDisabled"
        type="button"
        class="btn btn-ghost btn-sm mt-2 justify-start text-error"
        data-testid="mobile-more-logout"
        @click="logout"
      >
        {{ t("auth.logout") }}
      </button>
    </nav>
  </Drawer>
</template>
