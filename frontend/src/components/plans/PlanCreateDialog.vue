<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { useI18n } from "vue-i18n";
import { normalizeError } from "@/api/normalize";
import { createPlan } from "@/api/plans";
import AppButton from "@/components/base/AppButton.vue";
import Banner from "@/components/base/Banner.vue";
import Drawer from "@/components/base/Drawer.vue";
import SegmentedControl from "@/components/base/SegmentedControl.vue";
import type { Library } from "@/domain/library";
import type { PlanMode } from "@/domain/plan";
import type { Task } from "@/domain/task";
import { translateError } from "@/i18n/errors";
import { useToastStore } from "@/stores/toast";

const props = defineProps<{
  open: boolean;
  library: Library;
  seriesIds?: number[] | undefined;
}>();

const emit = defineEmits<{
  "update:open": [value: boolean];
  started: [task: Task];
}>();

const { t } = useI18n();
const translate = (key: string): string => t(key);
const toast = useToastStore();

const mode = ref<PlanMode>("rename_in_place");
const submitting = ref(false);
const formError = ref("");

const modeOptions = computed(() => [
  { value: "rename_in_place", label: t("planMode.rename_in_place") },
  { value: "archive", label: t("planMode.archive") },
]);

const modeHint = computed(() =>
  mode.value === "archive" ? t("plan.create.archiveHint") : t("plan.create.renameHint"),
);

watch(
  () => [props.open, props.library.id] as const,
  ([open]) => {
    if (!open) return;
    mode.value = "rename_in_place";
    formError.value = "";
    submitting.value = false;
  },
  { immediate: true },
);

async function onSubmit(): Promise<void> {
  if (submitting.value) return;
  formError.value = "";
  submitting.value = true;
  try {
    const created =
      props.seriesIds === undefined
        ? await createPlan(props.library.id, mode.value)
        : await createPlan(props.library.id, mode.value, props.seriesIds);
    toast.push("success", t("plan.create.started"));
    emit("started", created);
    emit("update:open", false);
  } catch (error) {
    const appError = normalizeError(error);
    formError.value =
      appError.message || translateError(translate, appError.code, appError.message);
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <Drawer
    :open="open"
    :title="t('plan.create.title')"
    :description="t('plan.create.description')"
    @update:open="emit('update:open', $event)"
  >
    <form class="plan-create" data-testid="plan-create-form" @submit.prevent="onSubmit">
      <p v-if="formError" class="plan-create__error" role="alert">{{ formError }}</p>

      <Banner tone="info">{{ t("plan.create.description") }}</Banner>
      <Banner v-if="seriesIds !== undefined" tone="info">
        {{ t("plan.create.selectedSeries", { count: seriesIds.length }) }}
      </Banner>
      <Banner v-if="!library.effective_writable" tone="warning">
        {{ t("plan.create.readOnlyNote") }}
      </Banner>

      <div class="plan-create__mode">
        <p class="plan-create__label">{{ t("plan.create.mode") }}</p>
        <SegmentedControl
          v-model="mode"
          data-testid="plan-mode"
          name="plan-mode"
          :options="modeOptions"
        />
        <p class="plan-create__hint">{{ modeHint }}</p>
      </div>

      <footer class="plan-create__actions">
        <AppButton data-testid="plan-create-cancel" @click="emit('update:open', false)">
          {{ t("common.cancel") }}
        </AppButton>
        <AppButton
          data-testid="plan-create-submit"
          type="submit"
          variant="primary"
          :loading="submitting"
        >
          {{ t("plan.create.submit") }}
        </AppButton>
      </footer>
    </form>
  </Drawer>
</template>

<style scoped>
.plan-create {
  display: grid;
  gap: var(--space-4);
}

.plan-create__mode {
  display: grid;
  gap: var(--space-2);
}

.plan-create__label {
  font-size: var(--text-sm);
  font-weight: var(--weight-medium);
}

.plan-create__hint {
  color: var(--text-muted);
  font-size: var(--text-xs);
}

.plan-create__error {
  color: var(--danger);
  font-size: var(--text-sm);
}

.plan-create__actions {
  display: flex;
  justify-content: flex-end;
  gap: var(--space-3);
  margin-top: var(--space-2);
}
</style>
