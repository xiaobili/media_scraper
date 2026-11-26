<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { useI18n } from "vue-i18n";
import AppButton from "@/components/base/AppButton.vue";
import Banner from "@/components/base/Banner.vue";

const props = withDefaults(
  defineProps<{
    count: number;
    busy?: boolean;
  }>(),
  { busy: false },
);

const emit = defineEmits<{
  confirm: [];
  cancel: [];
}>();

const { t } = useI18n();

const checked = ref(false);
const submitted = ref(false);

watch(
  () => props.busy,
  (busy) => {
    if (!busy && submitted.value) submitted.value = false;
  },
);

const canConfirm = computed(() => checked.value && !props.busy && !submitted.value);

function submit(): void {
  if (!canConfirm.value) return;
  submitted.value = true;
  emit("confirm");
}
</script>

<template>
  <div class="confirm-arm" data-testid="confirm-arm">
    <Banner tone="info">{{ t("plan.confirmArm.body") }}</Banner>

    <label class="confirm-arm__check">
      <input v-model="checked" type="checkbox" data-testid="confirm-arm-checkbox" />
      <span>{{ t("plan.confirmArm.checkbox") }}</span>
    </label>

    <div class="confirm-arm__actions">
      <AppButton data-testid="confirm-arm-cancel" @click="emit('cancel')">
        {{ t("common.cancel") }}
      </AppButton>
      <AppButton
        data-testid="confirm-arm-submit"
        variant="primary"
        :disabled="!canConfirm"
        :loading="busy"
        @click="submit"
      >
        {{ t("plan.confirmArm.submit", { count }) }}
      </AppButton>
    </div>
  </div>
</template>

<style scoped>
.confirm-arm {
  display: grid;
  gap: var(--space-3);
  padding: var(--space-3);
  border: 1px solid var(--line-strong);
  background: var(--surface-1);
}

.confirm-arm__check {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  font-size: var(--text-sm);
}

.confirm-arm__actions {
  display: flex;
  justify-content: flex-end;
  gap: var(--space-3);
}
</style>
