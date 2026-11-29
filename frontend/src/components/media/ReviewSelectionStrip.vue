<script setup lang="ts">
import { useI18n } from "vue-i18n";
import AppButton from "@/components/base/AppButton.vue";
import {
  MAX_BATCH_ITEMS,
  type ReviewBatchItem,
  type ReviewBatchStatus,
} from "@/composables/useReviewBatch";

defineProps<{
  items: ReviewBatchItem[];
  selectedCount: number;
  planEligibleCount: number;
  running: boolean;
  batchDisabled: boolean;
}>();

const emit = defineEmits<{
  start: [];
  generatePlan: [];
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
</script>

<template>
  <section class="review-selection-strip" data-testid="review-selection-strip">
    <header class="review-selection-strip__header">
      <div class="review-selection-strip__summary">
        <h2 class="review-selection-strip__title">{{ t("review.selectionTitle") }}</h2>
        <span class="review-selection-strip__count">
          {{ t("review.selectionCount", { count: selectedCount }) }}
        </span>
        <span class="review-selection-strip__eligible">
          {{ t("review.selectionPlanEligible", { count: planEligibleCount }) }}
        </span>
      </div>
      <div class="review-selection-strip__actions">
        <AppButton
          data-testid="selection-generate-plan"
          variant="primary"
          :disabled="planEligibleCount === 0"
          @click="emit('generatePlan')"
        >
          {{ t("review.planGenerateSelected") }}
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
        <AppButton
          v-if="running"
          data-testid="batch-stop"
          variant="danger"
          @click="emit('stop')"
        >
          {{ t("review.batchStop") }}
        </AppButton>
        <AppButton
          data-testid="selection-clear"
          :disabled="running"
          @click="emit('clear')"
        >
          {{ t("review.batchClear") }}
        </AppButton>
      </div>
    </header>

    <p v-if="selectedCount > MAX_BATCH_ITEMS" class="review-selection-strip__limit">
      {{ t("review.batchLimit", { max: MAX_BATCH_ITEMS }) }}
    </p>

    <ul v-if="items.length > 0" class="review-selection-strip__items">
      <li
        v-for="item in items"
        :key="item.seriesId"
        class="review-selection-strip__item batch-strip__item"
        :data-status="item.status"
      >
        <span class="review-selection-strip__name">{{ item.title }}</span>
        <span class="review-selection-strip__status">{{ t(STATUS_KEYS[item.status]) }}</span>
        <span v-if="item.skipReason === 'noCurrentMatch'" class="review-selection-strip__note">
          {{ t("review.batchNoMatch") }}
        </span>
        <span v-else-if="item.error" class="review-selection-strip__error">
          {{ item.error.message }}
        </span>
      </li>
    </ul>
  </section>
</template>

<style scoped>
.review-selection-strip {
  display: grid;
  gap: var(--space-2);
  padding: var(--space-3);
  border: 1px solid var(--line-strong);
  background: var(--surface-1);
}

.review-selection-strip__header {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-3);
}

.review-selection-strip__summary {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: var(--space-3);
}

.review-selection-strip__title {
  font-size: var(--text-sm);
  font-weight: var(--weight-semibold);
}

.review-selection-strip__count,
.review-selection-strip__eligible {
  color: var(--text-muted);
  font-size: var(--text-xs);
}

.review-selection-strip__count {
  font-family: var(--font-mono);
}

.review-selection-strip__actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
  margin-left: auto;
}

.review-selection-strip__limit {
  margin: 0;
  color: var(--warning);
  font-size: var(--text-xs);
}

.review-selection-strip__items {
  display: grid;
  margin: 0;
  padding: 0;
  border-top: 1px solid var(--line);
  list-style: none;
}

.review-selection-strip__item {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: var(--space-2);
  padding: var(--space-1) 0;
  border-top: 1px solid var(--line);
  font-size: var(--text-xs);
}

.review-selection-strip__item:first-child {
  border-top: 0;
}

.review-selection-strip__name {
  min-width: 120px;
}

.review-selection-strip__status {
  color: var(--text-muted);
}

.review-selection-strip__item[data-status="done"] .review-selection-strip__status {
  color: var(--success);
}

.review-selection-strip__item[data-status="failed"] .review-selection-strip__status {
  color: var(--danger);
}

.review-selection-strip__note,
.review-selection-strip__error {
  color: var(--text-muted);
  font-size: var(--text-2xs);
}

.review-selection-strip__error {
  color: var(--danger);
}
</style>
