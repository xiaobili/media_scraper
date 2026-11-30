<script setup lang="ts">
import { computed, nextTick, ref, watch } from "vue";
import { useI18n } from "vue-i18n";
import { useRoute, useRouter } from "vue-router";
import { useQuery } from "@tanstack/vue-query";
import {
  DialogContent,
  DialogDescription,
  DialogOverlay,
  DialogPortal,
  DialogRoot,
  DialogTitle,
} from "reka-ui";
import { listLibraries } from "@/api/libraries";
import { queryKeys } from "@/api/query-keys";
import {
  commandGroupLabelKey,
  filterCommands,
  type CommandGroup,
  type CommandItem,
} from "@/lib/commands";

const props = defineProps<{ open: boolean }>();
const emit = defineEmits<{ "update:open": [value: boolean] }>();

const { t } = useI18n();
const router = useRouter();
const route = useRoute();

const query = ref("");
const activeIndex = ref(0);
const inputRef = ref<HTMLInputElement | null>(null);

const librariesQuery = useQuery({
  queryKey: queryKeys.libraries,
  queryFn: listLibraries,
  staleTime: 60_000,
});

const contextLibraryId = computed<number | null>(() => {
  if (route.name !== "libraryDetail" && route.name !== "review") return null;
  const id = Number(route.params.id);
  return Number.isInteger(id) && id > 0 ? id : null;
});

const goCommands = computed<CommandItem[]>(() => [
  {
    id: "go-dashboard",
    label: t("command.items.dashboard"),
    group: "go",
    keywords: ["dashboard", "home"],
    run: () => router.push({ name: "dashboard" }),
  },
  {
    id: "go-review",
    label: t("command.items.review"),
    group: "go",
    keywords: ["review"],
    run: () => router.push({ name: "reviewEntry" }),
  },
  {
    id: "go-plans",
    label: t("command.items.plans"),
    group: "go",
    keywords: ["plans"],
    run: () => router.push({ name: "plans" }),
  },
  {
    id: "go-tasks",
    label: t("command.items.tasks"),
    group: "go",
    keywords: ["tasks"],
    run: () => router.push({ name: "tasks" }),
  },
  {
    id: "go-libraries",
    label: t("command.items.libraries"),
    group: "go",
    keywords: ["libraries"],
    run: () => router.push({ name: "libraries" }),
  },
  {
    id: "go-sources",
    label: t("command.items.sources"),
    group: "go",
    keywords: ["sources"],
    run: () => router.push({ name: "sources" }),
  },
  {
    id: "go-settings",
    label: t("command.items.settings"),
    group: "go",
    keywords: ["settings"],
    run: () => router.push({ name: "settings" }),
  },
]);

const libraryCommands = computed<CommandItem[]>(() =>
  (librariesQuery.data.value ?? []).map((library) => ({
    id: `library-${library.id}`,
    label: library.name,
    group: "libraries" as const,
    hint: t(`mediaType.${library.media_type}`),
    run: () => router.push({ name: "libraryDetail", params: { id: library.id } }),
  })),
);

const actionCommands = computed<CommandItem[]>(() => {
  const id = contextLibraryId.value;
  if (id === null) return [];
  return [
    {
      id: "action-scan",
      label: t("command.items.scan"),
      group: "actions",
      run: () => router.push({ name: "libraryDetail", params: { id }, query: { scan: "new" } }),
    },
    {
      id: "action-auto-match",
      label: t("command.items.autoMatch"),
      group: "actions",
      run: () => router.push({ name: "review", params: { id }, query: { auto_match: "1" } }),
    },
    {
      id: "action-generate-plan",
      label: t("command.items.generatePlan"),
      group: "actions",
      run: () => router.push({ name: "libraryDetail", params: { id }, query: { plan: "new" } }),
    },
  ];
});

const allCommands = computed<CommandItem[]>(() => [
  ...goCommands.value,
  ...libraryCommands.value,
  ...actionCommands.value,
]);

const filtered = computed(() => filterCommands(allCommands.value, query.value));

const GROUP_ORDER: CommandGroup[] = ["go", "libraries", "actions"];

const groups = computed(() =>
  GROUP_ORDER.map((group) => ({
    key: group,
    items: filtered.value.filter((item) => item.group === group),
  })).filter((group) => group.items.length > 0),
);

