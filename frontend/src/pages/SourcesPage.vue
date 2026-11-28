<script setup lang="ts">
import { computed, ref } from "vue";
import { useI18n } from "vue-i18n";
import { useQuery, useQueryClient } from "@tanstack/vue-query";
import { listLibraries } from "@/api/libraries";
import { normalizeError } from "@/api/normalize";
import { queryKeys } from "@/api/query-keys";
import { deleteSource, listSources, testSource } from "@/api/sources";
import AppButton from "@/components/base/AppButton.vue";
import CapabilityChips from "@/components/base/CapabilityChips.vue";
import ConfirmDialog from "@/components/base/ConfirmDialog.vue";
import EmptyState from "@/components/base/EmptyState.vue";
import ErrorState from "@/components/base/ErrorState.vue";
import PathText from "@/components/base/PathText.vue";
import RelativeTime from "@/components/base/RelativeTime.vue";
import SourceStatus from "@/components/base/SourceStatus.vue";
import PreflightDialog from "@/components/sources/PreflightDialog.vue";
import SourceFormDrawer from "@/components/sources/SourceFormDrawer.vue";
import type { Library } from "@/domain/library";
import type { Source } from "@/domain/source";
import { translateError } from "@/i18n/errors";
import { sourceTypeLabelKey } from "@/lib/labels";
import { useToastStore } from "@/stores/toast";

const { t } = useI18n();
const translate = (key: string): string => t(key);
const queryClient = useQueryClient();
const toast = useToastStore();

const sourcesQuery = useQuery({ queryKey: queryKeys.sources, queryFn: listSources });
const librariesQuery = useQuery({ queryKey: queryKeys.libraries, queryFn: listLibraries });

const sources = computed<Source[]>(() => sourcesQuery.data.value ?? []);
const libraries = computed<Library[]>(() => librariesQuery.data.value ?? []);
const loading = computed(() => sourcesQuery.isPending.value);
const queryError = computed(() =>
  sourcesQuery.error.value ? normalizeError(sourcesQuery.error.value) : null,
);

const formOpen = ref(false);
const editingSource = ref<Source | null>(null);
const preflightTarget = ref<Source | null>(null);
const deleteTarget = ref<Source | null>(null);
const deleting = ref(false);
const deleteError = ref("");
const refreshing = ref(false);

const deleteReferences = computed<Library[]>(() => {
  const target = deleteTarget.value;
  if (!target) return [];
  return libraries.value.filter((library) => library.endpoint_id === target.id);
});

const preflightRoots = computed<string[]>(() => {
  const target = preflightTarget.value;
  if (!target) return [];
  return libraries.value
    .filter((library) => library.endpoint_id === target.id)
    .map((library) => library.root_path);
});

function openCreate(): void {
  editingSource.value = null;
  formOpen.value = true;
}

function openEdit(source: Source): void {
  editingSource.value = source;
  formOpen.value = true;
}

function openPreflight(source: Source): void {
  preflightTarget.value = source;
}

function openDelete(source: Source): void {
  deleteTarget.value = source;
  deleteError.value = "";
}

function onFormOpenChange(open: boolean): void {
  formOpen.value = open;
  if (!open) editingSource.value = null;
}

function onDeleteOpenChange(open: boolean): void {
  if (!open) {
    deleteTarget.value = null;
    deleteError.value = "";
  }
}

function onPreflightOpenChange(open: boolean): void {
  if (!open) preflightTarget.value = null;
}

async function invalidateAssets(): Promise<void> {
  await Promise.all([
    queryClient.invalidateQueries({ queryKey: queryKeys.sources }),
    queryClient.invalidateQueries({ queryKey: queryKeys.libraries }),
    queryClient.invalidateQueries({ queryKey: queryKeys.libraryRoot }),
  ]);
}

async function runTest(source: Source): Promise<void> {
  try {
    const result = await testSource(source.id);
    toast.push(result.ok ? "success" : "error", result.message);
  } catch (error) {
    const appError = normalizeError(error);
    toast.push("error", translateError(translate, appError.code, appError.message));
  }
  await invalidateAssets();
}

