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
  running: boolean;
}>();

const emit = defineEmits<{
  start: [];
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
  <section class="batch-strip" aria-labelledby="batch-strip-title">
    <header class="batch-strip__header">
      <h2 id="batch-strip-title" class="batch-strip__title">{{ t("review.batch") }}</h2>
      <span class="batch-strip__count">
        {{ t("review.batchSelected", { count: selectedCount, max: MAX_BATCH_ITEMS }) }}
      </span>
      <div class="batch-strip__actions">
        <AppButton
          data-testid="batch-start"
          variant="primary"
          :disabled="selectedCount === 0 || running"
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
          data-testid="batch-clear"
          :disabled="running"
          @click="emit('clear')"
        >
          {{ t("review.batchClear") }}
        </AppButton>
      </div>
    </header>

    <ul v-if="items.length > 0" class="batch-strip__items">
      <li
        v-for="item in items"
        :key="item.seriesId"
        class="batch-strip__item"
        :data-status="item.status"
      >
        <span class="batch-strip__name">{{ item.title }}</span>
        <span class="batch-strip__status">{{ t(STATUS_KEYS[item.status]) }}</span>
        <span v-if="item.skipReason === 'noCurrentMatch'" class="batch-strip__note">
          {{ t("review.batchNoMatch") }}
        </span>
        <span v-else-if="item.error" class="batch-strip__error">{{ item.error.message }}</span>
      </li>
    </ul>
  </section>
</template>

<style scoped>
.batch-strip {
  display: grid;
  gap: var(--space-2);
  padding: var(--space-3);
  border: 1px solid var(--line-strong);
  background: var(--surface-1);
}

.batch-strip__header {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-3);
}

.batch-strip__title {
  font-size: var(--text-sm);
  font-weight: var(--weight-semibold);
}

.batch-strip__count {
  color: var(--text-muted);
  font-family: var(--font-mono);
  font-size: var(--text-xs);
}

.batch-strip__actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
  margin-left: auto;
}

.batch-strip__items {
  display: grid;
  margin: 0;
  padding: 0;
  border-top: 1px solid var(--line);
  list-style: none;
}

.batch-strip__item {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
  align-items: baseline;
  padding: var(--space-1) 0;
  border-top: 1px solid var(--line);
  font-size: var(--text-xs);
}

.batch-strip__item:first-child {
  border-top: 0;
}

.batch-strip__name {
  min-width: 120px;
}

.batch-strip__status {
  color: var(--text-muted);
}

.batch-strip__item[data-status="done"] .batch-strip__status {
  color: var(--success);
}

.batch-strip__item[data-status="failed"] .batch-strip__status {
  color: var(--danger);
}

.batch-strip__note,
.batch-strip__error {
  color: var(--text-muted);
  font-size: var(--text-2xs);
}

.batch-strip__error {
  color: var(--danger);
}
</style>
