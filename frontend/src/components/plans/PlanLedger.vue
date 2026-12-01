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

const PLAN_ACTIONS = ["rename", "archive", "undo", "strm"] as const;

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
  <section
    class="plan-ledger grid min-w-0 gap-2 rounded-xs border border-line bg-base-200 p-4"
    data-testid="plan-ledger"
  >
    <header class="flex flex-wrap items-end justify-between gap-3">
      <div class="flex flex-wrap gap-3">
        <label class="grid gap-1 text-xs text-muted">
          <span>{{ t("plan.filters.status") }}</span>
          <select
            v-model="statusFilter"
            class="select select-sm max-sm:min-h-11"
            data-testid="plan-filter-status"
          >
            <option value="">{{ t("plan.filters.all") }}</option>
            <option v-for="status in PLAN_ITEM_STATUSES" :key="status" :value="status">
              {{ t(planItemStatusLabelKey(status)) }}
            </option>
          </select>
        </label>

        <label class="grid gap-1 text-xs text-muted">
          <span>{{ t("plan.filters.action") }}</span>
          <select
            v-model="actionFilter"
            class="select select-sm max-sm:min-h-11"
            data-testid="plan-filter-action"
          >
            <option value="">{{ t("plan.filters.all") }}</option>
            <option v-for="action in PLAN_ACTIONS" :key="action" :value="action">
              {{ t(planActionLabelKey(action)) }}
            </option>
          </select>
        </label>

        <label class="grid gap-1 text-xs text-muted">
          <span>{{ t("plan.filters.series") }}</span>
          <select
            v-model="seriesFilter"
            class="select select-sm max-sm:min-h-11"
            data-testid="plan-filter-series"
          >
            <option value="">{{ t("plan.filters.allSeries") }}</option>
            <option v-for="option in seriesOptions" :key="option.id" :value="String(option.id)">
              {{ option.title }}
            </option>
          </select>
        </label>
      </div>

      <span class="font-mono text-xs tabular-nums text-muted" data-testid="plan-ledger-count">
        {{ t("plan.ledger.shown", { shown: visibleItems.length, total }) }}
      </span>
    </header>

    <p v-if="total === 0" class="border border-line bg-base-200 p-4 text-sm text-muted">
      {{ t("plan.ledger.noItems") }}
    </p>
    <p
      v-else-if="visibleItems.length === 0"
      class="border border-line bg-base-200 p-4 text-sm text-muted"
    >
      {{ t("plan.ledger.empty") }}
    </p>

    <div v-else class="table-wrap w-full min-w-0 overflow-x-auto">
      <table class="table table-sm w-full text-left max-[959px]:block">
        <thead class="max-[959px]:hidden">
          <tr>
            <th
              scope="col"
              class="text-2xs font-medium uppercase tracking-[0.04em] text-faint"
            ></th>
            <th scope="col" class="text-2xs font-medium uppercase tracking-[0.04em] text-faint">
              {{ t("plan.ledger.status") }}
            </th>
            <th scope="col" class="text-2xs font-medium uppercase tracking-[0.04em] text-faint">
              {{ t("plan.ledger.before") }}
            </th>
            <th scope="col" class="text-2xs font-medium uppercase tracking-[0.04em] text-faint">
              {{ t("plan.ledger.after") }}
            </th>
            <th scope="col" class="text-2xs font-medium uppercase tracking-[0.04em] text-faint">
              {{ t("plan.ledger.sidecars") }}
            </th>
            <th scope="col" class="text-2xs font-medium uppercase tracking-[0.04em] text-faint">
              {{ t("plan.ledger.error") }}
            </th>
          </tr>
        </thead>
        <tbody class="max-[959px]:block">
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