async function onSaved(saved: Source): Promise<void> {
  const wasEditing = editingSource.value !== null;
  toast.push("success", wasEditing ? t("source.updated") : t("source.created"));
  formOpen.value = false;
  editingSource.value = null;
  await invalidateAssets();
  await runTest(saved);
}

async function refreshAll(): Promise<void> {
  if (refreshing.value) return;
  refreshing.value = true;
  let failures = 0;
  try {
    for (const source of sources.value) {
      try {
        const result = await testSource(source.id);
        if (!result.ok) failures += 1;
      } catch {
        failures += 1;
      }
    }
  } finally {
    await invalidateAssets();
    refreshing.value = false;
    if (failures > 0) {
      toast.push("error", t("source.refreshPartial", { count: failures }));
    } else {
      toast.push("success", t("source.refreshed"));
    }
  }
}

async function confirmDelete(): Promise<void> {
  const target = deleteTarget.value;
  if (!target || deleting.value || deleteReferences.value.length > 0) return;
  deleting.value = true;
  deleteError.value = "";
  try {
    await deleteSource(target.id);
    toast.push("success", t("source.deleted"));
    deleteTarget.value = null;
    await invalidateAssets();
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

async function onPreflighted(): Promise<void> {
  await invalidateAssets();
}
</script>

<template>
  <div class="page sources-page">
    <header class="sources-page__header">
      <div class="sources-page__heading">
        <h1>{{ t("source.title") }}</h1>
        <p>{{ t("source.description") }}</p>
      </div>
      <div class="sources-page__actions">
        <AppButton
          data-testid="source-refresh"
          :disabled="refreshing"
          :loading="refreshing"
          @click="refreshAll"
        >
          {{ t("source.refresh") }}
        </AppButton>
        <AppButton data-testid="source-add" variant="primary" @click="openCreate">
          {{ t("source.add") }}
        </AppButton>
      </div>
    </header>

    <ErrorState
      v-if="queryError"
      :code="queryError.code"
      :title="t('source.title')"
      :message="queryError.message"
      retryable
      @retry="sourcesQuery.refetch()"
    />
    <p v-else-if="loading" class="sources-page__loading">{{ t("common.loading") }}</p>
    <EmptyState
      v-else-if="sources.length === 0"
      :title="t('source.emptyTitle')"
      :description="t('source.emptyBody')"
    >
      <AppButton variant="primary" @click="openCreate">{{ t("source.add") }}</AppButton>
    </EmptyState>
    <div v-else class="sources-page__grid">
      <article
        v-for="source in sources"
        :key="source.id"
        class="source-card"
        :data-testid="`source-card-${source.id}`"
      >
        <header class="source-card__header">
          <h2 class="source-card__name">{{ source.name }}</h2>
          <div class="source-card__status">
            <span class="source-card__status-label">{{ t("common.status") }}</span>
            <SourceStatus :source="source" />
          </div>
        </header>

        <dl class="source-card__fields">
          <div class="source-card__field">
            <dt>{{ t("source.type") }}</dt>
            <dd>{{ t(sourceTypeLabelKey(source.type)) }}</dd>
          </div>
          <div class="source-card__field source-card__field--address">
            <dt>{{ t("source.address") }}</dt>
            <dd>
              <PathText
                :path="source.type === 'local' ? (source.base_path ?? '') : (source.base_url ?? '')"
              />
            </dd>
          </div>
          <div class="source-card__field source-card__field--capabilities">
            <dt>{{ t("source.capabilities") }}</dt>
            <dd><CapabilityChips :capabilities="source.capabilities" /></dd>
          </div>
          <div class="source-card__field">
            <dt>{{ t("source.lastChecked") }}</dt>
            <dd><RelativeTime :ms="source.last_checked_at_ms" /></dd>
          </div>
        </dl>

        <div class="source-card__actions">
          <AppButton
            :data-testid="`source-test-${source.id}`"
            variant="ghost"
            @click="runTest(source)"
          >
            {{ t("source.testConnection") }}
          </AppButton>
          <AppButton
            :data-testid="`source-preflight-${source.id}`"
            variant="ghost"
            @click="openPreflight(source)"
          >
            {{ t("source.preflight") }}
          </AppButton>
          <AppButton
            :data-testid="`source-edit-${source.id}`"
            variant="ghost"
            @click="openEdit(source)"
          >
            {{ t("common.edit") }}
          </AppButton>
          <AppButton
            :data-testid="`source-delete-${source.id}`"
            variant="danger"
            @click="openDelete(source)"
          >
            {{ t("common.delete") }}
          </AppButton>
        </div>
      </article>
    </div>

    <SourceFormDrawer
      :open="formOpen"
      v-bind="editingSource ? { source: editingSource } : {}"
      @update:open="onFormOpenChange"
      @saved="onSaved"
    />
    <PreflightDialog
      v-if="preflightTarget"
      :open="true"
      :source="preflightTarget"
      :library-roots="preflightRoots"
      @update:open="onPreflightOpenChange"
      @preflighted="onPreflighted"
    />
    <ConfirmDialog
      :open="Boolean(deleteTarget)"
      :title="t('source.deleteTitle')"
      :description="t('source.deleteBody')"
      :confirm-label="t('common.delete')"
      :cancel-label="t('common.cancel')"
      danger
      :confirm-disabled="deleteReferences.length > 0 || deleting"
      @update:open="onDeleteOpenChange"
      @confirm="confirmDelete"
    >
      <template v-if="deleteReferences.length || deleteError">
        <p v-if="deleteReferences.length" class="sources-page__delete-warning">
          {{ t("source.deleteReferenced") }}
        </p>
        <ul v-if="deleteReferences.length" class="sources-page__delete-list">
          <li v-for="reference in deleteReferences" :key="reference.id">
            {{ reference.name }} <PathText :path="reference.root_path" />
          </li>
        </ul>
        <p v-if="deleteError" class="sources-page__delete-error" role="alert">
          {{ deleteError }}
        </p>
      </template>
    </ConfirmDialog>
  </div>
</template>

<style scoped>
.sources-page {
  display: grid;
  gap: var(--space-5);
}

.sources-page__header {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--space-4);
}

.sources-page__heading {
  display: grid;
  gap: var(--space-2);
}

.sources-page__heading h1 {
  font-size: var(--text-2xl);
}

.sources-page__heading p {
  max-width: 60ch;
  color: var(--text-muted);
  font-size: var(--text-sm);
}

.sources-page__actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-3);
}

