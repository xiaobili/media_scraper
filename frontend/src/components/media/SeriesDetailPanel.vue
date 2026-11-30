<script setup lang="ts">
import { computed, ref } from "vue";
import { useI18n } from "vue-i18n";
import type { AppError } from "@/api/normalize";
import AppButton from "@/components/base/AppButton.vue";
import ErrorState from "@/components/base/ErrorState.vue";
import type { MediaFile, Series } from "@/domain/series";
import { providerLabelKey } from "@/lib/labels";
import { seriesDisplayTitle } from "@/lib/review";
import ConfidenceMeter from "./ConfidenceMeter.vue";
import FileTable from "./FileTable.vue";
import MatchStatePill from "./MatchStatePill.vue";
import PosterFrame from "./PosterFrame.vue";
import SeasonBlock from "./SeasonBlock.vue";

const props = withDefaults(
  defineProps<{
    series: Series;
    files: MediaFile[];
    filesLoading: boolean;
    filesError: AppError | null;
    showCandidatesAction?: boolean;
  }>(),
  { showCandidatesAction: true },
);

const emit = defineEmits<{
  scrape: [];
  clearMatch: [];
  ignore: [];
  unignore: [];
  openCandidates: [];
  generatePlan: [];
}>();

const { t } = useI18n();

type DetailTab = "seasons" | "files";
const tab = ref<DetailTab>("seasons");

const title = computed(() => seriesDisplayTitle(props.series));
const mediaType = computed(() => t(`mediaType.${props.series.media_type}`));
const provider = computed(() =>
  props.series.provider ? t(providerLabelKey(props.series.provider)) : "—",
);
const canScrape = computed(
  () => props.series.provider !== null && props.series.provider_subject_id !== null,
);
const canGeneratePlan = computed(
  () => props.series.match_state === "matched" || props.series.match_state === "locked",
);
const isLocked = computed(() => props.series.locked || props.series.match_state === "locked");
const isIgnored = computed(() => props.series.match_state === "ignored");
</script>

<template>
  <article class="series-detail" aria-labelledby="series-detail-title">
    <header class="series-detail__header">
      <PosterFrame :src="series.poster_url" :alt="title" :fallback="mediaType.slice(0, 1)" />
      <div class="series-detail__heading">
        <h2 id="series-detail-title" class="series-detail__title">{{ title }}</h2>
        <p v-if="series.original_title || series.parsed_year" class="series-detail__original">
          <span v-if="series.original_title">{{ series.original_title }}</span>
          <span v-if="series.parsed_year">{{ series.parsed_year }}</span>
        </p>
        <p class="series-detail__path" :title="series.folder_path">{{ series.folder_path }}</p>
        <div class="series-detail__status">
          <MatchStatePill :state="series.match_state" />
          <ConfidenceMeter :confidence="series.confidence" :locked="series.locked" />
        </div>
      </div>
    </header>

    <dl class="series-detail__facts">
      <div class="series-detail__fact">
        <dt>{{ t("review.parsed") }}</dt>
        <dd>
          {{ series.parsed_title || "—" }}
          <span v-if="series.parsed_year" class="series-detail__muted">
            · {{ series.parsed_year }}
          </span>
        </dd>
      </div>
      <div class="series-detail__fact">
        <dt>{{ t("review.matched") }}</dt>
        <dd>
          <span>{{ provider }}</span>
          <template v-if="series.provider_subject_id">
            <span class="series-detail__muted"> · {{ series.provider_subject_id }}</span>
          </template>
          <span class="series-detail__muted">
            · {{ isLocked ? t("review.locked") : t("review.notLocked") }}
          </span>
        </dd>
      </div>
    </dl>

    <slot name="candidates" />

    <div class="series-detail__tabs" role="tablist" :aria-label="t('review.title')">
      <button
        type="button"
        role="tab"
        class="series-detail__tab"
        data-testid="detail-tab-seasons"
        :aria-selected="tab === 'seasons'"
        :tabindex="tab === 'seasons' ? 0 : -1"
        @click="tab = 'seasons'"
      >
        {{ t("review.seasons") }}
      </button>
      <button
        type="button"
        role="tab"
        class="series-detail__tab"
        data-testid="detail-tab-files"
        :aria-selected="tab === 'files'"
        :tabindex="tab === 'files' ? 0 : -1"
        @click="tab = 'files'"
      >
        {{ t("review.files") }}
      </button>
    </div>

    <div v-if="tab === 'seasons'" class="series-detail__panel" role="tabpanel">
      <p v-if="series.seasons.length === 0" class="series-detail__empty">
        {{ t("review.noSeasons") }}
      </p>
      <div v-else class="series-detail__seasons">
        <SeasonBlock
          v-for="(season, index) in series.seasons"
          :key="season.id"
          :season="season"
          :default-open="index === 0"
        />
      </div>
    </div>

    <div v-else class="series-detail__panel" role="tabpanel">
      <ErrorState
        v-if="filesError"
        :code="filesError.code"
        :title="t('review.files')"
        :message="filesError.message"
      />
      <FileTable v-else :files="files" :loading="filesLoading" />
    </div>

    <footer class="series-detail__actions">
      <AppButton
        data-testid="detail-scrape"
        variant="primary"
        :disabled="!canScrape"
        :title="!canScrape ? t('review.keyboard.unmatched') : undefined"
        @click="emit('scrape')"
      >
        {{ t("review.scrape") }}
      </AppButton>
      <AppButton
        v-if="showCandidatesAction"
        data-testid="detail-candidates"
        @click="emit('openCandidates')"
      >
        {{ t("review.candidates") }}
      </AppButton>
      <AppButton
        data-testid="detail-generate-plan"
        :disabled="!canGeneratePlan"
        :title="!canGeneratePlan ? t('review.planUnmatched') : undefined"
        @click="emit('generatePlan')"
      >
        {{ t("review.generatePlan") }}
      </AppButton>
      <AppButton data-testid="detail-clear" @click="emit('clearMatch')">
        {{ t("review.clearMatch") }}
      </AppButton>
      <AppButton v-if="isIgnored" data-testid="detail-unignore" @click="emit('unignore')">
        {{ t("review.unignore") }}
      </AppButton>
      <AppButton
        v-else
        data-testid="detail-ignore"
        :disabled="isLocked"
        :title="isLocked ? t('review.ignoreLocked') : undefined"
        @click="emit('ignore')"
      >
        {{ t("review.ignore") }}
      </AppButton>
    </footer>
  </article>
