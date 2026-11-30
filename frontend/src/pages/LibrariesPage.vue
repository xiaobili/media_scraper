<script setup lang="ts">
import { computed, ref } from "vue";
import { useI18n } from "vue-i18n";
import { useQuery, useQueryClient } from "@tanstack/vue-query";
import { RouterLink, useRouter } from "vue-router";
import { deleteLibrary, listLibraries } from "@/api/libraries";
import { normalizeError } from "@/api/normalize";
import { queryKeys } from "@/api/query-keys";
import { listSources } from "@/api/sources";
import AppButton from "@/components/base/AppButton.vue";
import ConfirmDialog from "@/components/base/ConfirmDialog.vue";
import EmptyState from "@/components/base/EmptyState.vue";
import ErrorState from "@/components/base/ErrorState.vue";
import PathText from "@/components/base/PathText.vue";
import ReadOnlyBadge from "@/components/base/ReadOnlyBadge.vue";
import RelativeTime from "@/components/base/RelativeTime.vue";
import type { Library } from "@/domain/library";
import type { Source } from "@/domain/source";
import { translateError } from "@/i18n/errors";
import { formatCount } from "@/lib/format";
import { mediaTypeLabelKey } from "@/lib/labels";
import { useToastStore } from "@/stores/toast";

const { t } = useI18n();
const translate = (key: string): string => t(key);
const router = useRouter();
const queryClient = useQueryClient();
const toast = useToastStore();

const librariesQuery = useQuery({
  queryKey: queryKeys.libraries,
  queryFn: listLibraries,
});
const sourcesQuery = useQuery({
  queryKey: queryKeys.sources,
  queryFn: listSources,
});

const libraries = computed<Library[]>(() => librariesQuery.data.value ?? []);
const sources = computed<Source[]>(() => sourcesQuery.data.value ?? []);
const loading = computed(() => librariesQuery.isPending.value);
const queryError = computed(() =>
  librariesQuery.error.value ? normalizeError(librariesQuery.error.value) : null,
);

const deleteTarget = ref<Library | null>(null);
const deleting = ref(false);
const deleteError = ref("");

const deleteRequiresName = computed(() =>
  Boolean(deleteTarget.value && deleteTarget.value.stats.series > 0),
);

function sourceName(library: Library): string {
  return sources.value.find((source) => source.id === library.endpoint_id)?.name ?? "—";
}

function createLibrary(): void {
  void router.push({ name: "libraryNew" });
}

function openDetail(library: Library): void {
  void router.push({ name: "libraryDetail", params: { id: library.id } });
}

function openDelete(library: Library): void {
  deleteTarget.value = library;
  deleteError.value = "";
}

function onDeleteOpenChange(open: boolean): void {
  if (!open) {
    deleteTarget.value = null;
    deleteError.value = "";
  }
}

async function confirmDelete(): Promise<void> {
  const target = deleteTarget.value;
  if (!target || deleting.value) return;
  deleting.value = true;
  deleteError.value = "";
  try {
    await deleteLibrary(target.id);
    toast.push("success", t("library.deleted"));
    deleteTarget.value = null;
    queryClient.removeQueries({ queryKey: queryKeys.library(target.id) });
    await queryClient.invalidateQueries({ queryKey: queryKeys.libraries });
  } catch (error) {
    const appError = normalizeError(error);
    deleteError.value =
      appError.code === 40901
        ? appError.message
        : translateError(translate, appError.code, appError.message);
  } finally {
    deleting.value = false;
  }
}
</script>

<template>
  <div class="page libraries-page grid gap-5">
    <header class="flex flex-wrap items-start justify-between gap-4">
      <div class="grid gap-2">
        <h1 class="text-[32px]">{{ t("library.title") }}</h1>
        <p class="max-w-[60ch] text-sm text-muted">{{ t("library.description") }}</p>
      </div>
      <AppButton data-testid="library-create" variant="primary" @click="createLibrary">
        {{ t("library.add") }}
      </AppButton>
    </header>

    <ErrorState
      v-if="queryError"
      :code="queryError.code"
      :title="t('library.title')"
      :message="queryError.message"
      retryable
      @retry="librariesQuery.refetch()"
    />
    <p v-else-if="loading" class="text-sm text-muted">{{ t("common.loading") }}</p>
    <EmptyState
      v-else-if="libraries.length === 0"
      :title="t('library.emptyTitle')"
      :description="t('library.emptyBody')"
    >
      <AppButton variant="primary" @click="createLibrary">{{ t("library.add") }}</AppButton>
    </EmptyState>
    <div v-else data-testid="libraries-matrix" class="overflow-x-auto">
      <table class="table table-sm">
        <thead>
          <tr>
            <th>{{ t("library.title") }}</th>
            <th>{{ t("library.mediaType") }}</th>
            <th>{{ t("library.source") }}</th>
            <th>{{ t("library.rootPath") }}</th>
            <th>{{ t("library.lastScan") }}</th>
            <th>{{ t("common.status") }}</th>
            <th class="text-right">{{ t("common.actions") }}</th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="library in libraries"
            :key="library.id"
            class="cursor-pointer"
            :data-testid="`library-row-${library.id}`"
            @click="openDetail(library)"
          >
            <td class="min-w-44">
              <RouterLink
                class="font-semibold"
                :to="{ name: 'libraryDetail', params: { id: library.id } }"
                @click.stop
              >
                {{ library.name }}
              </RouterLink>
              <p class="text-xs text-muted">
                {{ formatCount(library.stats.series) }} {{ t("library.stats.series") }}
              </p>
            </td>
            <td>{{ t(mediaTypeLabelKey(library.media_type)) }}</td>
            <td>{{ sourceName(library) }}</td>
            <td class="min-w-52">
              <PathText :path="library.root_path" />
            </td>
            <td><RelativeTime :ms="library.last_scan_at_ms" /></td>
            <td>
              <ReadOnlyBadge
                :writable="library.effective_writable"
                :reason="library.read_only_reason"
              />
            </td>
            <td>
              <div class="flex justify-end gap-2">
                <AppButton
                  :data-testid="`library-view-${library.id}`"
                  variant="ghost"
                  @click.stop="openDetail(library)"
                >
                  {{ t("library.overview") }}
                </AppButton>
                <AppButton
                  :data-testid="`library-delete-${library.id}`"
                  variant="danger"
                  @click.stop="openDelete(library)"
                >
                  {{ t("common.delete") }}
                </AppButton>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <ConfirmDialog
      :open="Boolean(deleteTarget)"
      :title="t('library.deleteTitle')"
      :description="t('library.deleteBody')"
      :confirm-label="t('common.delete')"
      :cancel-label="t('common.cancel')"
      danger
      :require-text="deleteRequiresName ? deleteTarget?.name : undefined"
      :require-text-label="t('library.deleteNamePrompt')"
      :confirm-disabled="deleting"
      @update:open="onDeleteOpenChange"
      @confirm="confirmDelete"
    >
      <p v-if="deleteError" class="text-error" role="alert">
        {{ deleteError }}
      </p>
    </ConfirmDialog>
  </div>
</template>
