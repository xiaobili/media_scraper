<script setup lang="ts">
import { computed } from "vue";
import { useI18n } from "vue-i18n";
import PathText from "@/components/base/PathText.vue";
import type { PlanSeriesSidecar } from "@/domain/plan";
import { planItemStatusLabelKey } from "@/lib/labels";
import { pathBasename } from "@/lib/plan";

const props = defineProps<{ sidecars: PlanSeriesSidecar[] }>();
const { t } = useI18n();

interface SidecarGroup {
  seriesId: number;
  title: string;
  folder: string;
  files: PlanSeriesSidecar[];
}

const groups = computed<SidecarGroup[]>(() => {
  const bySeries = new Map<number, SidecarGroup>();
  for (const sidecar of props.sidecars) {
    const group = bySeries.get(sidecar.series_id);
    if (group) {
      group.files.push(sidecar);
    } else {
      bySeries.set(sidecar.series_id, {
        seriesId: sidecar.series_id,
        title: sidecar.series_title,
        folder: sidecar.folder_path,
        files: [sidecar],
      });
    }
  }
  return [...bySeries.values()];
});

function kindLabel(kind: PlanSeriesSidecar["kind"]): string {
  return t(`plan.seriesSidecars.kind.${kind}`);
}
</script>

<template>
  <section
    v-if="sidecars.length > 0"
    class="series-sidecars"
    data-testid="plan-series-sidecars"
  >
    <header class="series-sidecars__header">
      <h3>{{ t("plan.seriesSidecars.title") }}</h3>
      <span>{{ t("plan.seriesSidecars.count", { count: sidecars.length }) }}</span>
    </header>
    <div
      v-for="group in groups"
      :key="group.seriesId"
      class="series-sidecars__group"
      data-testid="plan-series-group"
    >
      <div class="series-sidecars__group-head">
        <strong>{{ group.title }}</strong>
        <PathText :path="group.folder" />
      </div>
      <ul class="series-sidecars__files">
        <li
          v-for="file in group.files"
          :key="file.id"
          class="series-sidecars__file"
          data-testid="plan-series-file"
        >
          <span class="series-sidecars__kind">{{ kindLabel(file.kind) }}</span>
          <code>{{ pathBasename(file.dst) }}</code>
          <span class="series-sidecars__status">
            {{ t(planItemStatusLabelKey(file.status)) }}
          </span>
        </li>
      </ul>
    </div>
  </section>
</template>

<style scoped>
.series-sidecars {
  display: grid;
  min-width: 0;
  gap: var(--space-2);
  padding: var(--space-3) var(--space-4);
  border: 1px solid var(--line);
  background: var(--surface-1);
}

.series-sidecars__header {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  justify-content: space-between;
  gap: var(--space-2);
  color: var(--text-muted);
  font-size: var(--text-xs);
}

.series-sidecars__header h3 {
  margin: 0;
  color: var(--text);
  font-size: var(--text-sm);
  font-weight: 600;
}

.series-sidecars__group {
  display: grid;
  min-width: 0;
  gap: var(--space-2);
  padding-top: var(--space-2);
  border-top: 1px solid var(--line);
}

.series-sidecars__group-head {
  display: flex;
  min-width: 0;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2);
  font-size: var(--text-sm);
}

.series-sidecars__group-head :deep(.path-text) {
  min-width: 0;
  flex: 1 1 auto;
}

.series-sidecars__files {
  display: flex;
  min-width: 0;
  flex-wrap: wrap;
  gap: var(--space-2);
  margin: 0;
  padding: 0;
  list-style: none;
}

.series-sidecars__file {
  display: inline-flex;
  max-width: 100%;
  min-width: 0;
  align-items: center;
  gap: var(--space-1);
  padding: 2px var(--space-2);
  border: 1px solid var(--line);
  background: var(--surface-2);
  font-size: var(--text-xs);
}

.series-sidecars__kind {
  color: var(--text-muted);
}

.series-sidecars__status {
  color: var(--text-muted);
}

.series-sidecars__file code {
  min-width: 0;
  overflow-wrap: anywhere;
  font-family: var(--font-mono);
}
</style>
