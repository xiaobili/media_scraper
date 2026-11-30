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
  <a
    class="skip-link sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:rounded-xs focus:border focus:border-line-strong focus:bg-base-300 focus:px-3 focus:py-2 focus:text-base-content"
    href="#main"
    >{{ t("app.skipToContent") }}</a
  >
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
