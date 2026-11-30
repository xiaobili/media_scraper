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

const labelClass = "hidden text-2xs text-faint max-[959px]:block";
const cellClass = "max-[959px]:grid max-[959px]:min-w-0 max-[959px]:gap-1 max-[959px]:border-0 max-[959px]:p-0";
</script>

<template>
  <tr
    class="ledger-row max-[959px]:grid max-[959px]:gap-2 max-[959px]:border-b max-[959px]:border-line max-[959px]:p-3"
    :class="{ 'ledger-row--failed': item.status === 'failed' }"
    :data-testid="`plan-row-${item.id}`"
  >
    <td class="w-[3.5ch] font-mono text-xs tabular-nums text-faint" :class="cellClass">
      {{ indexLabel }}
    </td>
    <td
      class="flex flex-wrap items-baseline gap-2 whitespace-nowrap"
      :class="cellClass"
    >
      <StatusBadge :tone="statusTone" :label="statusLabel" />
      <span class="text-xs text-muted">{{ actionLabel }}</span>
    </td>
    <td class="min-w-0 max-[959px]:overflow-hidden" :class="cellClass">
      <span :class="labelClass" data-testid="ledger-before-label">
        {{ t("plan.ledger.before") }}
      </span>
      <PathText v-if="item.src_path" :path="item.src_path" />
      <span v-else class="text-faint">—</span>
    </td>
    <td class="min-w-0 max-[959px]:overflow-hidden" :class="cellClass">
      <span :class="labelClass" data-testid="ledger-after-label">
        {{ t("plan.ledger.after") }}
      </span>
      <PathText v-if="item.dst_path" :path="item.dst_path" />
      <span v-else class="text-faint">—</span>
    </td>
    <td class="min-w-0" :class="cellClass">
      <span :class="labelClass">{{ t("plan.ledger.sidecars") }}</span>
      <SidecarChips :sidecars="item.sidecars" />
    </td>
    <td class="break-words text-xs text-error" :class="cellClass">
      <span :class="labelClass">{{ t("plan.ledger.error") }}</span>
      <span v-if="item.error_message">{{ item.error_message }}</span>
      <span v-else class="text-faint">—</span>
    </td>
  </tr>
</template>