const flat = computed(() => groups.value.flatMap((group) => group.items));
const activeItem = computed(() => flat.value[activeIndex.value] ?? null);

watch(
  () => props.open,
  (open) => {
    if (!open) return;
    query.value = "";
    activeIndex.value = 0;
    void nextTick(() => inputRef.value?.focus());
  },
  { immediate: true },
);

watch(
  () => [query.value, flat.value.length],
  () => {
    activeIndex.value = 0;
  },
);

function move(delta: number): void {
  const length = flat.value.length;
  if (length === 0) return;
  activeIndex.value = (activeIndex.value + delta + length) % length;
  void nextTick(() => {
    const item = activeItem.value;
    if (!item) return;
    document.getElementById(`command-item-${item.id}`)?.scrollIntoView?.({ block: "nearest" });
  });
}

function execute(item: CommandItem | null = activeItem.value): void {
  if (!item) return;
  void item.run();
  emit("update:open", false);
}

function onKeydown(event: KeyboardEvent): void {
  if (event.key === "ArrowDown") {
    event.preventDefault();
    move(1);
  } else if (event.key === "ArrowUp") {
    event.preventDefault();
    move(-1);
  } else if (event.key === "Enter") {
    event.preventDefault();
    execute();
  } else if (event.key === "Escape") {
    emit("update:open", false);
  }
}
</script>

<template>
  <DialogRoot :open="open" @update:open="emit('update:open', $event)">
    <DialogPortal>
      <DialogOverlay class="fixed inset-0 z-50 bg-base-100/80" />
      <DialogContent
        class="fixed left-1/2 top-[12vh] z-[51] grid max-h-[70vh] w-[min(560px,calc(100vw-32px))] -translate-x-1/2 gap-3 rounded-xs border border-line-strong bg-base-300 p-4 text-base-content max-sm:inset-0 max-sm:h-screen max-sm:max-h-screen max-sm:w-screen max-sm:translate-x-0 max-sm:rounded-none max-sm:border-0"
        data-testid="command-palette"
        @keydown.escape="emit('update:open', false)"
      >
        <DialogTitle class="sr-only">{{ t("command.title") }}</DialogTitle>
        <DialogDescription class="sr-only">{{ t("command.description") }}</DialogDescription>

        <input
          ref="inputRef"
          v-model="query"
          class="input input-md h-9 w-full"
          data-testid="command-input"
          type="text"
          role="combobox"
          aria-autocomplete="list"
          :aria-expanded="true"
          aria-controls="command-list"
          :aria-activedescendant="activeItem ? `command-item-${activeItem.id}` : undefined"
          :placeholder="t('command.placeholder')"
          autocomplete="off"
          spellcheck="false"
          @keydown="onKeydown"
        />

        <div
          id="command-list"
          class="grid gap-2 overflow-y-auto"
          role="listbox"
          :aria-label="t('command.title')"
        >
          <div
            v-for="group in groups"
            :key="group.key"
            class="grid gap-px"
            role="group"
            :aria-labelledby="`command-group-${group.key}`"
          >
            <p :id="`command-group-${group.key}`" class="px-2 py-1 text-2xs text-faint">
              {{ t(commandGroupLabelKey(group.key)) }}
            </p>
            <button
              v-for="item in group.items"
              :id="`command-item-${item.id}`"
              :key="item.id"
              type="button"
              role="option"
              class="flex min-h-8 items-center justify-between gap-2 border border-transparent bg-transparent px-3 text-left text-sm text-base-content max-sm:min-h-11"
              :class="{ 'border-line-strong bg-base-200': item === activeItem }"
              :aria-selected="item === activeItem"
              :data-testid="`command-item-${item.id}`"
              @click="execute(item)"
              @mousemove="activeIndex = flat.indexOf(item)"
            >
              <span>{{ item.label }}</span>
              <span v-if="item.hint" class="text-xs text-muted">{{ item.hint }}</span>
            </button>
          </div>
        </div>

        <p v-if="flat.length === 0" class="text-sm text-muted">
          {{ t("command.empty") }}
        </p>
      </DialogContent>
    </DialogPortal>
  </DialogRoot>
</template>

