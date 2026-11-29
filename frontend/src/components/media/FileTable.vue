<script setup lang="ts">
import { useI18n } from "vue-i18n";
import type { MediaFile } from "@/domain/series";
import { formatBytes } from "@/lib/format";
import { indexStateLabelKey, parseStateLabelKey } from "@/lib/labels";
import { episodeCode } from "@/lib/review";

withDefaults(
  defineProps<{
    files: MediaFile[];
    loading?: boolean;
  }>(),
  { loading: false },
);

const { t } = useI18n();

function seasonEpisode(file: MediaFile): string {
  if (file.season_number === null || file.episode_start === null) return "—";
  return episodeCode(file.season_number, file.episode_start, file.episode_end);
}
</script>

<template>
  <div class="file-table">
    <table v-if="loading || files.length > 0" class="file-table__table table table-sm">
      <caption class="sr-only">
        {{
          t("review.files")
        }}
      </caption>
      <thead>
        <tr>
          <th scope="col">{{ t("review.fileColumns.file") }}</th>
          <th scope="col">{{ t("review.fileColumns.path") }}</th>
          <th scope="col">{{ t("review.fileColumns.seasonEpisode") }}</th>
          <th scope="col">{{ t("review.fileColumns.size") }}</th>
          <th scope="col">{{ t("review.fileColumns.parseState") }}</th>
          <th scope="col">{{ t("review.fileColumns.indexState") }}</th>
        </tr>
      </thead>
      <tbody v-if="loading">
        <tr
          v-for="row in 3"
          :key="row"
          class="file-table__skeleton"
          data-testid="file-row-skeleton"
        >
          <td colspan="6"><span class="file-table__skeleton-bar" /></td>
        </tr>
      </tbody>
      <tbody v-else>
        <tr v-for="file in files" :key="file.id" :data-testid="`file-row-${file.id}`">
          <td class="file-table__name">{{ file.name }}</td>
          <td>
            <code class="file-table__path" :title="file.path">{{ file.path }}</code>
          </td>
          <td class="file-table__mono">{{ seasonEpisode(file) }}</td>
          <td class="file-table__mono">{{ formatBytes(file.size_bytes) }}</td>
          <td>{{ t(parseStateLabelKey(file.parse_state)) }}</td>
          <td>{{ t(indexStateLabelKey(file.index_state)) }}</td>
        </tr>
      </tbody>
    </table>

    <p v-else class="file-table__empty">{{ t("review.noFiles") }}</p>
  </div>
</template>

<style scoped>
.file-table {
  overflow-x: auto;
}

.file-table__table {
  width: 100%;
  border-collapse: collapse;
  font-size: var(--text-sm);
}

.file-table__table th,
.file-table__table td {
  padding: var(--space-2);
  border-top: 1px solid var(--line);
  text-align: left;
  vertical-align: top;
}

.file-table__table th {
  border-top: 0;
  color: var(--text-muted);
  font-size: var(--text-xs);
  font-weight: var(--weight-medium);
  white-space: nowrap;
}

.file-table__name {
  min-width: 140px;
  overflow-wrap: anywhere;
}

.file-table__path {
  display: block;
  max-width: 280px;
  overflow: hidden;
  color: var(--text-faint);
  font-family: var(--font-mono);
  font-size: var(--text-2xs);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.file-table__mono {
  font-family: var(--font-mono);
  font-size: var(--text-xs);
  white-space: nowrap;
}

.file-table__skeleton-bar {
  display: block;
  height: 12px;
  background: var(--surface-3);
}

.file-table__empty {
  padding: var(--space-4);
  border: 1px solid var(--line);
  color: var(--text-muted);
  font-size: var(--text-sm);
}
</style>
