<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { useI18n } from "vue-i18n";
import type { PlanAction, PlanDetail, PlanItemStatus } from "@/domain/plan";
import { PLAN_ITEM_STATUSES } from "@/domain/plan";
import { filterPlanItems, planSeriesOptions, type PlanItemFilters } from "@/lib/plan";
import { planActionLabelKey, planItemStatusLabelKey } from "@/lib/labels";
import LedgerRow from "./LedgerRow.vue";

const props = defineProps<{ plan: PlanDetail }>();

const { t } = useI18n();

const PLAN_ACTIONS = ["rename", "archive", "undo"] as const;

const statusFilter = ref<PlanItemStatus | "">("");
const actionFilter = ref<PlanAction | "">("");
const seriesFilter = ref("");

const seriesOptions = computed(() => planSeriesOptions(props.plan.items));

const filters = computed<PlanItemFilters>(() => {
  const value: PlanItemFilters = {};
  if (statusFilter.value !== "") value.status = statusFilter.value;
  if (actionFilter.value !== "") value.action = actionFilter.value;
  if (seriesFilter.value !== "") value.seriesId = Number(seriesFilter.value);
  return value;
});

const visibleItems = computed(() => filterPlanItems(props.plan.items, filters.value));
const total = computed(() => props.plan.items.length);

watch(seriesOptions, (options) => {
  if (seriesFilter.value === "") return;
  if (!options.some((option) => String(option.id) === seriesFilter.value)) {
    seriesFilter.value = "";
  }
});
</script>

<template>
  <section class="plan-ledger rounded-xs border border-line bg-base-200" data-testid="plan-ledger">
    <header class="plan-ledger__header">
      <div class="plan-ledger__filters">
        <label class="plan-ledger__filter">
          <span>{{ t("plan.filters.status") }}</span>
          <select v-model="statusFilter" data-testid="plan-filter-status">
            <option value="">{{ t("plan.filters.all") }}</option>
            <option v-for="status in PLAN_ITEM_STATUSES" :key="status" :value="status">
              {{ t(planItemStatusLabelKey(status)) }}
            </option>
          </select>
        </label>

        <label class="plan-ledger__filter">
          <span>{{ t("plan.filters.action") }}</span>
          <select v-model="actionFilter" data-testid="plan-filter-action">
            <option value="">{{ t("plan.filters.all") }}</option>
            <option v-for="action in PLAN_ACTIONS" :key="action" :value="action">
              {{ t(planActionLabelKey(action)) }}
            </option>
          </select>
        </label>

        <label class="plan-ledger__filter">
          <span>{{ t("plan.filters.series") }}</span>
          <select v-model="seriesFilter" data-testid="plan-filter-series">
            <option value="">{{ t("plan.filters.allSeries") }}</option>
            <option v-for="option in seriesOptions" :key="option.id" :value="String(option.id)">
              {{ option.title }}
            </option>
          </select>
        </label>
      </div>

      <span class="plan-ledger__count" data-testid="plan-ledger-count">
        {{ t("plan.ledger.shown", { shown: visibleItems.length, total }) }}
      </span>
    </header>

    <p v-if="total === 0" class="plan-ledger__empty">
      {{ t("plan.ledger.noItems") }}
    </p>
    <p v-else-if="visibleItems.length === 0" class="plan-ledger__empty">
      {{ t("plan.ledger.empty") }}
    </p>

    <div v-else class="table-wrap">
      <table class="plan-ledger__table">
        <thead>
          <tr>
            <th scope="col"></th>
            <th scope="col">{{ t("plan.ledger.status") }}</th>
            <th scope="col">{{ t("plan.ledger.before") }}</th>
            <th scope="col">{{ t("plan.ledger.after") }}</th>
            <th scope="col">{{ t("plan.ledger.sidecars") }}</th>
            <th scope="col">{{ t("plan.ledger.error") }}</th>
          </tr>
        </thead>
        <tbody>
          <LedgerRow
            v-for="(item, index) in visibleItems"
            :key="item.id"
            :index="index + 1"
            :item="item"
          />
        </tbody>
      </table>
    </div>
  </section>
</template>

<style scoped>
.plan-ledger {
  display: grid;
  gap: var(--space-2);
}

.plan-ledger__header {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  justify-content: space-between;
  gap: var(--space-3);
}

.plan-ledger__filters {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-3);
}

.plan-ledger__filter {
  display: grid;
  gap: var(--space-1);
  color: var(--text-muted);
  font-size: var(--text-xs);
}

.plan-ledger__filter select {
  min-height: var(--control-sm, 32px);
  padding: 0 var(--space-2);
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-1);
  background: var(--surface-1);
  color: var(--text);
  font-size: var(--text-sm);
}

.plan-ledger__count {
  color: var(--text-muted);
  font-family: var(--font-mono);
  font-size: var(--text-xs);
  font-variant-numeric: tabular-nums;
}

.plan-ledger__empty {
  padding: var(--space-4);
  border: 1px solid var(--line);
  background: var(--surface-1);
  color: var(--text-muted);
  font-size: var(--text-sm);
}

.plan-ledger__table {
  width: 100%;
  border-collapse: collapse;
  text-align: left;
}

.plan-ledger__table th {
  padding: var(--space-2) var(--space-3);
  border-bottom: 1px solid var(--line-strong);
  color: var(--text-faint);
  font-size: var(--text-2xs);
  font-weight: var(--weight-medium);
  text-transform: uppercase;
  letter-spacing: 0.04em;
}

@media (max-width: 959px) {
  .plan-ledger__table,
  .plan-ledger__table tbody {
    display: block;
  }

  .plan-ledger__table thead {
    display: none;
  }
}
@media (max-width: 639px) {
  .plan-ledger__filter select {
    min-height: 44px;
  }
}
</style>
