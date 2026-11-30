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
  <article class="series-detail grid content-start gap-4" aria-labelledby="series-detail-title">
    <header
      class="series-detail__header grid grid-cols-[96px_minmax(0,1fr)] items-start gap-4 max-sm:grid-cols-[72px_minmax(0,1fr)]"
    >
      <PosterFrame
        class="w-24 max-sm:w-[72px]"
        :src="series.poster_url"
        :alt="title"
        :fallback="mediaType.slice(0, 1)"
      />
      <div class="grid min-w-0 content-start gap-1">
        <h2 id="series-detail-title" class="text-xl font-semibold">{{ title }}</h2>
        <p v-if="series.original_title || series.parsed_year" class="flex gap-2 text-sm text-muted">
          <span v-if="series.original_title">{{ series.original_title }}</span>
          <span v-if="series.parsed_year">{{ series.parsed_year }}</span>
        </p>
        <p class="truncate font-mono text-2xs text-faint" :title="series.folder_path">
          {{ series.folder_path }}
        </p>
        <div class="flex flex-wrap items-center gap-3 pt-1">
          <MatchStatePill :state="series.match_state" />
          <ConfidenceMeter :confidence="series.confidence" :locked="series.locked" />
        </div>
      </div>
    </header>

    <dl class="m-0 grid gap-2 border border-line bg-base-200 p-3">
      <div class="grid grid-cols-[96px_minmax(0,1fr)] gap-2 text-sm">
        <dt class="text-xs text-muted">{{ t("review.parsed") }}</dt>
        <dd class="m-0 break-words">
          {{ series.parsed_title || "—" }}
          <span v-if="series.parsed_year" class="text-muted">
            · {{ series.parsed_year }}
          </span>
        </dd>
      </div>
      <div class="grid grid-cols-[96px_minmax(0,1fr)] gap-2 text-sm">
        <dt class="text-xs text-muted">{{ t("review.matched") }}</dt>
        <dd class="m-0 break-words">
          <span>{{ provider }}</span>
          <template v-if="series.provider_subject_id">
            <span class="text-muted"> · {{ series.provider_subject_id }}</span>
          </template>
          <span class="text-muted">
            · {{ isLocked ? t("review.locked") : t("review.notLocked") }}
          </span>
        </dd>
      </div>
    </dl>

    <slot name="candidates" />

    <div class="flex border-b border-line" role="tablist" :aria-label="t('review.title')">
      <button
        type="button"
        role="tab"
        class="border-0 border-b-2 border-transparent bg-transparent px-3 py-2 text-sm text-muted aria-selected:border-primary aria-selected:text-base-content"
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
        class="border-0 border-b-2 border-transparent bg-transparent px-3 py-2 text-sm text-muted aria-selected:border-primary aria-selected:text-base-content"
        data-testid="detail-tab-files"
        :aria-selected="tab === 'files'"
        :tabindex="tab === 'files' ? 0 : -1"
        @click="tab = 'files'"
      >
        {{ t("review.files") }}
      </button>
    </div>

    <div v-if="tab === 'seasons'" class="min-h-[120px]" role="tabpanel">
      <p v-if="series.seasons.length === 0" class="text-sm text-muted">
        {{ t("review.noSeasons") }}
      </p>
      <div v-else class="grid gap-2">
        <SeasonBlock
          v-for="(season, index) in series.seasons"
          :key="season.id"
          :season="season"
          :default-open="index === 0"
        />
      </div>
    </div>

    <div v-else class="min-h-[120px]" role="tabpanel">
      <ErrorState
        v-if="filesError"
        :code="filesError.code"
        :title="t('review.files')"
        :message="filesError.message"
      />
      <FileTable v-else :files="files" :loading="filesLoading" />
    </div>

    <footer class="flex flex-wrap gap-2 border-t border-line pt-3">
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

