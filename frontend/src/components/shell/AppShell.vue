<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from "vue";
import { useI18n } from "vue-i18n";
import { RouterView } from "vue-router";
import { useTaskEvents } from "@/composables/useTaskEvents";
import { isEditableTarget } from "@/lib/review";
import { useUiStore } from "@/stores/ui";
import ToastHost from "@/components/base/ToastHost.vue";
import CommandPalette from "./CommandPalette.vue";
import MobileTabBar from "./MobileTabBar.vue";
import ShortcutsDialog from "./ShortcutsDialog.vue";
import SidebarNav from "./SidebarNav.vue";
import TopStrip from "./TopStrip.vue";

const { t } = useI18n();
const ui = useUiStore();
useTaskEvents();

const commandOpen = ref(false);
const shortcutsOpen = ref(false);

function onKeydown(event: KeyboardEvent): void {
  if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
    event.preventDefault();
    commandOpen.value = !commandOpen.value;
    return;
  }
  if (event.key === "?" && !isEditableTarget(event.target)) {
    event.preventDefault();
    shortcutsOpen.value = true;
  }
}

onMounted(() => window.addEventListener("keydown", onKeydown));
onBeforeUnmount(() => window.removeEventListener("keydown", onKeydown));
</script>

<template>
  <a class="skip-link" href="#main">{{ t("app.skipToContent") }}</a>
  <div class="app-shell" :class="{ 'app-shell--collapsed': ui.sidebarCollapsed }">
    <SidebarNav />
    <div class="app-shell__body">
      <TopStrip @open-command="commandOpen = true" />
      <main id="main" class="app-shell__main" tabindex="-1">
        <RouterView />
      </main>
    </div>
    <ToastHost />
    <CommandPalette v-model:open="commandOpen" />
    <ShortcutsDialog v-model:open="shortcutsOpen" />
    <MobileTabBar />
  </div>
</template>

<style scoped>
.skip-link {
  position: fixed;
  top: var(--space-3);
  left: var(--space-3);
  z-index: 30;
  padding: var(--space-2) var(--space-3);
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-1);
  background: var(--surface-2);
  color: var(--text);
  transform: translateY(-200%);
}

.skip-link:focus {
  transform: translateY(0);
}

.app-shell {
  display: grid;
  grid-template-columns: var(--sidebar-w) minmax(0, 1fr);
  min-height: 100vh;
  background: var(--bg);
}

.app-shell--collapsed {
  grid-template-columns: var(--sidebar-collapsed) minmax(0, 1fr);
}

.app-shell__body {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.app-shell__main {
  flex: 1;
  min-width: 0;
}

@media (max-width: 1023px) {
  .app-shell {
    grid-template-columns: var(--sidebar-collapsed) minmax(0, 1fr);
  }
}

@media (max-width: 639px) {
  .app-shell {
    display: flex;
    flex-direction: column;
  }

  .app-shell__body {
    order: 1;
  }

  .app-shell__main {
    padding-bottom: 88px;
  }
}
</style>
