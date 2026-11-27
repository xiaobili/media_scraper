<script setup lang="ts">
import { useI18n } from "vue-i18n";
import AppButton from "@/components/base/AppButton.vue";

defineProps<{ selectedCount: number }>();

const emit = defineEmits<{
  generate: [];
  clear: [];
}>();

const { t } = useI18n();
</script>

<template>
  <section class="review-plan-strip" data-testid="review-plan-strip">
    <p class="review-plan-strip__count">
      {{ t("review.planSelected", { count: selectedCount }) }}
    </p>
    <div class="review-plan-strip__actions">
      <AppButton
        data-testid="review-plan-generate"
        variant="primary"
        @click="emit('generate')"
      >
        {{ t("review.planGenerateSelected") }}
      </AppButton>
      <AppButton data-testid="review-plan-clear" @click="emit('clear')">
        {{ t("review.planClearSelection") }}
      </AppButton>
    </div>
  </section>
</template>

<style scoped>
.review-plan-strip {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-3);
  padding: var(--space-3);
  border: 1px solid var(--line-strong);
  background: var(--surface-1);
}

.review-plan-strip__count {
  color: var(--text-muted);
  font-size: var(--text-sm);
}

.review-plan-strip__actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
}
</style>
