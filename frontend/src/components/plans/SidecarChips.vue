<script setup lang="ts">
import { computed } from "vue";
import { useI18n } from "vue-i18n";
import type { PlanSidecars } from "@/domain/plan";
import { pathBasename } from "@/lib/plan";

const props = defineProps<{ sidecars: PlanSidecars }>();

const { t } = useI18n();

const knownKeys = new Set(["episode_nfo", "images", "strm"]);

const chips = computed(() => {
  const values: { key: string; label: string }[] = [];
  const sidecars = props.sidecars;

  if (sidecars.episode_nfo !== null) {
    values.push({
      key: "episode_nfo",
      label: pathBasename(sidecars.episode_nfo.dst) || t("plan.summary.nfo", { count: 1 }),
    });
  }
  for (const [index, image] of sidecars.images.entries()) {
    values.push({
      key: `image-${index}`,
      label: pathBasename(image.dst) || image.kind,
    });
  }
  if (sidecars.strm) {
    values.push({
      key: "strm",
      label:
        sidecars.strm.url ??
        t("plan.strm.changes", { count: sidecars.strm.changes.length }),
    });
    for (const [index, change] of sidecars.strm.changes.entries()) {
      values.push({
        key: `strm-change-${index}`,
        label: `${t(`plan.strm.change.${change.change}`)} ${pathBasename(change.dst)}`,
      });
      if (change.change !== "conflict") continue;
      values.push({
        key: `strm-conflict-${index}`,
        label: `${t("plan.strm.conflict")}: ${change.reason ?? pathBasename(change.dst)}`,
      });
    }
  }
  return values;
});

const unknownEntries = computed(() =>
  Object.entries(props.sidecars).filter(([key]) => !knownKeys.has(key)),
);

const unknownJson = computed(() =>
  JSON.stringify(Object.fromEntries(unknownEntries.value), null, 2),
);
</script>

<template>
  <span class="sidecar-chips inline-flex flex-wrap items-center gap-1" data-testid="plan-sidecars">
    <span
      v-for="chip in chips"
      :key="chip.key"
      class="inline-flex items-center whitespace-nowrap rounded-xs border border-line bg-base-200 px-2 font-mono text-2xs leading-5 text-muted"
      :data-testid="chip.key === 'strm' ? 'plan-strm' : 'plan-sidecar'"
    >
      {{ chip.label }}
    </span>
    <details
      v-if="unknownEntries.length > 0"
      class="text-2xs text-muted"
      data-testid="plan-sidecar-unknown"
    >
      <summary class="cursor-pointer">{{ t("plan.sidecars.unknown") }}</summary>
      <pre class="mt-1 max-w-[32ch] whitespace-pre-wrap break-words font-mono text-2xs">{{
        unknownJson
      }}</pre>
    </details>
    <span v-if="chips.length === 0 && unknownEntries.length === 0">—</span>
  </span>
</template>
