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
  <div
    class="confirm-arm grid max-h-[40vh] gap-3 overflow-y-auto rounded-xs border border-line-strong bg-base-200 p-3"
    data-testid="confirm-arm"
  >
    <Banner tone="info">{{ t("plan.confirmArm.body") }}</Banner>

    <label class="flex items-center gap-2 text-sm">
      <input
        v-model="checked"
        type="checkbox"
        class="checkbox checkbox-xs"
        data-testid="confirm-arm-checkbox"
      />
      <span>{{ t("plan.confirmArm.checkbox") }}</span>
    </label>

    <div class="flex justify-end gap-3">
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
