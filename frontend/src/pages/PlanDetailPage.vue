<script setup lang="ts">
import { useQuery } from "@tanstack/vue-query";
import { computed } from "vue";
import { useI18n } from "vue-i18n";
import { RouterLink, useRoute } from "vue-router";
import { getLibrary } from "@/api/libraries";
import { normalizeError } from "@/api/normalize";
import { getPlan } from "@/api/plans";
import { queryKeys } from "@/api/query-keys";
import Banner from "@/components/base/Banner.vue";
import ErrorState from "@/components/base/ErrorState.vue";
import ReadOnlyBadge from "@/components/base/ReadOnlyBadge.vue";
import RelativeTime from "@/components/base/RelativeTime.vue";
import StatusBadge from "@/components/base/StatusBadge.vue";
import PlanActionBar from "@/components/plans/PlanActionBar.vue";
import PlanLedger from "@/components/plans/PlanLedger.vue";
import PlanSummaryBar from "@/components/plans/PlanSummaryBar.vue";
import { planItemCounts } from "@/lib/plan";
import { planModeLabelKey, planStatusLabelKey, toneForPlanStatus } from "@/lib/labels";

const { t } = useI18n();
const route = useRoute();
const planId = Number(route.params.id);

const planQuery = useQuery({
  queryKey: queryKeys.plan(planId),
  queryFn: () => getPlan(planId),
  staleTime: 10_000,
  retry: 1,
});

const plan = computed(() => planQuery.data.value ?? null);
const loading = computed(() => planQuery.isPending.value);

const planError = computed(() => {
  const error = planQuery.error.value;
  return error ? normalizeError(error) : null;
});

const libraryQuery = useQuery({
  queryKey: computed(() => queryKeys.library(plan.value?.library_id ?? 0)),
  queryFn: () => getLibrary(plan.value?.library_id as number),
  enabled: computed(() => plan.value !== null),
  staleTime: 60_000,
});

const library = computed(() => libraryQuery.data.value ?? null);
const libraryError = computed(() => Boolean(libraryQuery.error.value));
const writableKnown = computed(() => library.value !== null);
const readOnly = computed(() => library.value !== null && !library.value.effective_writable);
const readOnlyReason = computed(() => library.value?.read_only_reason ?? t("plan.readOnlyUnknown"));

const title = computed(() => {
  const value = plan.value;
  if (!value) return t("plan.detailTitle");
  const base = value.kind === "undo" ? t("plan.kind.undo") : t("plan.detailTitle");
  return `${base} #${value.id}`;
});

const statusLabel = computed(() => (plan.value ? t(planStatusLabelKey(plan.value.status)) : ""));
const statusTone = computed(() => (plan.value ? toneForPlanStatus(plan.value.status) : "muted"));
const modeLabel = computed(() => (plan.value ? t(planModeLabelKey(plan.value.mode)) : ""));
const itemCount = computed(() =>
  plan.value ? (plan.value.summary.items ?? plan.value.items.length) : 0,
);

const resultLine = computed(() => {
  const value = plan.value;
  if (!value) return null;
  if (!["completed", "partial", "failed"].includes(value.status)) return null;
  const counts = planItemCounts(value.items);
  return t("plan.result", {
    succeeded: counts.succeeded,
    skipped: counts.skipped,
    failed: counts.failed,
  });
});
</script>

<template>
  <div class="page plan-detail" data-testid="plan-detail">
    <ErrorState
      v-if="planError"
      :code="planError.code"
      :title="t('plan.detailTitle')"
      :message="planError.message"
      retryable
      @retry="planQuery.refetch()"
    />

    <div
      v-else-if="loading"
      class="plan-detail__skeleton"
      data-testid="plan-skeleton"
      aria-busy="true"
    >
      <div class="skeleton skeleton--title" />
      <div class="skeleton skeleton--line" />
      <div class="skeleton skeleton--block" />
    </div>

    <template v-else-if="plan">
      <header class="plan-detail__header">
        <RouterLink
          class="plan-detail__back"
          data-testid="plan-back"
          :to="{ name: 'plans', query: { library_id: plan.library_id } }"
        >
          {{ t("plan.backToList") }}
        </RouterLink>

        <div class="plan-detail__heading">
          <h1 data-testid="plan-title">{{ title }}</h1>
          <StatusBadge data-testid="plan-status" :tone="statusTone" :label="statusLabel" />
          <ReadOnlyBadge
            v-if="!writableKnown || readOnly"
            :writable="false"
            :reason="readOnlyReason"
          />
        </div>

        <p class="plan-detail__meta">
          <span>{{ modeLabel }}</span>
          <span>· {{ t("plan.summary.items", { count: itemCount }) }}</span>
          <span>· <RelativeTime :ms="plan.created_at_ms" /></span>
        </p>

        <p v-if="plan.kind === 'undo' && plan.undo_of_plan_id !== null" class="plan-detail__chain">
          <RouterLink
            data-testid="plan-original-link"
            :to="{ name: 'planDetail', params: { id: plan.undo_of_plan_id } }"
          >
            {{ t("plan.chain.undoOf", { plan: plan.undo_of_plan_id }) }}
          </RouterLink>
        </p>

        <Banner v-if="readOnly" tone="warning">
          <strong>{{ t("library.readOnlyTitle") }}</strong>
          {{ readOnlyReason }}
        </Banner>
        <Banner v-else-if="libraryError" tone="warning">
          {{ t("plan.libraryError") }}
        </Banner>

        <PlanActionBar
          :plan="plan"
          :read-only="readOnly"
          :writable-known="writableKnown"
          :read-only-reason="readOnlyReason"
        />

        <p v-if="resultLine" class="plan-detail__result" data-testid="plan-result">
          {{ resultLine }}
        </p>
      </header>

      <PlanSummaryBar :plan="plan" />
      <PlanLedger :plan="plan" />
    </template>
  </div>
</template>

<style scoped>
.plan-detail {
  display: grid;
  gap: var(--space-5);
}

.plan-detail__header {
  display: grid;
  gap: var(--space-3);
}

.plan-detail__back {
  color: var(--info);
  font-size: var(--text-sm);
  text-decoration: none;
}

.plan-detail__heading {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-3);
}

.plan-detail__heading h1 {
  font-size: var(--text-2xl);
}

.plan-detail__meta {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
  color: var(--text-muted);
  font-size: var(--text-sm);
}

.plan-detail__chain a {
  color: var(--info);
  font-size: var(--text-sm);
}

.plan-detail__result {
  font-family: var(--font-mono);
  font-size: var(--text-sm);
  font-variant-numeric: tabular-nums;
}

.plan-detail__skeleton {
  display: grid;
  gap: var(--space-3);
}

.plan-detail__skeleton .skeleton {
  min-height: 18px;
  border-radius: var(--radius-1);
  background: var(--surface-3);
}

.plan-detail__skeleton .skeleton--title {
  width: 40%;
  min-height: 32px;
}

.plan-detail__skeleton .skeleton--block {
  min-height: 160px;
}
</style>
