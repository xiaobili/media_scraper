<script setup lang="ts">
import {
  DialogContent,
  DialogDescription,
  DialogOverlay,
  DialogPortal,
  DialogRoot,
  DialogTitle,
} from "reka-ui";
import { Folder, ChevronUp } from "@lucide/vue";
import { computed, ref, watch } from "vue";
import { useI18n } from "vue-i18n";
import { listServerEntries, listSourceEntries, type BrowseEntry } from "@/api/filesystem";
import { normalizeError } from "@/api/normalize";
import { translateError } from "@/i18n/errors";
import { normalizePosixPath } from "@/lib/paths";

const props = withDefaults(
  defineProps<{
    open: boolean;
    mode: "source" | "server";
    sourceId?: number | null;
    startPath?: string | null;
    rootPath?: string | null;
    title?: string | undefined;
  }>(),
  { sourceId: null, startPath: "/", rootPath: "/", title: undefined },
);

const emit = defineEmits<{
  "update:open": [value: boolean];
  select: [path: string];
}>();

const { t } = useI18n();
const translate = (key: string): string => t(key);

const currentPath = ref("/");
const pathDraft = ref("/");
const entries = ref<BrowseEntry[]>([]);
const loading = ref(false);
const error = ref("");
let requestToken = 0;

const rootPath = computed(() => safeNormalize(props.rootPath));
const titleText = computed(() => props.title ?? t("pathPicker.title"));

function safeNormalize(value: string | null | undefined): string {
  try {
    return normalizePosixPath(value?.trim() || "/");
  } catch {
    return "/";
  }
}

function isWithinRoot(path: string): boolean {
  const root = rootPath.value;
  return root === "/" || path === root || path.startsWith(`${root}/`);
}

const crumbs = computed(() => {
  const root = rootPath.value;
  const items = [{ label: root === "/" ? t("pathPicker.root") : root, path: root }];
  if (!isWithinRoot(currentPath.value)) return items;
  const rest =
    currentPath.value === root
      ? []
      : currentPath.value.slice(root === "/" ? 1 : root.length + 1).split("/");
  let accumulated = root === "/" ? "" : root;
  for (const segment of rest) {
    if (!segment) continue;
    accumulated += `/${segment}`;
    items.push({ label: segment, path: accumulated });
  }
  return items;
});

const canGoUp = computed(
  () => isWithinRoot(currentPath.value) && currentPath.value !== rootPath.value,
);

const canSelect = computed(() => !loading.value && !error.value);

async function load(path: string): Promise<void> {
  if (props.mode === "source" && props.sourceId === null) {
    error.value = t("pathPicker.sourceRequired");
    return;
  }
  let normalized: string;
  try {
    normalized = normalizePosixPath(path);
  } catch {
    error.value = t("pathPicker.outsideRoot");
    return;
  }
  if (!isWithinRoot(normalized)) {
    error.value = t("pathPicker.outsideRoot");
    return;
  }

  const token = ++requestToken;
  loading.value = true;
  error.value = "";
  try {
    const next =
      props.mode === "source"
        ? await listSourceEntries(props.sourceId as number, normalized, true)
        : await listServerEntries(normalized, true);
    if (token !== requestToken) return;
    currentPath.value = normalized;
    pathDraft.value = normalized;
    entries.value = next;
  } catch (cause) {
    if (token !== requestToken) return;
    const appError = normalizeError(cause);
    error.value = translateError(translate, appError.code, appError.message);
  } finally {
    if (token === requestToken) loading.value = false;
  }
}

function goUp(): void {
  if (!canGoUp.value) return;
  const index = currentPath.value.lastIndexOf("/");
  const parent = index <= 0 ? "/" : currentPath.value.slice(0, index);
  void load(parent);
}

function goToDraft(): void {
  void load(pathDraft.value.trim() || "/");
}

function selectCurrent(): void {
  if (!canSelect.value) return;
  emit("select", currentPath.value);
  emit("update:open", false);
}

