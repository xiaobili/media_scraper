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
  <section class="season-block" :data-testid="`season-block-${season.season_number}`">
    <button
      type="button"
      class="season-block__toggle"
      :aria-expanded="open"
      :aria-controls="`season-body-${season.id}`"
      @click="open = !open"
    >
      <span class="season-block__title">{{ seasonLabel }}</span>
      <span class="season-block__count">{{
        t("review.episodeCount", { count: episodeCount })
      }}</span>
      <span class="season-block__chevron" aria-hidden="true">{{ open ? "−" : "+" }}</span>
    </button>

    <ul v-if="open" :id="`season-body-${season.id}`" class="season-block__episodes">
      <li v-for="episode in episodes" :key="episode.id" class="episode-row">
        <code class="episode-row__code">{{
          episodeCode(season.season_number, episode.episode_number)
        }}</code>
        <span class="episode-row__title">{{ episode.title?.trim() || "—" }}</span>
        <span class="episode-row__date">{{ episode.air_date || "—" }}</span>
        <span class="episode-row__runtime">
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

<style scoped>
.season-block {
  border: 1px solid var(--line);
  background: var(--surface-1);
}

.season-block__toggle {
  display: flex;
  width: 100%;
  align-items: baseline;
  gap: var(--space-3);
  padding: var(--space-3);
  border: 0;
  background: transparent;
  color: var(--text);
  text-align: left;
  cursor: pointer;
}

.season-block__toggle:hover {
  background: var(--surface-2);
}

.season-block__title {
  font-weight: var(--weight-medium);
}

.season-block__count {
  color: var(--text-muted);
  font-size: var(--text-xs);
}

.season-block__chevron {
  margin-left: auto;
  color: var(--text-muted);
  font-family: var(--font-mono);
}

.season-block__episodes {
  display: grid;
  margin: 0;
  padding: 0;
  border-top: 1px solid var(--line);
  list-style: none;
}

.episode-row {
  display: grid;
  grid-template-columns: 64px minmax(0, 1fr) 96px 72px;
  gap: var(--space-2);
  align-items: baseline;
  padding: var(--space-2) var(--space-3);
  border-top: 1px solid var(--line);
  font-size: var(--text-sm);
}

.episode-row:first-child {
  border-top: 0;
}

.episode-row__code {
  color: var(--text-muted);
  font-family: var(--font-mono);
  font-size: var(--text-xs);
}

.episode-row__title {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.episode-row__date,
.episode-row__runtime {
  color: var(--text-muted);
  font-family: var(--font-mono);
  font-size: var(--text-2xs);
}

@media (max-width: 639px) {
  .episode-row {
    grid-template-columns: 64px minmax(0, 1fr);
  }

  .episode-row__date,
  .episode-row__runtime {
    display: none;
  }
}
</style>
