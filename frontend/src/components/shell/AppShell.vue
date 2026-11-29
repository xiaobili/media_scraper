<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from "vue";
import { useI18n } from "vue-i18n";
import { RouterView } from "vue-router";
import { useTaskEvents } from "@/composables/useTaskEvents";
import { isEditableTarget } from "@/lib/review";
import ToastHost from "@/components/base/ToastHost.vue";
import Breadcrumbs from "./Breadcrumbs.vue";
import CommandPalette from "./CommandPalette.vue";
import MobileTabBar from "./MobileTabBar.vue";
import ShortcutsDialog from "./ShortcutsDialog.vue";
import TopNav from "./TopNav.vue";

const { t } = useI18n();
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
  <div class="app-shell console-grid min-h-screen bg-base-100">
    <TopNav @open-command="commandOpen = true" />
    <Breadcrumbs />
    <main id="main" class="app-shell__main min-w-0 pb-24 lg:pb-0" tabindex="-1">
      <RouterView />
    </main>
    <ToastHost />
    <CommandPalette v-model:open="commandOpen" />
    <ShortcutsDialog v-model:open="shortcutsOpen" />
    <MobileTabBar />
  </div>
</template>

<style scoped>
.skip-link {
  position: fixed;
  top: 12px;
  left: 12px;
  z-index: 50;
  padding: 8px 12px;
  border: 1px solid var(--ms-line-strong);
  border-radius: 2px;
  background: var(--color-base-300);
  color: var(--color-base-content);
  transform: translateY(-200%);
}

.skip-link:focus {
  transform: translateY(0);
}
</style>
