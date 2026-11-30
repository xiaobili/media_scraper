<script setup lang="ts">
import { computed } from "vue";
import { useI18n } from "vue-i18n";
import AppButton from "@/components/base/AppButton.vue";
import ReadOnlyBadge from "@/components/base/ReadOnlyBadge.vue";
import type { Library } from "@/domain/library";
import { formatCount } from "@/lib/format";

const props = defineProps<{
  library: Library;
  runningTaskCount: number;
}>();

const emit = defineEmits<{ requestDelete: [] }>();
const { t } = useI18n();

const disabled = computed(() => props.runningTaskCount > 0);
</script>

<template>
  <div
    class="grid max-w-[640px] gap-4 rounded-xs border border-error bg-base-200 p-4"
    data-testid="danger-zone"
  >
    <p class="max-w-[62ch] text-sm text-muted">{{ t("library.danger.description") }}</p>

    <dl class="m-0 flex flex-wrap gap-6 [&_dt]:text-xs [&_dt]:text-muted [&_dd]:m-0 [&_dd]:text-sm">
      <div>
        <dt>{{ t("library.name") }}</dt>
        <dd>{{ library.name }}</dd>
      </div>
      <div>
        <dt>{{ t("library.stats.series") }}</dt>
        <dd>{{ formatCount(library.stats.series) }}</dd>
      </div>
      <div>
        <dt>{{ t("common.status") }}</dt>
        <dd>
          <ReadOnlyBadge
            :writable="library.effective_writable"
            :reason="library.read_only_reason"
          />
        </dd>
      </div>
    </dl>

    <p v-if="disabled" class="text-sm text-error" role="alert">
      {{ t("library.danger.deleteRunning") }}
    </p>

    <AppButton
      data-testid="danger-delete"
      variant="danger"
      :disabled="disabled"
      @click="emit('requestDelete')"
    >
      {{ t("library.danger.delete") }}
    </AppButton>
  </div>
</template>