.sources-page__loading {
  color: var(--text-muted);
  font-size: var(--text-sm);
}

.sources-page__grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: var(--space-4);
}

.source-card {
  display: grid;
  min-width: 0;
  align-content: start;
  gap: var(--space-4);
  padding: var(--space-4);
  border: 1px solid var(--line);
  border-radius: var(--radius-2);
  background: var(--surface-1);
}

.source-card__header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--space-3);
}

.source-card__status {
  display: grid;
  justify-items: start;
  gap: var(--space-1);
}

.source-card__status-label {
  color: var(--text-muted);
  font-size: var(--text-xs);
}

.source-card__name {
  min-width: 0;
  font-size: var(--text-lg);
  overflow-wrap: anywhere;
}

.source-card__fields {
  display: grid;
  gap: var(--space-3);
  margin: 0;
}

.source-card__field {
  display: grid;
  grid-template-columns: minmax(5rem, 0.7fr) minmax(0, 1.3fr);
  align-items: start;
  gap: var(--space-3);
  font-size: var(--text-sm);
}

.source-card__field dt {
  color: var(--text-muted);
}

.source-card__field dd {
  min-width: 0;
  margin: 0;
}

.source-card__field--address dd {
  overflow: hidden;
}

.source-card__field--capabilities dd {
  min-width: 0;
}

.source-card__actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
  padding-top: var(--space-3);
  border-top: 1px solid var(--line);
}

.sources-page__delete-warning {
  color: var(--warning);
}

.sources-page__delete-list {
  margin: 0;
  padding-left: var(--space-4);
  color: var(--text-muted);
}

.sources-page__delete-error {
  color: var(--danger);
}

@media (max-width: 1023px) {
  .sources-page__grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 639px) {
  .sources-page__grid {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