</template>

<style scoped>
.series-detail {
  display: grid;
  gap: var(--space-4);
  align-content: start;
}

.series-detail__header {
  display: grid;
  grid-template-columns: 96px minmax(0, 1fr);
  gap: var(--space-4);
  align-items: start;
}

.series-detail__header :deep(.poster-frame) {
  width: 96px;
}

.series-detail__heading {
  display: grid;
  min-width: 0;
  align-content: start;
  gap: var(--space-1);
}

.series-detail__title {
  font-size: var(--text-xl);
  font-weight: var(--weight-semibold);
}

.series-detail__original {
  display: flex;
  gap: var(--space-2);
  color: var(--text-muted);
  font-size: var(--text-sm);
}

.series-detail__path {
  overflow: hidden;
  color: var(--text-faint);
  font-family: var(--font-mono);
  font-size: var(--text-2xs);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.series-detail__status {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-3);
  padding-top: var(--space-1);
}

.series-detail__facts {
  display: grid;
  margin: 0;
  gap: var(--space-2);
  padding: var(--space-3);
  border: 1px solid var(--line);
  background: var(--surface-1);
}

.series-detail__fact {
  display: grid;
  grid-template-columns: 96px minmax(0, 1fr);
  gap: var(--space-2);
  font-size: var(--text-sm);
}

.series-detail__fact dt {
  color: var(--text-muted);
  font-size: var(--text-xs);
}

.series-detail__fact dd {
  margin: 0;
  overflow-wrap: anywhere;
}

.series-detail__muted {
  color: var(--text-muted);
}

.series-detail__tabs {
  display: flex;
  border-bottom: 1px solid var(--line);
}

.series-detail__tab {
  padding: var(--space-2) var(--space-3);
  border: 0;
  border-bottom: 2px solid transparent;
  background: transparent;
  color: var(--text-muted);
  font-size: var(--text-sm);
  cursor: pointer;
}

.series-detail__tab[aria-selected="true"] {
  border-bottom-color: var(--accent);
  color: var(--text);
}

.series-detail__panel {
  min-height: 120px;
}

.series-detail__seasons {
  display: grid;
  gap: var(--space-2);
}

.series-detail__empty {
  color: var(--text-muted);
  font-size: var(--text-sm);
}

.series-detail__actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
  padding-top: var(--space-3);
  border-top: 1px solid var(--line);
}

@media (max-width: 639px) {
  .series-detail__header {
    grid-template-columns: 72px minmax(0, 1fr);
  }

  .series-detail__header :deep(.poster-frame) {
    width: 72px;
  }
}
</style>
