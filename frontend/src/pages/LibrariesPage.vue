<script setup lang="ts">
import { computed, ref } from "vue";
import { useI18n } from "vue-i18n";
import { useQuery, useQueryClient } from "@tanstack/vue-query";
import { useRouter } from "vue-router";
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

function onRowKeydown(event: KeyboardEvent, library: Library): void {
  if (event.target !== event.currentTarget) return;
  openDetail(library);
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
  <div class="page libraries-page">
    <header class="libraries-page__header">
      <div class="libraries-page__heading">
        <h1>{{ t("library.title") }}</h1>
        <p>{{ t("library.description") }}</p>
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
    <p v-else-if="loading" class="libraries-page__loading">{{ t("common.loading") }}</p>
    <EmptyState
      v-else-if="libraries.length === 0"
      :title="t('library.emptyTitle')"
      :description="t('library.emptyBody')"
    >
      <AppButton variant="primary" @click="createLibrary">{{ t("library.add") }}</AppButton>
    </EmptyState>
    <div v-else class="table-wrap">
      <table class="data-table data-table--cards libraries-table">
        <thead>
          <tr>
            <th>{{ t("library.name") }}</th>
            <th>{{ t("library.mediaType") }}</th>
            <th>{{ t("library.source") }}</th>
            <th>{{ t("library.rootPath") }}</th>
            <th>{{ t("common.status") }}</th>
            <th>{{ t("library.lastScan") }}</th>
            <th>{{ t("common.actions") }}</th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="library in libraries"
            :key="library.id"
            class="libraries-table__row"
            tabindex="0"
            :data-testid="`library-row-${library.id}`"
            @click="openDetail(library)"
            @keydown.enter="onRowKeydown($event, library)"
          >
            <td :data-label="t('library.name')">
              <div class="libraries-table__name">{{ library.name }}</div>
              <div class="libraries-table__stats">
                {{ formatCount(library.stats.series) }} {{ t("library.stats.series") }}
              </div>
            </td>
            <td :data-label="t('library.mediaType')">
              {{ t(mediaTypeLabelKey(library.media_type)) }}
            </td>
            <td :data-label="t('library.source')">{{ sourceName(library) }}</td>
            <td :data-label="t('library.rootPath')"><PathText :path="library.root_path" /></td>
            <td :data-label="t('common.status')">
              <ReadOnlyBadge
                :writable="library.effective_writable"
                :reason="library.read_only_reason"
              />
            </td>
            <td :data-label="t('library.lastScan')">
              <RelativeTime :ms="library.last_scan_at_ms" />
            </td>
            <td :data-label="t('common.actions')">
              <div class="libraries-table__actions">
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
      <p v-if="deleteError" class="libraries-page__delete-error" role="alert">
        {{ deleteError }}
      </p>
    </ConfirmDialog>
  </div>
</template>

<style scoped>
.libraries-page {
  display: grid;
  gap: var(--space-5);
}

.libraries-page__header {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--space-4);
}

.libraries-page__heading {
  display: grid;
  gap: var(--space-2);
}

.libraries-page__heading h1 {
  font-size: var(--text-2xl);
}

.libraries-page__heading p {
  max-width: 60ch;
  color: var(--text-muted);
  font-size: var(--text-sm);
}

.libraries-page__loading {
  color: var(--text-muted);
  font-size: var(--text-sm);
}

.table-wrap {
  overflow-x: auto;
}

.data-table {
  width: 100%;
  border-collapse: collapse;
  font-size: var(--text-sm);
}

.data-table th,
.data-table td {
  padding: var(--space-2) var(--space-3);
  border-bottom: 1px solid var(--line);
  text-align: left;
  vertical-align: middle;
}

.data-table th {
  color: var(--text-muted);
  font-size: var(--text-xs);
  font-weight: var(--weight-medium);
  white-space: nowrap;
}

.libraries-table__row {
  cursor: pointer;
}

.libraries-table__row:hover {
  background: var(--surface-1);
}

.libraries-table__name {
  font-weight: var(--weight-medium);
  white-space: nowrap;
}

.libraries-table__stats {
  color: var(--text-faint);
  font-size: var(--text-2xs);
}

.libraries-table__actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-1);
}

.libraries-page__delete-error {
  color: var(--danger);
}
</style>
