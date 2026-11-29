<script setup lang="ts">
import { useQuery } from "@tanstack/vue-query";
import { computed } from "vue";
import { PanelLeftClose, PanelLeftOpen } from "@lucide/vue";
import { useI18n } from "vue-i18n";
import { useRoute } from "vue-router";
import { listLibraries } from "@/api/libraries";
import { listPlanSummaries } from "@/api/plans";
import { queryKeys } from "@/api/query-keys";
import { useTaskActivity } from "@/composables/useTaskActivity";
import { navSections, type NavItem } from "@/navigation";
import { useUiStore } from "@/stores/ui";

const { t } = useI18n();
const route = useRoute();
const ui = useUiStore();
const spiderIcon = "/spider.svg";
const spiderIconDark = "/spider-dark.svg";
const { runningCount, failedCount } = useTaskActivity();

const librariesQuery = useQuery({
  queryKey: queryKeys.libraries,
  queryFn: listLibraries,
  staleTime: 60_000,
});

const draftPlansQuery = useQuery({
  queryKey: queryKeys.plans({ status: "draft", page_size: 1 }),
  queryFn: () => listPlanSummaries({ status: "draft", page_size: 1 }),
  staleTime: 30_000,
});

const failedPlansQuery = useQuery({
  queryKey: queryKeys.plans({ status: "failed", page_size: 1 }),
  queryFn: () => listPlanSummaries({ status: "failed", page_size: 1 }),
  staleTime: 30_000,
});

const taskBadge = computed<{ count: number; tone: "danger" | "info" } | null>(() => {
  if (failedCount.value > 0) return { count: failedCount.value, tone: "danger" };
  if (runningCount.value > 0) return { count: runningCount.value, tone: "info" };
  return null;
});

const reviewBadge = computed<{ count: number; tone: "warning" } | null>(() => {
  const libraries = librariesQuery.data.value;
  if (!libraries) return null;
  const count = libraries.reduce((sum, library) => sum + library.stats.review_pending, 0);
  return count > 0 ? { count, tone: "warning" } : null;
});

const planBadge = computed<{ count: number; tone: "danger" | "info" } | null>(() => {
  const draft = draftPlansQuery.data.value?.total;
  const failed = failedPlansQuery.data.value?.total;
  if (draft === undefined && failed === undefined) return null;
  const count = (draft ?? 0) + (failed ?? 0);
  if (count === 0) return null;
  return { count, tone: (failed ?? 0) > 0 ? "danger" : "info" };
});

function isActive(item: NavItem): boolean {
  const name = typeof route.name === "string" ? route.name : "";
  if (item.excludeNames?.includes(name)) return false;
  if (item.matchNames?.includes(name)) return true;
  const path = route.path;
  if (item.matchPrefix) {
    return path === item.matchPrefix || path.startsWith(`${item.matchPrefix}/`);
  }
  return path === item.path;
}
</script>

<template>
  <aside class="sidebar" :class="{ 'sidebar--collapsed': ui.sidebarCollapsed }">
    <div class="sidebar__brand" data-testid="sidebar-brand">
      <img
        class="sidebar__brand-icon"
        data-testid="sidebar-brand-icon"
        :src="spiderIcon"
        alt=""
        aria-hidden="true"
      />
      <img
        class="sidebar__brand-icon sidebar__brand-icon--dark"
        data-testid="sidebar-brand-icon-dark"
        :src="spiderIconDark"
        alt=""
        aria-hidden="true"
      />
    </div>
    <nav class="sidebar__nav" aria-label="主导航">
      <div v-for="section in navSections" :key="section.key" class="sidebar__section">
        <p class="sidebar__section-label">{{ t(section.key) }}</p>
        <RouterLink
          v-for="item in section.items"
          :key="item.name"
          v-slot="{ href, navigate }"
          :to="item.path"
          custom
        >
          <a
            :href="href"
            class="sidebar__link"
            :class="{ 'is-active': isActive(item) }"
            :aria-current="isActive(item) ? 'page' : undefined"
            :title="ui.sidebarCollapsed ? t(item.labelKey) : undefined"
            :aria-label="t(item.labelKey)"
            @click="navigate($event)"
          >
            <component :is="item.icon" class="sidebar__icon" :size="18" aria-hidden="true" />
            <span class="sidebar__label">{{ t(item.labelKey) }}</span>
            <span
              v-if="item.badge === 'tasks' && taskBadge && !ui.sidebarCollapsed"
              class="sidebar__badge"
              data-testid="task-badge"
              :data-tone="taskBadge.tone"
              :aria-label="t('activity.badge', { count: taskBadge.count })"
            >
              {{ taskBadge.count > 99 ? "99+" : taskBadge.count }}
            </span>
            <span
              v-if="item.badge === 'review' && reviewBadge && !ui.sidebarCollapsed"
              class="sidebar__badge"
              data-testid="review-badge"
              :data-tone="reviewBadge.tone"
              :aria-label="t('review.badge', { count: reviewBadge.count })"
            >
              {{ reviewBadge.count > 99 ? "99+" : reviewBadge.count }}
            </span>
            <span
              v-if="item.badge === 'plans' && planBadge && !ui.sidebarCollapsed"
              class="sidebar__badge"
              data-testid="plan-badge"
              :data-tone="planBadge.tone"
              :aria-label="t('plan.badge', { count: planBadge.count })"
            >
              {{ planBadge.count > 99 ? "99+" : planBadge.count }}
            </span>
          </a>
        </RouterLink>
      </div>
    </nav>
    <button
      type="button"
      class="sidebar__toggle"
      data-testid="sidebar-toggle"
      :aria-label="t('nav.toggleSidebar')"
      @click="ui.toggleSidebar()"
    >
      <component
        :is="ui.sidebarCollapsed ? PanelLeftOpen : PanelLeftClose"
        :size="16"
        aria-hidden="true"
      />
    </button>
  </aside>
