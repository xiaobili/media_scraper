<script setup lang="ts">
import { ChevronDown, Search, Settings } from "@lucide/vue";
import { computed } from "vue";
import { useI18n } from "vue-i18n";
import { RouterLink, useRoute } from "vue-router";
import { useNavBadges, type NavBadge } from "@/composables/useNavBadges";
import { useTaskActivity } from "@/composables/useTaskActivity";
import { assetNav, isNavItemActive, primaryNav, type NavItem } from "@/navigation";
import { useSessionStore } from "@/stores/session";
import { useUiStore } from "@/stores/ui";
import ActivityPill from "./ActivityPill.vue";
import ScanAction from "./ScanAction.vue";
import UserMenu from "./UserMenu.vue";

const emit = defineEmits<{ openCommand: [] }>();
const { t } = useI18n();
const route = useRoute();
const session = useSessionStore();
const ui = useUiStore();
const { reviewBadge, planBadge, taskBadge } = useNavBadges();
const { runningCount, failedCount } = useTaskActivity();

const brandIcon = computed(() =>
  ui.resolvedTheme === "dark" ? "/spider.svg" : "/spider-dark.svg",
);

const status = computed(() => {
  if (failedCount.value > 0) {
    return {
      tone: "status-error",
      label: t("shell.status.failed", { count: failedCount.value }),
    };
  }
  if (runningCount.value > 0) {
    return {
      tone: "status-info",
      label: t("shell.status.running", { count: runningCount.value }),
    };
  }
  return { tone: "status-success", label: t("shell.status.nominal") };
});

const badgeClass: Record<NavBadge["tone"], string> = {
  danger: "badge-error",
  info: "badge-info",
  warning: "badge-warning",
};

const badgeTestId: Record<NonNullable<NavItem["badge"]>, string> = {
  tasks: "task-badge",
  review: "review-badge",
  plans: "plan-badge",
};

function isActive(item: NavItem): boolean {
  return isNavItemActive(item, typeof route.name === "string" ? route.name : "", route.path);
}

function badgeFor(item: NavItem): NavBadge | null {
  if (item.badge === "review") return reviewBadge.value;
  if (item.badge === "plans") return planBadge.value;
  if (item.badge === "tasks") return taskBadge.value;
  return null;
}
</script>

<template>
  <header
    data-testid="top-nav"
    class="sticky top-0 z-20 border-b border-line bg-base-100/95 backdrop-blur"
  >
    <div class="navbar min-h-14 gap-3 px-4">
      <div class="navbar-start gap-3">
        <RouterLink
          data-testid="brand"
          to="/"
          :aria-label="t('app.name')"
          class="flex items-center gap-2"
        >
          <img
            data-testid="brand-icon"
            :src="brandIcon"
            alt=""
            aria-hidden="true"
            class="h-7 w-7 object-contain"
          />
          <span
            class="hidden font-display text-sm font-semibold uppercase tracking-[0.12em] sm:inline"
          >
            {{ t("app.name") }}
          </span>
        </RouterLink>
        <span data-testid="system-status" class="hidden items-center gap-2 lg:flex">
          <span class="status status-sm" :class="status.tone" aria-hidden="true" />
          <span class="text-2xs uppercase tracking-[0.08em] text-muted">{{ status.label }}</span>
        </span>
      </div>

      <div class="navbar-center hidden lg:flex">
        <nav :aria-label="t('nav.primary')">
          <ul class="menu menu-horizontal gap-1 p-0">
            <li v-for="item in primaryNav" :key="item.name">
              <RouterLink
                :to="item.path"
                :data-testid="`nav-${item.name}`"
                :aria-current="isActive(item) ? 'page' : undefined"
                class="btn btn-ghost btn-sm gap-2"
                :class="{ 'btn-active': isActive(item) }"
              >
                <component :is="item.icon" :size="16" aria-hidden="true" />
                <span>{{ t(item.labelKey) }}</span>
                <span
                  v-if="badgeFor(item)"
                  :data-testid="badgeTestId[item.badge!]"
                  class="badge badge-xs"
                  :class="badgeClass[badgeFor(item)!.tone]"
                  :data-tone="badgeFor(item)!.tone"
                >
                  {{ badgeFor(item)!.count > 99 ? "99+" : badgeFor(item)!.count }}
                </span>
              </RouterLink>
            </li>
            <li>
              <details class="dropdown">
                <summary class="btn btn-ghost btn-sm gap-1">
                  <span>{{ t("nav.assets") }}</span>
                  <ChevronDown :size="14" aria-hidden="true" />
                </summary>
                <ul
                  class="dropdown-content menu z-30 mt-2 w-52 rounded-xs border border-line bg-base-200 p-2"
                >
                  <li v-for="item in assetNav" :key="item.name">
                    <RouterLink
                      :to="item.path"
                      :data-testid="`nav-${item.name}`"
                      :aria-current="isActive(item) ? 'page' : undefined"
                    >
                      <component :is="item.icon" :size="16" aria-hidden="true" />
                      <span>{{ t(item.labelKey) }}</span>
                    </RouterLink>
                  </li>
                </ul>
              </details>
            </li>
          </ul>
        </nav>
      </div>

      <div class="navbar-end gap-1">
        <button
          type="button"
          data-testid="command-trigger"
          :aria-label="t('command.trigger')"
          class="btn btn-ghost btn-sm gap-2"
          @click="emit('openCommand')"
        >
          <Search :size="16" aria-hidden="true" />
          <kbd class="kbd kbd-xs hidden sm:inline-flex">⌘K</kbd>
        </button>
        <ScanAction />
        <ActivityPill />
        <span
          v-if="session.version"
          data-testid="shell-version"
          class="hidden font-mono text-2xs text-faint md:inline"
        >
          v{{ session.version }}
        </span>
        <RouterLink
          data-testid="nav-settings"
          :to="{ name: 'settings' }"
          :aria-label="t('nav.settings')"
          :aria-current="route.name === 'settings' ? 'page' : undefined"
          class="btn btn-ghost btn-sm btn-square"
        >
          <Settings :size="16" aria-hidden="true" />
        </RouterLink>
        <UserMenu />
      </div>
    </div>
  </header>
</template>
