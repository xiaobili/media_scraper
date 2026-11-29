<script setup lang="ts">
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/vue-query";
import { computed, ref, watch } from "vue";
import { useI18n } from "vue-i18n";
import { RouterLink, useRoute, useRouter } from "vue-router";
import { listLibraries } from "@/api/libraries";
import { normalizeError } from "@/api/normalize";
import {
  executePlan,
  listPlanSummaries,
  retryFailedPlanItems,
  undoPlan,
  type PlanFilters,
} from "@/api/plans";
import { queryKeys } from "@/api/query-keys";
import AppButton from "@/components/base/AppButton.vue";
import ConfirmDialog from "@/components/base/ConfirmDialog.vue";
import EmptyState from "@/components/base/EmptyState.vue";
import ErrorState from "@/components/base/ErrorState.vue";
import RelativeTime from "@/components/base/RelativeTime.vue";
import StatusBadge from "@/components/base/StatusBadge.vue";
import { planStatusSchema, type PlanSummary } from "@/domain/plan";
import { translateError } from "@/i18n/errors";
import { formatCount } from "@/lib/format";
import {
  planKindLabelKey,
  planModeLabelKey,
  planStatusLabelKey,
  toneForPlanStatus,
} from "@/lib/labels";
import {
  changePlanFilters,
  parsePlanFilters,
  planFilterQuery,
  type PlanFilterPatch,
} from "@/lib/plan-filters";
import { readLastReviewLibrary } from "@/lib/review-entry";
import { useToastStore } from "@/stores/toast";

const { t } = useI18n();
const translate = (key: string): string => t(key);
const route = useRoute();
const router = useRouter();
const queryClient = useQueryClient();
const toast = useToastStore();

const filters = computed(() => parsePlanFilters(route.query));

const librariesQuery = useQuery({
  queryKey: queryKeys.libraries,
  queryFn: listLibraries,
  staleTime: 60_000,
});

const libraries = computed(() => librariesQuery.data.value ?? []);

const resolvedLibraryId = computed<number | null>(() => {
  if (librariesQuery.data.value === undefined) return null;
  const requested = filters.value.library_id;
  if (requested !== undefined && libraries.value.some((item) => item.id === requested)) {
    return requested;
  }
  const remembered = readLastReviewLibrary();
  if (remembered !== null && libraries.value.some((item) => item.id === remembered)) {
    return remembered;
  }
  return libraries.value[0]?.id ?? null;
});

watch(
  resolvedLibraryId,
  (id) => {
    if (id === null) return;
    if (filters.value.library_id === id) return;
    void router.replace({
      query: planFilterQuery(changePlanFilters(filters.value, { library_id: id })),
    });
  },
  { immediate: true },
);

const effectiveFilters = computed<PlanFilters>(() => {
  const next: PlanFilters = { page: filters.value.page, page_size: filters.value.page_size };
  if (filters.value.library_id !== undefined) next.library_id = filters.value.library_id;
  if (filters.value.status !== undefined) next.status = filters.value.status;
  return next;
});

const plansQuery = useQuery({
  queryKey: computed(() => queryKeys.plans(effectiveFilters.value)),
  queryFn: ({ signal }) => listPlanSummaries(effectiveFilters.value, { signal }),
  enabled: computed(
    () =>
      filters.value.library_id !== undefined &&
      libraries.value.some((item) => item.id === filters.value.library_id),
  ),
  placeholderData: keepPreviousData,
  staleTime: 10_000,
});

const plans = computed<PlanSummary[]>(() => plansQuery.data.value?.items ?? []);
const total = computed(() => plansQuery.data.value?.total ?? 0);
const pageCount = computed(() => Math.max(1, Math.ceil(total.value / filters.value.page_size)));
const library = computed(
  () => libraries.value.find((item) => item.id === filters.value.library_id) ?? null,
);
const readOnly = computed(() => !library.value || !library.value.effective_writable);
const readOnlyReason = computed(() => library.value?.read_only_reason ?? t("plan.readOnlyUnknown"));

const librariesError = computed(() => {
  const error = librariesQuery.error.value;
  return error ? normalizeError(error) : null;
});
const plansError = computed(() => {
  const error = plansQuery.error.value;
  return error ? normalizeError(error) : null;
});
const loading = computed(() => plansQuery.isPending.value);

const statusOptions = planStatusSchema.options;

type QuickAction = "execute" | "retry" | "undo";