</template>

<style scoped>
.sidebar {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
  width: 100%;
  height: 100vh;
  position: sticky;
  top: 0;
  padding: var(--space-4) var(--space-3);
  border-right: 1px solid var(--line);
  background: var(--surface-1);
}

.sidebar__brand {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: var(--control);
}

.sidebar__brand-icon {
  display: block;
  width: 64px;
  height: 64px;
  object-fit: contain;
  /* The SVG master is authored in amber #9C5B16 — the light-theme accent —
     so it displays unfiltered on light surfaces. */
}

.sidebar--collapsed .sidebar__brand-icon {
  width: 32px;
  height: 32px;
}

/* Dark surfaces show the brighter amber counterpart (#E2A24C) as a separate
   asset, swapped by theme — keeps the brand colour instead of a gray
   silhouette. */
.sidebar__brand-icon--dark {
  display: none;
}

:global(html:not([data-theme="light"])) .sidebar__brand-icon {
  display: none;
}

:global(html:not([data-theme="light"])) .sidebar__brand-icon--dark {
  display: block;
}

.sidebar__nav {
  display: grid;
  flex: 1;
  align-content: start;
  gap: var(--space-5);
}

.sidebar__section {
  display: grid;
  gap: var(--space-1);
}

.sidebar__section-label {
  padding: 0 var(--space-2);
  color: var(--text-faint);
  font-size: var(--text-xs);
}

.sidebar__link {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  min-height: var(--control);
  padding: 0 var(--space-2);
  border-radius: var(--radius-1);
  color: var(--text-muted);
  font-size: var(--text-sm);
  text-decoration: none;
}

.sidebar__link:hover {
  background: var(--surface-2);
  color: var(--text);
}

.sidebar__link.is-active {
  background: var(--accent);
  color: var(--accent-ink);
}

.sidebar__icon {
  flex: 0 0 auto;
}

.sidebar__label {
  white-space: nowrap;
}

.sidebar__badge {
  min-width: 18px;
  margin-left: auto;
  padding: 0 var(--space-1);
  border-radius: var(--radius-1);
  background: var(--surface-3);
  color: var(--text);
  font-family: var(--font-mono);
  font-size: var(--text-2xs);
  line-height: 18px;
  text-align: center;
}

.sidebar__badge[data-tone="info"] {
  background: var(--info);
  color: var(--bg);
}

.sidebar__badge[data-tone="danger"] {
  background: var(--danger);
  color: var(--accent-ink);
}

.sidebar__badge[data-tone="warning"] {
  background: var(--warning);
  color: var(--accent-ink);
}

.sidebar__toggle {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  min-height: var(--control);
  border: 1px solid var(--line);
  border-radius: var(--radius-1);
  background: transparent;
  color: var(--text-muted);
  cursor: pointer;
}

.sidebar__toggle:hover {
  background: var(--surface-2);
  color: var(--text);
}

.sidebar--collapsed .sidebar__label,
.sidebar--collapsed .sidebar__section-label {
  display: none;
}

.sidebar--collapsed .sidebar__link {
  justify-content: center;
}

@media (max-width: 1023px) {
  .sidebar__brand-icon {
    width: 64px;
    height: 64px;
  }

  .sidebar__label,
  .sidebar__section-label,
  .sidebar__badge {
    display: none;
  }

  .sidebar__link {
    justify-content: center;
  }
}

@media (max-width: 639px) {
  .sidebar {
    display: none;
  }
}
</style>