watch(
  () => [props.open, props.startPath, props.mode, props.sourceId] as const,
  ([open]) => {
    if (!open) return;
    void load(safeNormalize(props.startPath));
  },
  { immediate: true },
);
</script>

<template>
  <DialogRoot :open="open" @update:open="emit('update:open', $event)">
    <DialogPortal>
      <DialogOverlay class="fixed inset-0 z-[1000] bg-base-100/80" />
      <DialogContent
        class="fixed left-1/2 top-[10vh] z-[1001] grid max-h-[76vh] w-[min(640px,calc(100vw-32px))] -translate-x-1/2 gap-3 rounded-xs border border-line-strong bg-base-300 p-4 text-base-content"
        data-testid="path-picker"
        @keydown.escape="emit('update:open', false)"
      >
        <div class="grid gap-1">
          <DialogTitle class="m-0 text-lg font-semibold">{{ titleText }}</DialogTitle>
          <DialogDescription class="m-0 text-sm text-muted">
            {{ t("pathPicker.description") }}
          </DialogDescription>
        </div>

        <nav
          class="flex flex-wrap items-center gap-1 text-sm"
          :aria-label="t('pathPicker.pathLabel')"
        >
          <template v-for="(crumb, index) in crumbs" :key="crumb.path">
            <span v-if="index > 0" class="text-faint" aria-hidden="true">/</span>
            <button
              type="button"
              class="btn btn-ghost btn-xs font-mono"
              :disabled="crumb.path === currentPath"
              :data-testid="`path-crumb-${index}`"
              @click="void load(crumb.path)"
            >
              {{ crumb.label }}
            </button>
          </template>
          <button
            type="button"
            class="btn btn-ghost btn-xs ml-auto gap-1"
            data-testid="path-picker-up"
            :disabled="!canGoUp"
            @click="goUp"
          >
            <ChevronUp :size="14" aria-hidden="true" />
            {{ t("pathPicker.up") }}
          </button>
        </nav>

        <div class="flex items-center gap-2">
          <label class="sr-only" for="path-picker-input">{{ t("pathPicker.pathLabel") }}</label>
          <input
            id="path-picker-input"
            v-model="pathDraft"
            class="input input-sm w-full font-mono"
            data-testid="path-picker-input"
            type="text"
            autocomplete="off"
            spellcheck="false"
            @keydown.enter.prevent="goToDraft"
          />
          <button type="button" class="btn btn-sm" @click="goToDraft">
            {{ t("pathPicker.go") }}
          </button>
        </div>

        <p v-if="error" class="m-0 text-sm text-error" role="alert" data-testid="path-picker-error">
          {{ error }}
        </p>

        <div class="min-h-40 overflow-y-auto rounded-xs border border-line bg-base-200">
          <p v-if="loading" class="m-0 p-3 text-sm text-muted" data-testid="path-picker-loading">
            {{ t("pathPicker.loading") }}
          </p>
          <p
            v-else-if="entries.length === 0 && !error"
            class="m-0 p-3 text-sm text-muted"
            data-testid="path-picker-empty"
          >
            {{ t("pathPicker.empty") }}
          </p>
          <ul v-else class="menu m-0 w-full p-1" data-testid="path-picker-list">
            <li v-for="entry in entries" :key="entry.path">
              <button
                type="button"
                class="font-mono"
                :data-testid="`path-entry-${entry.name}`"
                @click="void load(entry.path)"
              >
                <Folder :size="16" aria-hidden="true" />
                <span>{{ entry.name }}</span>
              </button>
            </li>
          </ul>
        </div>

        <div class="flex justify-end gap-3">
          <button type="button" class="btn btn-sm" @click="emit('update:open', false)">
            {{ t("common.cancel") }}
          </button>
          <button
            type="button"
            class="btn btn-primary btn-sm"
            data-testid="path-picker-select"
            :disabled="!canSelect"
            @click="selectCurrent"
          >
            {{ t("pathPicker.select") }}
          </button>
        </div>
      </DialogContent>
    </DialogPortal>
  </DialogRoot>
</template>
