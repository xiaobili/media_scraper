<script setup lang="ts">
import { computed } from "vue";
import { useI18n } from "vue-i18n";
import { useRoute } from "vue-router";
import { Search } from "@lucide/vue";
import ActivityPill from "./ActivityPill.vue";
import UserMenu from "./UserMenu.vue";

const emit = defineEmits<{ openCommand: [] }>();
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
      <button
        type="button"
        class="top-strip__command"
        data-testid="command-trigger"
        :aria-label="t('command.trigger')"
        @click="emit('openCommand')"
      >
        <Search :size="16" aria-hidden="true" />
        <kbd class="top-strip__kbd">⌘K</kbd>
      </button>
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

.top-strip__command {
  display: inline-flex;
  align-items: center;
  gap: var(--space-2);
  min-height: var(--control);
  padding: 0 var(--space-2);
  border: 1px solid var(--line);
  border-radius: var(--radius-1);
  background: var(--surface-2);
  color: var(--text-muted);
  cursor: pointer;
}

.top-strip__command:hover {
  background: var(--surface-3);
  color: var(--text);
}

.top-strip__kbd {
  padding: 0 var(--space-1);
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-1);
  color: var(--text-muted);
  font-family: var(--font-mono);
  font-size: var(--text-2xs);
}

@media (max-width: 639px) {
  .top-strip__kbd {
    display: none;
  }
}
</style>
