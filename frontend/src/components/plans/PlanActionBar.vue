<script setup lang="ts">
import { computed, useSlots } from "vue";
import { useI18n } from "vue-i18n";
import AppButton from "@/components/base/AppButton.vue";
import type { PlanDetail } from "@/domain/plan";
import { planActionAvailability } from "@/lib/plan";

const props = withDefaults(
  defineProps<{
    plan: PlanDetail;
    readOnly: boolean;
    writableKnown: boolean;
    readOnlyReason: string;
    busy?: boolean;
  }>(),
  { busy: false },
);

const emit = defineEmits<{
  confirm: [];
  execute: [];
  retryFailed: [];
  undo: [];
}>();

const { t } = useI18n();
const slots = useSlots();

const availability = computed(() =>
  planActionAvailability(props.plan, {
    readOnly: !props.writableKnown || props.readOnly,
  }),
);

const writeBlocked = computed(() => !props.writableKnown || props.readOnly);
const writeBlockedTitle = computed(() =>
  props.writableKnown ? props.readOnlyReason : t("plan.readOnlyUnknown"),
);

const showConfirm = computed(() => (props.plan.kind === "apply" || props.plan.kind === "strm") && props.plan.status === "draft");
const showExecute = computed(
  () => (props.plan.kind === "apply" || props.plan.kind === "strm") && props.plan.status === "confirmed",
);
const showRetry = computed(
  () =>
    (props.plan.kind === "apply" || props.plan.kind === "strm") &&
    (props.plan.status === "partial" || props.plan.status === "failed"),
);
const showUndo = computed(
  () =>
    (props.plan.kind === "apply" || props.plan.kind === "strm") &&
    (props.plan.status === "completed" || props.plan.status === "partial"),
);

const hasActions = computed(
  () =>
    showConfirm.value ||
    showExecute.value ||
    showRetry.value ||
    showUndo.value ||
    Boolean(slots.default),
);
</script>

<template>
  <div
    v-if="hasActions"
    class="plan-action-bar sticky bottom-[calc(3.5rem+env(safe-area-inset-bottom))] z-30 flex min-w-0 flex-wrap items-start gap-3 border-t border-line bg-base-100/95 px-4 py-3 backdrop-blur lg:bottom-0"
  >
    <AppButton
      v-if="showConfirm"
      data-testid="plan-action-confirm"
      variant="primary"
      :disabled="busy"
      @click="emit('confirm')"
    >
      {{ t("plan.actions.confirm") }}
    </AppButton>

    <AppButton
      v-if="showExecute"
      data-testid="plan-action-execute"
      variant="primary"
      :disabled="busy || !availability.canExecute"
      :title="writeBlocked ? writeBlockedTitle : undefined"
      @click="emit('execute')"
    >
      {{ t("plan.actions.execute") }}
    </AppButton>

    <AppButton
      v-if="showRetry"
      data-testid="plan-action-retry"
      variant="primary"
      :disabled="busy || !availability.canRetryFailed"
      :title="writeBlocked ? writeBlockedTitle : undefined"
      @click="emit('retryFailed')"
    >
      {{ t("plan.actions.retry") }}
    </AppButton>

    <AppButton
      v-if="showUndo"
      data-testid="plan-action-undo"
      variant="danger"
      :disabled="busy || !availability.canUndo"
      :title="writeBlocked ? writeBlockedTitle : undefined"
      @click="emit('undo')"
    >
      {{ t("plan.actions.undo") }}
    </AppButton>

    <slot />
  </div>
</template>
