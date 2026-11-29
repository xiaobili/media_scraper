<script setup lang="ts">
import { computed } from "vue";
import { useI18n } from "vue-i18n";
import AppButton from "@/components/base/AppButton.vue";
import PosterFrame from "./PosterFrame.vue";
import ConfidenceMeter from "./ConfidenceMeter.vue";
import type { Candidate } from "@/domain/series";
import { mediaTypeLabelKey, providerLabelKey } from "@/lib/labels";

const props = defineProps<{
  candidate: Candidate;
  active: boolean;
  locked: boolean;
  busy: boolean;
}>();

const emit = defineEmits<{
  lock: [candidate: Candidate];
  lockAndScrape: [candidate: Candidate];
}>();

const { t } = useI18n();

const title = computed(() => props.candidate.title);
const mediaType = computed(() => t(mediaTypeLabelKey(props.candidate.media_type)));
const provider = computed(() => t(providerLabelKey(props.candidate.provider)));
const lockedNow = computed(() => props.active && props.locked);
const lockLabel = computed(() =>
  lockedNow.value ? t("review.candidateLocked") : t("review.candidateLock"),
);
</script>

<template>
  <article
    class="candidate-card card rounded-xs border border-line bg-base-200"
    :data-testid="`candidate-card-${candidate.subject_id}`"
  >
    <PosterFrame
      :src="candidate.poster_url"
      :alt="title"
      :fallback="mediaType.slice(0, 1)"
      ratio="poster"
    />
    <div class="candidate-card__body">
      <p class="candidate-card__title">{{ title }}</p>
      <p v-if="candidate.original_title" class="candidate-card__original">
        {{ candidate.original_title }}
      </p>
      <p class="candidate-card__meta">
        <span>{{ candidate.year ?? "—" }}</span>
        <span>{{ mediaType }}</span>
        <span>{{ provider }}</span>
        <span>{{ t("review.episodeCount", { count: candidate.total_episodes ?? "—" }) }}</span>
      </p>
      <p class="candidate-card__meta">
        <span
          >{{ t("review.candidateRating") }} {{ candidate.vote_average?.toFixed(1) ?? "—" }}</span
        >
        <span>{{ t("review.candidatePopularity") }} {{ candidate.popularity ?? "—" }}</span>
      </p>
      <ConfidenceMeter :confidence="candidate.confidence" />
      <p v-if="active" class="candidate-card__active">{{ t("review.candidateCurrent") }}</p>
      <div class="candidate-card__actions">
        <AppButton
          :data-testid="`candidate-lock-${candidate.subject_id}`"
          :disabled="lockedNow || busy"
          :loading="busy"
          @click="emit('lock', candidate)"
        >
          {{ lockLabel }}
        </AppButton>
        <AppButton
          v-if="!lockedNow"
          :data-testid="`candidate-lock-scrape-${candidate.subject_id}`"
          variant="primary"
          :disabled="busy"
          :loading="busy"
          @click="emit('lockAndScrape', candidate)"
        >
          {{ t("review.candidateLockAndScrape") }}
        </AppButton>
      </div>
    </div>
  </article>
</template>

<style scoped>
.candidate-card {
  display: grid;
  grid-template-columns: 72px minmax(0, 1fr);
  gap: var(--space-3);
  padding: var(--space-3);
  border: 1px solid var(--line);
  background: var(--surface-1);
}

.candidate-card :deep(.poster-frame) {
  width: 72px;
}

.candidate-card__body {
  display: grid;
  min-width: 0;
  align-content: start;
  gap: var(--space-1);
}

.candidate-card__title {
  font-size: var(--text-sm);
  font-weight: var(--weight-semibold);
}

.candidate-card__original,
.candidate-card__meta {
  color: var(--text-muted);
  font-size: var(--text-2xs);
}

.candidate-card__meta {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
}

.candidate-card__active {
  color: var(--success);
  font-size: var(--text-2xs);
}

.candidate-card__actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
  padding-top: var(--space-2);
}
</style>
