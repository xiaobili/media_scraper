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
    class="grid min-w-0 gap-2 rounded-xs border border-line bg-base-200 px-4 py-3"
    data-testid="plan-series-sidecars"
  >
    <header class="flex flex-wrap items-baseline justify-between gap-2 text-xs text-muted">
      <h3 class="m-0 text-sm font-semibold text-base-content">
        {{ t("plan.seriesSidecars.title") }}
      </h3>
      <span>{{ t("plan.seriesSidecars.count", { count: sidecars.length }) }}</span>
    </header>
    <div
      v-for="group in groups"
      :key="group.seriesId"
      class="grid min-w-0 gap-2 border-t border-line pt-2"
      data-testid="plan-series-group"
    >
      <div class="flex min-w-0 flex-wrap items-center gap-2 text-sm">
        <strong>{{ group.title }}</strong>
        <PathText class="min-w-0 flex-1" :path="group.folder" />
      </div>
      <ul class="m-0 flex min-w-0 list-none flex-wrap gap-2 p-0">
        <li
          v-for="file in group.files"
          :key="file.id"
          class="inline-flex max-w-full min-w-0 items-center gap-1 border border-line bg-base-300 px-2 py-0.5 text-xs"
          data-testid="plan-series-file"
        >
          <span class="text-muted">{{ kindLabel(file.kind) }}</span>
          <code class="min-w-0 break-words font-mono">{{ pathBasename(file.dst) }}</code>
          <span class="text-muted">
            {{ t(planItemStatusLabelKey(file.status)) }}
          </span>
        </li>
      </ul>
    </div>
  </section>
</template>
