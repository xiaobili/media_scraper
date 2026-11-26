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
  <div class="danger-zone" data-testid="danger-zone">
    <p class="danger-zone__description">{{ t("library.danger.description") }}</p>

    <dl class="danger-zone__facts">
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

    <p v-if="disabled" class="danger-zone__warning" role="alert">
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

<style scoped>
.danger-zone {
  display: grid;
  gap: var(--space-4);
  max-width: 640px;
  padding: var(--space-4);
  border: 1px solid var(--danger);
  background: var(--surface-1);
}

.danger-zone__description {
  max-width: 62ch;
  color: var(--text-muted);
  font-size: var(--text-sm);
}

.danger-zone__facts {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-6);
  margin: 0;
}

.danger-zone__facts dt {
  color: var(--text-muted);
  font-size: var(--text-xs);
}

.danger-zone__facts dd {
  margin: 0;
  font-size: var(--text-sm);
}

.danger-zone__warning {
  color: var(--danger);
  font-size: var(--text-sm);
}
</style>