function quickAction(plan: PlanSummary): QuickAction | null {
  if (plan.kind !== "apply") return null;
  if (plan.status === "confirmed") return "execute";
  if (plan.status === "partial" || plan.status === "failed") return "retry";
  if (plan.status === "completed") return "undo";
  return null;
}

function quickLabel(action: QuickAction): string {
  if (action === "execute") return t("plan.actions.execute");
  if (action === "retry") return t("plan.actions.retry");
  return t("plan.actions.undo");
}

function quickLabelFor(plan: PlanSummary): string {
  const action = quickAction(plan);
  return action === null ? "" : quickLabel(action);
}

function itemCount(plan: PlanSummary): string {
  return plan.summary.items !== undefined
    ? formatCount(plan.summary.items)
    : t("common.notAvailable");
}

const executeTarget = ref<PlanSummary | null>(null);
const undoTarget = ref<PlanSummary | null>(null);
const actionLocked = ref(false);
const actionError = ref("");

function handleActionError(error: unknown): void {
  const appError = normalizeError(error);
  actionError.value = translateError(translate, appError.code, appError.message);
}

const executeMutation = useMutation({
  mutationFn: (id: number) => executePlan(id),
  onMutate: () => {
    actionError.value = "";
  },
  onSuccess: () => {
    toast.push("success", t("plan.execute.started"));
    void queryClient.invalidateQueries({ queryKey: queryKeys.plansRoot });
    void queryClient.invalidateQueries({ queryKey: queryKeys.tasksRoot });
  },
  onError: handleActionError,
  onSettled: () => {
    actionLocked.value = false;
  },
});

const undoMutation = useMutation({
  mutationFn: (id: number) => undoPlan(id),
  onMutate: () => {
    actionError.value = "";
  },
  onSuccess: () => {
    toast.push("success", t("plan.undo.started"));
    void queryClient.invalidateQueries({ queryKey: queryKeys.plansRoot });
    void queryClient.invalidateQueries({ queryKey: queryKeys.tasksRoot });
  },
  onError: handleActionError,
  onSettled: () => {
    actionLocked.value = false;
  },
});

const retryMutation = useMutation({
  mutationFn: (id: number) => retryFailedPlanItems(id),
  onMutate: () => {
    actionError.value = "";
  },
  onSuccess: () => {
    toast.push("success", t("plan.retry.started"));
    void queryClient.invalidateQueries({ queryKey: queryKeys.plansRoot });
    void queryClient.invalidateQueries({ queryKey: queryKeys.tasksRoot });
  },
  onError: handleActionError,
  onSettled: () => {
    actionLocked.value = false;
  },
});

const busy = computed(
  () =>
    actionLocked.value ||
    executeMutation.isPending.value ||
    undoMutation.isPending.value ||
    retryMutation.isPending.value,
);

function onRowPrimary(plan: PlanSummary): void {
  const action = quickAction(plan);
  if (action === null || readOnly.value || busy.value) return;
  if (action === "execute") {
    executeTarget.value = plan;
    return;
  }
  if (action === "undo") {
    undoTarget.value = plan;
    return;
  }
  actionLocked.value = true;
  retryMutation.mutate(plan.id);
}

function confirmExecute(): void {
  const target = executeTarget.value;
  if (!target || actionLocked.value) return;
  executeTarget.value = null;
  actionLocked.value = true;
  executeMutation.mutate(target.id);
}

function confirmUndo(): void {
  const target = undoTarget.value;
  if (!target || actionLocked.value) return;
  undoTarget.value = null;
  actionLocked.value = true;
  undoMutation.mutate(target.id);
}

function targetCount(plan: PlanSummary | null): number {
  return plan?.summary.items ?? 0;
}

function onExecuteOpen(open: boolean): void {
  if (!open) executeTarget.value = null;
}

function onUndoOpen(open: boolean): void {
  if (!open) undoTarget.value = null;
}

function updateFilter(patch: PlanFilterPatch): void {
  void router.push({ query: planFilterQuery(changePlanFilters(filters.value, patch)) });
}

function onLibraryChange(event: Event): void {
  const value = (event.target as HTMLSelectElement).value;
  updateFilter({ library_id: Number(value) });
}

function onStatusChange(event: Event): void {
  const value = (event.target as HTMLSelectElement).value;
  updateFilter({ status: value === "" ? undefined : (value as PlanFilterPatch["status"]) });
}

