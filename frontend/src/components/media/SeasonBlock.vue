<script setup lang="ts">
import { computed, ref } from "vue";
import { useI18n } from "vue-i18n";
import type { Season } from "@/domain/series";
import { episodeCode } from "@/lib/review";

const props = withDefaults(
  defineProps<{
    season: Season;
    defaultOpen?: boolean;
  }>(),
  { defaultOpen: false },
);

const { t } = useI18n();
const open = ref(props.defaultOpen);

const episodes = computed(() =>
  [...props.season.episodes].sort((a, b) => a.episode_number - b.episode_number),
);
const episodeCount = computed(() => props.season.episode_count ?? props.season.episodes.length);
const seasonLabel = computed(
  () => props.season.name?.trim() || `S${String(props.season.season_number).padStart(2, "0")}`,
);
</script>

<template>
  <section
    class="season-block border border-line bg-base-200"
    :data-testid="`season-block-${season.season_number}`"
  >
    <button
      type="button"
      class="flex w-full items-baseline gap-3 border-0 bg-transparent p-3 text-left text-base-content hover:bg-base-300"
      :aria-expanded="open"
      :aria-controls="`season-body-${season.id}`"
      @click="open = !open"
    >
      <span class="font-medium">{{ seasonLabel }}</span>
      <span class="text-xs text-muted">{{
        t("review.episodeCount", { count: episodeCount })
      }}</span>
      <span class="ml-auto font-mono text-muted" aria-hidden="true">{{ open ? "−" : "+" }}</span>
    </button>

    <ul
      v-if="open"
      :id="`season-body-${season.id}`"
      class="m-0 grid list-none border-t border-line p-0"
    >
      <li
        v-for="episode in episodes"
        :key="episode.id"
        class="grid grid-cols-[64px_minmax(0,1fr)_96px_72px] items-baseline gap-2 border-t border-line px-3 py-2 text-sm first:border-t-0 max-sm:grid-cols-[64px_minmax(0,1fr)]"
      >
        <code class="font-mono text-xs text-muted">{{
          episodeCode(season.season_number, episode.episode_number)
        }}</code>
        <span class="truncate">{{ episode.title?.trim() || "—" }}</span>
        <span class="font-mono text-2xs text-muted max-sm:hidden">{{
          episode.air_date || "—"
        }}</span>
        <span class="font-mono text-2xs text-muted max-sm:hidden">
          {{
            episode.runtime_minutes === null
              ? "—"
              : t("review.runtimeMinutes", { count: episode.runtime_minutes })
          }}
        </span>
      </li>
    </ul>
  </section>
</template>
