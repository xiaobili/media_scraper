<script setup lang="ts">
import { computed } from "vue";
import { useI18n } from "vue-i18n";
import type { PlanSidecars } from "@/domain/plan";
import { pathBasename } from "@/lib/plan";

const props = defineProps<{ sidecars: PlanSidecars }>();

const { t } = useI18n();

const knownKeys = new Set(["episode_nfo", "series_nfo", "images"]);

const chips = computed(() => {
  const values: { key: string; label: string }[] = [];
  const sidecars = props.sidecars;

  if (sidecars.episode_nfo !== null) {
    values.push({
      key: "episode_nfo",
      label: pathBasename(sidecars.episode_nfo.dst) || t("plan.summary.nfo", { count: 1 }),
    });
  }
  if (sidecars.series_nfo !== null) {
    values.push({
      key: "series_nfo",
      label: pathBasename(sidecars.series_nfo.dst) || t("plan.summary.nfo", { count: 1 }),
    });
  }
  for (const [index, image] of sidecars.images.entries()) {
    values.push({
      key: `image-${index}`,
      label: pathBasename(image.dst) || image.kind,
    });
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
  <span class="sidecar-chips" data-testid="plan-sidecars">
    <span v-for="chip in chips" :key="chip.key" class="sidecar-chip" data-testid="plan-sidecar">
      {{ chip.label }}
    </span>
    <details
      v-if="unknownEntries.length > 0"
      class="sidecar-unknown"
      data-testid="plan-sidecar-unknown"
    >
      <summary>{{ t("plan.sidecars.unknown") }}</summary>
      <pre class="sidecar-unknown__json">{{ unknownJson }}</pre>
    </details>
    <span v-if="chips.length === 0 && unknownEntries.length === 0">—</span>
  </span>
</template>

<style scoped>
.sidecar-chips {
  display: inline-flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-1);
}

.sidecar-chip {
  padding: 0 var(--space-2);
  border: 1px solid var(--line);
  border-radius: var(--radius-1);
  background: var(--surface-1);
  color: var(--text-muted);
  font-family: var(--font-mono);
  font-size: var(--text-2xs);
  line-height: 20px;
  white-space: nowrap;
}

.sidecar-unknown {
  color: var(--text-muted);
  font-size: var(--text-2xs);
}

.sidecar-unknown summary {
  cursor: pointer;
}

.sidecar-unknown__json {
  max-width: 32ch;
  margin: var(--space-1) 0 0;
  overflow-wrap: anywhere;
  font-family: var(--font-mono);
  font-size: var(--text-2xs);
  white-space: pre-wrap;
}
</style>