function onPageSizeChange(event: Event): void {
  updateFilter({ page_size: Number((event.target as HTMLSelectElement).value), page: 1 });
}

function goToPage(page: number): void {
  updateFilter({ page });
}

function viewPlan(id: number): void {
  void router.push({ name: "planDetail", params: { id } });
}

function retryPlans(): void {
  void queryClient.invalidateQueries({ queryKey: queryKeys.plansRoot });
}
</script>

<template>
  <div class="page plans-page">
    <header class="plans-page__header">
      <div>
        <h1>{{ t("plan.listTitle") }}</h1>
        <p>{{ t("plan.listDescription") }}</p>
      </div>
    </header>

    <ErrorState
      v-if="librariesError"
      :code="librariesError.code"
      :title="t('plan.listTitle')"
      :message="librariesError.message"
      retryable
      @retry="librariesQuery.refetch()"
    />

    <EmptyState
      v-else-if="librariesQuery.data.value !== undefined && libraries.length === 0"
      :title="t('plan.noLibrariesTitle')"
      :description="t('plan.noLibrariesBody')"
    >
      <RouterLink class="plans-page__link" data-testid="plans-new-library" to="/libraries/new">
        {{ t("plan.create.title") }}
      </RouterLink>
    </EmptyState>

    <template v-else>
      <div class="plans-page__filters">
        <label class="plans-page__filter">
          <span>{{ t("plan.library") }}</span>
          <select
            data-testid="plans-library"
            :value="filters.library_id ?? ''"
            @change="onLibraryChange"
          >
            <option v-for="item in libraries" :key="item.id" :value="item.id">
              {{ item.name }}
            </option>
          </select>
        </label>

        <label class="plans-page__filter">
          <span>{{ t("plan.filters.status") }}</span>
          <select data-testid="plans-status" :value="filters.status ?? ''" @change="onStatusChange">
            <option value="">{{ t("plan.filters.all") }}</option>
            <option v-for="status in statusOptions" :key="status" :value="status">
              {{ t(planStatusLabelKey(status)) }}
            </option>
          </select>
        </label>

        <label class="plans-page__filter">
          <span>{{ t("task.pageSize") }}</span>
          <select
            data-testid="plans-page-size"
            :value="filters.page_size"
            @change="onPageSizeChange"
          >
            <option value="50">50</option>
            <option value="100">100</option>
            <option value="200">200</option>
          </select>
        </label>

        <AppButton data-testid="plans-refresh" @click="retryPlans">
          {{ t("common.refresh") }}
        </AppButton>
      </div>

      <p v-if="actionError" class="plans-page__error" role="alert">{{ actionError }}</p>

      <ErrorState
        v-if="plansError"
        :code="plansError.code"
        :title="t('plan.listTitle')"
        :message="plansError.message"
        retryable
        @retry="plansQuery.refetch()"
      />

      <EmptyState
        v-else-if="!loading && plans.length === 0"
        :title="t('plan.emptyTitle')"
        :description="
          filters.status !== undefined ? t('plan.emptyFilteredBody') : t('plan.emptyBody')
        "
      >
        <RouterLink
          v-if="filters.library_id !== undefined"
          class="plans-page__link"
          data-testid="plans-generate-link"
          :to="{
            name: 'libraryDetail',
            params: { id: filters.library_id },
            query: { plan: 'new' },
          }"
        >
          {{ t("plan.create.title") }}
        </RouterLink>
      </EmptyState>

      <template v-else>
        <div class="table-wrap">
          <table class="data-table data-table--cards table table-sm">
            <thead>
              <tr>
                <th>ID</th>
                <th>{{ t("common.type") }}</th>
                <th>{{ t("library.planMode") }}</th>
                <th>{{ t("common.status") }}</th>
                <th>{{ t("library.planItems") }}</th>
                <th>{{ t("common.createdAt") }}</th>
                <th>{{ t("common.actions") }}</th>
              </tr>
            </thead>
            <tbody>
              <template v-if="loading">
                <tr v-for="index in 4" :key="index" aria-busy="true">
                  <td colspan="7" data-label=""><span class="plans-page__skeleton" /></td>
                </tr>
              </template>
              <template v-else>
                <tr v-for="plan in plans" :key="plan.id" :data-testid="`plan-row-${plan.id}`">
                  <td class="plans-page__mono" data-label="ID">#{{ plan.id }}</td>
                  <td :data-label="t('common.type')">{{ t(planKindLabelKey(plan.kind)) }}</td>
                  <td :data-label="t('library.planMode')">{{ t(planModeLabelKey(plan.mode)) }}</td>
                  <td :data-label="t('common.status')">
                    <StatusBadge
                      :tone="toneForPlanStatus(plan.status)"
                      :label="t(planStatusLabelKey(plan.status))"
                    />
                  </td>
                  <td class="plans-page__mono" :data-label="t('library.planItems')">
                    {{ itemCount(plan) }}
                  </td>
                  <td :data-label="t('common.createdAt')">
                    <RelativeTime :ms="plan.created_at_ms" />
                  </td>
                  <td :data-label="t('common.actions')">
                    <div class="plans-page__actions">
                      <AppButton :data-testid="`plan-view-${plan.id}`" @click="viewPlan(plan.id)">
                        {{ t("plan.view") }}
                      </AppButton>
                      <AppButton
                        v-if="quickAction(plan)"
                        :data-testid="`plan-primary-${plan.id}`"
                        :variant="quickAction(plan) === 'undo' ? 'danger' : 'primary'"
                        :disabled="readOnly || busy"
                        :title="readOnly ? readOnlyReason : undefined"
                        @click="onRowPrimary(plan)"
                      >
                        {{ quickLabelFor(plan) }}
                      </AppButton>
                    </div>
                  </td>
                </tr>
              </template>
            </tbody>
          </table>
        </div>

        <footer class="plans-page__pagination">
          <span>{{ t("task.total", { total: formatCount(total) }) }}</span>
          <span>{{ t("task.pagination", { page: filters.page, pages: pageCount }) }}</span>
          <AppButton
            data-testid="plan-previous-page"
            :disabled="filters.page <= 1"
            @click="goToPage(filters.page - 1)"
          >
            {{ t("task.previousPage") }}
          </AppButton>
          <AppButton
            data-testid="plan-next-page"
            :disabled="filters.page >= pageCount"
            @click="goToPage(filters.page + 1)"
          >
            {{ t("task.nextPage") }}
          </AppButton>
        </footer>
      </template>
    </template>

    <ConfirmDialog
      :open="executeTarget !== null"
      :title="t('plan.execute.title', { count: targetCount(executeTarget) })"
      :description="t('plan.execute.body')"
      :confirm-label="t('plan.actions.execute')"
      :cancel-label="t('common.cancel')"
      confirm-test-id="plan-list-execute-confirm"
      @update:open="onExecuteOpen"
      @confirm="confirmExecute"
    />

    <ConfirmDialog
      :open="undoTarget !== null"
      :title="t('plan.undo.title')"
      :description="t('plan.undo.body', { count: targetCount(undoTarget) })"
      :confirm-label="t('plan.actions.undo')"
      :cancel-label="t('common.cancel')"
      danger
      confirm-test-id="plan-list-undo-confirm"
      @update:open="onUndoOpen"
      @confirm="confirmUndo"
    />
  </div>
