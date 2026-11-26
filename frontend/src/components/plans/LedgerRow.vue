<script setup lang="ts">
import { computed } from "vue";
import { useI18n } from "vue-i18n";
import PathText from "@/components/base/PathText.vue";
import StatusBadge from "@/components/base/StatusBadge.vue";
import type { PlanItem } from "@/domain/plan";
import { planActionLabelKey, planItemStatusLabelKey, toneForPlanItemStatus } from "@/lib/labels";
import SidecarChips from "./SidecarChips.vue";

const props = defineProps<{ index: number; item: PlanItem }>();

const { t } = useI18n();

const indexLabel = computed(() => String(props.index).padStart(2, "0"));
const statusLabel = computed(() => t(planItemStatusLabelKey(props.item.status)));
const statusTone = computed(() => toneForPlanItemStatus(props.item.status));
const actionLabel = computed(() => t(planActionLabelKey(props.item.action)));
</script>

<template>
  <tr
    class="ledger-row"
    :class="{ 'ledger-row--failed': item.status === 'failed' }"
    :data-testid="`plan-row-${item.id}`"
  >
    <td class="ledger-row__index">{{ indexLabel }}</td>
    <td class="ledger-row__state">
      <StatusBadge :tone="statusTone" :label="statusLabel" />
      <span class="ledger-row__action">{{ actionLabel }}</span>
    </td>
    <td class="ledger-row__path">
      <span class="ledger-row__label" data-testid="ledger-before-label">
        {{ t("plan.ledger.before") }}
      </span>
      <PathText v-if="item.src_path" :path="item.src_path" />
      <span v-else class="ledger-row__muted">—</span>
    </td>
    <td class="ledger-row__path">
      <span class="ledger-row__label" data-testid="ledger-after-label">
        {{ t("plan.ledger.after") }}
      </span>
      <PathText v-if="item.dst_path" :path="item.dst_path" />
      <span v-else class="ledger-row__muted">—</span>
    </td>
    <td class="ledger-row__sidecars">
      <span class="ledger-row__label">{{ t("plan.ledger.sidecars") }}</span>
      <SidecarChips :sidecars="item.sidecars" />
    </td>
    <td class="ledger-row__error">
      <span class="ledger-row__label">{{ t("plan.ledger.error") }}</span>
      <span v-if="item.error_message">{{ item.error_message }}</span>
      <span v-else class="ledger-row__muted">—</span>
    </td>
  </tr>
</template>

<style scoped>
.ledger-row td {
  padding: var(--space-2) var(--space-3);
  border-bottom: 1px solid var(--line);
  vertical-align: top;
}

.ledger-row__index {
  width: 3.5ch;
  color: var(--text-faint);
  font-family: var(--font-mono);
  font-size: var(--text-xs);
  font-variant-numeric: tabular-nums;
}

.ledger-row__state {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: var(--space-2);
  white-space: nowrap;
}

.ledger-row__action {
  color: var(--text-muted);
  font-size: var(--text-xs);
}

.ledger-row__path {
  min-width: 0;
}

.ledger-row__sidecars {
  min-width: 0;
}

.ledger-row__error {
  color: var(--danger);
  font-size: var(--text-xs);
  overflow-wrap: anywhere;
}

.ledger-row--failed .ledger-row__error {
  color: var(--danger);
}

.ledger-row__muted {
  color: var(--text-faint);
}

.ledger-row__label {
  display: none;
  color: var(--text-faint);
  font-size: var(--text-2xs);
}

@media (max-width: 959px) {
  .ledger-row {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: var(--space-2);
    padding: var(--space-3);
    border-bottom: 1px solid var(--line);
  }

  .ledger-row > td {
    min-width: 0;
  }

  .ledger-row__path {
    overflow: hidden;
  }

  .ledger-row td {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: var(--space-1);
    padding: 0;
    border-bottom: 0;
  }

  .ledger-row__label {
    display: block;
  }
}
</style>
