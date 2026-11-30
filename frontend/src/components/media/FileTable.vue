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
  <div class="overflow-x-auto">
    <table v-if="loading || files.length > 0" class="table table-sm w-full text-sm">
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
        <tr v-for="row in 3" :key="row" data-testid="file-row-skeleton">
          <td colspan="6"><span class="block h-3 bg-surface-3" /></td>
        </tr>
      </tbody>
      <tbody v-else>
        <tr v-for="file in files" :key="file.id" :data-testid="`file-row-${file.id}`">
          <td class="min-w-[140px] break-words">{{ file.name }}</td>
          <td>
            <code
              class="block max-w-[280px] truncate font-mono text-2xs text-faint"
              :title="file.path"
              >{{ file.path }}</code
            >
          </td>
          <td class="whitespace-nowrap font-mono text-xs">{{ seasonEpisode(file) }}</td>
          <td class="whitespace-nowrap font-mono text-xs">{{ formatBytes(file.size_bytes) }}</td>
          <td>{{ t(parseStateLabelKey(file.parse_state)) }}</td>
          <td>{{ t(indexStateLabelKey(file.index_state)) }}</td>
        </tr>
      </tbody>
    </table>

    <p v-else class="border border-line p-4 text-sm text-muted">{{ t("review.noFiles") }}</p>
  </div>
</template>
