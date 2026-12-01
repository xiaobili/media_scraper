<script setup lang="ts">
import { useI18n } from "vue-i18n";
import AppButton from "@/components/base/AppButton.vue";
import {
  MAX_BATCH_ITEMS,
  type ReviewBatchItem,
  type ReviewBatchStatus,
} from "@/composables/useReviewBatch";

withDefaults(
  defineProps<{
    items: ReviewBatchItem[];
    selectedCount: number;
    planEligibleCount: number;
    running: boolean;
    batchDisabled: boolean;
    strmPlanDisabled?: boolean;
    strmPlanTitle?: string;
  }>(),
  { strmPlanDisabled: false, strmPlanTitle: "" },
);

const emit = defineEmits<{
  start: [];
  generatePlan: [];
  generateStrmPlan: [];
  stop: [];
  clear: [];
}>();

const { t } = useI18n();

const STATUS_KEYS: Record<ReviewBatchStatus, string> = {
  queued: "review.batchQueued",
  locking: "review.batchLocking",
  scraping: "review.batchScraping",
  done: "review.batchDone",
  failed: "review.batchFailed",
  skipped: "review.batchSkipped",
};

function statusClass(status: ReviewBatchStatus): string {
  if (status === "done") return "text-success";
  if (status === "failed") return "text-error";
  return "text-muted";
}
</script>

<template>
  <section
    class="review-selection-strip grid gap-2 rounded-xs border border-line-strong bg-base-200 p-3"
    data-testid="review-selection-strip"
  >
    <header class="flex flex-wrap items-center gap-3">
      <div class="flex flex-wrap items-baseline gap-3">
        <h2 class="text-sm font-semibold">{{ t("review.selectionTitle") }}</h2>
        <span class="font-mono text-xs text-muted">
          {{ t("review.selectionCount", { count: selectedCount }) }}
        </span>
        <span class="text-xs text-muted">
          {{ t("review.selectionPlanEligible", { count: planEligibleCount }) }}
        </span>
      </div>
      <div class="ml-auto flex flex-wrap gap-2">
        <AppButton
          data-testid="selection-generate-plan"
          variant="primary"
          :disabled="planEligibleCount === 0"
          @click="emit('generatePlan')"
        >
          {{ t("review.planGenerateSelected") }}
        </AppButton>
        <AppButton
          data-testid="selection-generate-strm-plan"
          :disabled="planEligibleCount === 0 || strmPlanDisabled"
          :title="planEligibleCount === 0 ? undefined : strmPlanTitle"
          @click="emit('generateStrmPlan')"
        >
          {{ t("review.strmPlanGenerateSelected") }}
        </AppButton>
        <AppButton
          data-testid="batch-start"
          :disabled="batchDisabled"
          :title="
            selectedCount > MAX_BATCH_ITEMS
              ? t('review.batchLimit', { max: MAX_BATCH_ITEMS })
              : undefined
          "
          @click="emit('start')"
        >
          {{ t("review.batchAction") }}
        </AppButton>
        <AppButton v-if="running" data-testid="batch-stop" variant="danger" @click="emit('stop')">
          {{ t("review.batchStop") }}
        </AppButton>
        <AppButton data-testid="selection-clear" :disabled="running" @click="emit('clear')">
          {{ t("review.batchClear") }}
        </AppButton>
      </div>
    </header>

    <p v-if="selectedCount > MAX_BATCH_ITEMS" class="m-0 text-xs text-warning">
      {{ t("review.batchLimit", { max: MAX_BATCH_ITEMS }) }}
    </p>

    <ul v-if="items.length > 0" class="m-0 grid list-none border-t border-line p-0">
      <li
        v-for="item in items"
        :key="item.seriesId"
        class="review-selection-strip__item batch-strip__item flex flex-wrap items-baseline gap-2 border-t border-line py-1 text-xs first:border-t-0"
        :data-status="item.status"
      >
        <span class="min-w-[120px]">{{ item.title }}</span>
        <span :class="statusClass(item.status)">{{ t(STATUS_KEYS[item.status]) }}</span>
        <span v-if="item.skipReason === 'noCurrentMatch'" class="text-2xs text-muted">
          {{ t("review.batchNoMatch") }}
        </span>
        <span v-else-if="item.error" class="text-2xs text-error">
          {{ item.error.message }}
        </span>
      </li>
    </ul>
  </section>
</template>
