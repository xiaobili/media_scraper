<script setup lang="ts">
import { useQuery } from "@tanstack/vue-query";
import { computed, ref, watch } from "vue";
import { useI18n } from "vue-i18n";
import { useRoute, useRouter } from "vue-router";
import { listLibraries } from "@/api/libraries";
import { queryKeys } from "@/api/query-keys";
import ScanDialog from "@/components/libraries/ScanDialog.vue";
import { useDismissable } from "@/composables/useDismissable";
import type { Library } from "@/domain/library";

const { t } = useI18n();
const router = useRouter();
const route = useRoute();

const librariesQuery = useQuery({
  queryKey: queryKeys.libraries,
  queryFn: listLibraries,
  staleTime: 60_000,
});

const libraries = computed<Library[]>(() => librariesQuery.data.value ?? []);
const pending = computed(() => librariesQuery.isPending.value);
const target = ref<Library | null>(null);
const pickerOpen = ref(false);
const pickerRoot = ref<HTMLElement | null>(null);
const trigger = ref<HTMLElement | null>(null);

function closePicker(focusTrigger = false): void {
  if (!pickerOpen.value) return;
  pickerOpen.value = false;
  if (focusTrigger) trigger.value?.focus();
}

useDismissable(
  pickerRoot,
  () => pickerOpen.value,
  (reason) => closePicker(reason === "escape"),
);

watch(
  () => route.fullPath,
  () => closePicker(),
);

function onClick(): void {
  if (pending.value) return;
  if (libraries.value.length === 0) {
    void router.push({ name: "libraryNew" });
    return;
  }
  if (libraries.value.length === 1) {
    target.value = libraries.value[0] ?? null;
  }
}

function togglePicker(): void {
  if (pending.value) return;
  pickerOpen.value = !pickerOpen.value;
}

function openFor(library: Library): void {
  target.value = library;
  closePicker();
}

function onOpen(open: boolean): void {
  if (!open) target.value = null;
}
</script>

<template>
  <div v-if="libraries.length > 1" ref="pickerRoot" class="relative">
    <button
      ref="trigger"
      type="button"
      data-testid="global-scan"
      class="btn btn-primary btn-sm"
      :class="{ 'btn-disabled': pending }"
      :aria-expanded="pickerOpen"
      aria-controls="scan-picker"
      @click="togglePicker"
    >
      {{ t("library.scan") }}
    </button>
    <ul
      v-if="pickerOpen"
      id="scan-picker"
      data-testid="scan-picker"
      class="menu absolute right-0 z-30 mt-2 w-56 rounded-xs border border-line bg-base-200 p-2"
    >
      <li v-for="library in libraries" :key="library.id">
        <button type="button" @click="openFor(library)">{{ library.name }}</button>
      </li>
    </ul>
  </div>
  <button
    v-else
    type="button"
    data-testid="global-scan"
    class="btn btn-primary btn-sm"
    :disabled="pending"
    @click="onClick"
  >
    {{ t("library.scan") }}
  </button>

  <ScanDialog v-if="target" :open="true" :library="target" @update:open="onOpen" />
</template>