</template>

<style scoped>
.plans-page {
  display: grid;
  gap: var(--space-5);
}

.plans-page__header h1 {
  font-size: var(--text-2xl);
}

.plans-page__header p {
  color: var(--text-muted);
  font-size: var(--text-sm);
}

.plans-page__filters {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  gap: var(--space-3);
}

.plans-page__filter {
  display: grid;
  gap: var(--space-1);
  color: var(--text-muted);
  font-size: var(--text-xs);
}

.plans-page__filter select {
  min-height: var(--control);
  padding: 0 var(--space-2);
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-1);
  background: var(--surface-1);
  color: var(--text);
  font-size: var(--text-sm);
}

.plans-page__actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
}

.plans-page__mono {
  font-family: var(--font-mono);
  font-variant-numeric: tabular-nums;
}

.plans-page__error {
  color: var(--danger);
  font-size: var(--text-sm);
}

.plans-page__link {
  color: var(--info);
  font-size: var(--text-sm);
}

.plans-page__skeleton {
  display: block;
  height: 18px;
  border-radius: var(--radius-1);
  background: var(--surface-3);
}

.plans-page__pagination {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: flex-end;
  gap: var(--space-3);
  color: var(--text-muted);
  font-size: var(--text-xs);
}
@media (max-width: 639px) {
  .plans-page__filter select {
    min-height: 44px;
  }
}
</style>
