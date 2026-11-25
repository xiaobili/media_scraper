<script setup lang="ts">
import { PanelLeftClose, PanelLeftOpen } from "@lucide/vue";
import { useI18n } from "vue-i18n";
import { navSections } from "@/navigation";
import { useUiStore } from "@/stores/ui";

const { t } = useI18n();
const ui = useUiStore();
</script>

<template>
  <aside class="sidebar" :class="{ 'sidebar--collapsed': ui.sidebarCollapsed }">
    <nav class="sidebar__nav" aria-label="主导航">
      <div v-for="section in navSections" :key="section.key" class="sidebar__section">
        <p class="sidebar__section-label">{{ t(section.key) }}</p>
        <RouterLink
          v-for="item in section.items"
          :key="item.name"
          :to="{ name: item.name }"
          class="sidebar__link"
          :title="ui.sidebarCollapsed ? t(item.labelKey) : undefined"
          :aria-label="t(item.labelKey)"
        >
          <component :is="item.icon" class="sidebar__icon" :size="18" aria-hidden="true" />
          <span class="sidebar__label">{{ t(item.labelKey) }}</span>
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

.sidebar__link.router-link-exact-active {
  background: var(--accent);
  color: var(--accent-ink);
}

.sidebar__icon {
  flex: 0 0 auto;
}

.sidebar__label {
  white-space: nowrap;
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
  .sidebar__label,
  .sidebar__section-label {
    display: none;
  }

  .sidebar__link {
    justify-content: center;
  }
}

@media (max-width: 639px) {
  .sidebar {
    position: fixed;
    inset: auto 0 0 0;
    width: auto;
    height: auto;
    flex-direction: row;
    align-items: center;
    border-top: 1px solid var(--line);
    border-right: 0;
    padding: var(--space-1) var(--space-2) calc(var(--space-1) + env(safe-area-inset-bottom));
    z-index: 5;
  }

  .sidebar__nav {
    display: flex;
    flex: 1;
    gap: var(--space-1);
  }

  .sidebar__section {
    display: contents;
  }

  .sidebar__link {
    flex: 1;
    justify-content: center;
    min-height: 44px;
  }

  .sidebar__label {
    display: inline;
  }

  .sidebar__toggle {
    display: none;
  }
}
</style>
