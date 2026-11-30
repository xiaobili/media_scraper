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
    class="candidate-card card rounded-xs border border-line bg-base-200 p-3"
    :data-testid="`candidate-card-${candidate.subject_id}`"
  >
    <div class="grid grid-cols-[72px_minmax(0,1fr)] gap-3">
      <PosterFrame
        class="w-[72px]"
        :src="candidate.poster_url"
        :alt="title"
        :fallback="mediaType.slice(0, 1)"
        ratio="poster"
      />
      <div class="grid min-w-0 content-start gap-1">
        <p class="text-sm font-semibold">{{ title }}</p>
        <p v-if="candidate.original_title" class="text-2xs text-muted">
          {{ candidate.original_title }}
        </p>
        <p class="flex flex-wrap gap-2 text-2xs text-muted">
          <span>{{ candidate.year ?? "—" }}</span>
          <span>{{ mediaType }}</span>
          <span>{{ provider }}</span>
          <span>{{ t("review.episodeCount", { count: candidate.total_episodes ?? "—" }) }}</span>
        </p>
        <p class="flex flex-wrap gap-2 text-2xs text-muted">
          <span
            >{{ t("review.candidateRating") }} {{ candidate.vote_average?.toFixed(1) ?? "—" }}</span
          >
          <span>{{ t("review.candidatePopularity") }} {{ candidate.popularity ?? "—" }}</span>
        </p>
        <ConfidenceMeter :confidence="candidate.confidence" />
        <p v-if="active" class="text-2xs text-success">{{ t("review.candidateCurrent") }}</p>
        <div class="flex flex-wrap gap-2 pt-2">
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
    </div>
  </article>
</template>
