<script setup lang="ts">
import type { ComponentPublicInstance } from "vue";
import { computed } from "vue";
import { useI18n } from "vue-i18n";
import {
  LIBRARY_TABS,
  libraryTabLabelKey,
  type LibraryTab,
} from "@/lib/library-tabs";

const props = defineProps<{ modelValue: LibraryTab }>();
const emit = defineEmits<{ "update:modelValue": [tab: LibraryTab] }>();

const { t } = useI18n();
const buttons: HTMLButtonElement[] = [];

function setButton(el: Element | ComponentPublicInstance | null, index: number): void {
  if (el instanceof HTMLButtonElement) buttons[index] = el;
}

const activeIndex = computed(() => LIBRARY_TABS.indexOf(props.modelValue));

function select(tab: LibraryTab, index: number): void {
  emit("update:modelValue", tab);
  buttons[index]?.focus();
}

function onKeydown(event: KeyboardEvent, index: number): void {
  if (event.key !== "ArrowRight" && event.key !== "ArrowLeft") return;
  event.preventDefault();
  const delta = event.key === "ArrowRight" ? 1 : -1;
  const next = (index + delta + LIBRARY_TABS.length) % LIBRARY_TABS.length;
  select(LIBRARY_TABS[next]!, next);
}

const selectedIndex = computed(() => (activeIndex.value >= 0 ? activeIndex.value : 0));
</script>

<template>
  <div
    class="library-tabs"
    data-testid="library-tabs"
    role="tablist"
    :aria-label="t('library.tabNav')"
  >
    <button
      v-for="(tab, index) in LIBRARY_TABS"
      :key="tab"
      :ref="(el) => setButton(el, index)"
      type="button"
      role="tab"
      class="library-tabs__tab"
      :class="{ 'is-active': modelValue === tab }"
      :data-testid="`library-tab-${tab}`"
      :aria-selected="modelValue === tab"
      :tabindex="selectedIndex === index ? 0 : -1"
      @click="select(tab, index)"
      @keydown="onKeydown($event, index)"
    >
      {{ t(libraryTabLabelKey(tab)) }}
    </button>
  </div>
</template>

<style scoped>
.library-tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 0;
  border-bottom: 1px solid var(--line-strong);
}

.library-tabs__tab {
  min-height: var(--control);
  padding: 0 var(--space-3);
  border: 0;
  border-bottom: 2px solid transparent;
  background: transparent;
  color: var(--text-muted);
  font-size: var(--text-sm);
  cursor: pointer;
}

.library-tabs__tab:hover {
  background: var(--surface-2);
  color: var(--text);
}

.library-tabs__tab.is-active {
  border-bottom-color: var(--accent);
  color: var(--text);
}

@media (max-width: 639px) {
  .library-tabs {
    flex-wrap: nowrap;
    overflow-x: auto;
  }

  .library-tabs__tab {
    min-height: 44px;
    white-space: nowrap;
  }
}
</style>
