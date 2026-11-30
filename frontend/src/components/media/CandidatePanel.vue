<script setup lang="ts">
import { ref, watch } from "vue";
import { useI18n } from "vue-i18n";
import type { AppError } from "@/api/normalize";
import AppButton from "@/components/base/AppButton.vue";
import AppInput from "@/components/base/AppInput.vue";
import CandidateCard from "./CandidateCard.vue";
import type { Candidate, Series } from "@/domain/series";
import type { Provider } from "@/domain/library";

const props = withDefaults(
  defineProps<{
    series: Series;
    candidates: Candidate[];
    loading: boolean;
    error: AppError | null;
    searched: boolean;
    searchedQuery: string;
    searchedProvider: Provider | null;
    busySubjectId?: string | null;
  }>(),
  { busySubjectId: null },
);

const emit = defineEmits<{
  search: [payload: { query: string; provider: Provider | null }];
  lock: [candidate: Candidate];
  lockAndScrape: [candidate: Candidate];
  manualLock: [payload: { provider: Provider; subjectId: string }];
  retry: [];
}>();

const { t } = useI18n();

const query = ref(props.series.parsed_title);
const provider = ref<Provider | null>(null);
const manualOpen = ref(false);
const manualProvider = ref<Provider>(props.series.provider ?? "tmdb");
const manualId = ref("");
const manualError = ref("");

function resetDraft(): void {
  query.value = props.series.parsed_title;
  provider.value = null;
  manualOpen.value = false;
  manualProvider.value = props.series.provider ?? "tmdb";
  manualId.value = "";
  manualError.value = "";
}

watch(() => props.series.id, resetDraft);
watch(
  () => props.series.provider,
  (next) => {
    if (next) manualProvider.value = next;
  },
);

const isActive = (candidate: Candidate): boolean =>
  props.series.provider === candidate.provider &&
  props.series.provider_subject_id === candidate.subject_id;

function search(): void {
  emit("search", { query: query.value.trim(), provider: provider.value });
}

function onProviderChange(event: Event): void {
  const value = (event.target as HTMLSelectElement).value;
  provider.value = value === "tmdb" || value === "bangumi" ? value : null;
}

function onManualProviderChange(event: Event): void {
  const value = (event.target as HTMLSelectElement).value;
  manualProvider.value = value === "bangumi" ? "bangumi" : "tmdb";
}

function submitManual(): void {
  const value = manualId.value.trim();
  if (!value) {
    manualError.value = t("review.candidateManualRequired");
    return;
  }
  manualError.value = "";
  emit("manualLock", { provider: manualProvider.value, subjectId: value });
}
</script>

<template>
  <section class="candidate-panel grid content-start gap-3" aria-labelledby="candidate-panel-title">
    <header class="grid gap-1">
      <h2 id="candidate-panel-title" class="text-base font-semibold">
        {{ t("review.candidates") }}
      </h2>
      <p v-if="searchedQuery" class="font-mono text-2xs text-muted">
        {{ searchedQuery }}
        <template v-if="searchedProvider"> · {{ t(`provider.${searchedProvider}`) }}</template>
      </p>
    </header>

    <div class="grid grid-cols-[minmax(0,1fr)_96px_auto] items-center gap-2">
      <AppInput
        v-model="query"
        data-testid="candidate-query"
        :disabled="loading"
        :aria-label="t('review.candidateQuery')"
      />
      <select
        class="select select-sm"
        data-testid="candidate-provider"
        :value="provider ?? ''"
        :aria-label="t('review.candidateProvider')"
        @change="onProviderChange"
      >
        <option value="">{{ t("review.candidateAllProviders") }}</option>
        <option value="tmdb">{{ t("provider.tmdb") }}</option>
        <option value="bangumi">{{ t("provider.bangumi") }}</option>
      </select>
      <AppButton
        data-testid="candidate-search"
        variant="primary"
        :loading="loading"
        @click="search"
      >
        {{ t("review.candidateSearchAction") }}
      </AppButton>
    </div>

    <p v-if="!searched" class="text-sm text-muted">{{ t("review.candidateInitial") }}</p>

    <div
      v-if="error"
      class="grid justify-items-start gap-1 border border-error bg-base-200 p-3"
      role="alert"
    >
      <p class="font-semibold">{{ t("review.candidateError") }}</p>
      <code class="font-mono text-xs text-error">{{ error.code }}</code>
      <p class="text-xs text-muted">{{ error.message }}</p>
      <p v-if="candidates.length > 0" class="text-xs text-muted">
        {{ t("review.candidateKeepPrevious") }}
      </p>
      <AppButton data-testid="candidate-retry" @click="emit('retry')">
        {{ t("common.retry") }}
      </AppButton>
    </div>

    <div v-if="loading" class="grid min-h-[120px] gap-2" aria-busy="true">
      <div v-for="row in 3" :key="row" class="h-24 border border-line bg-base-300" />
    </div>

    <p v-else-if="searched && candidates.length === 0 && !error" class="text-sm text-muted">
      {{ t("review.candidateEmpty") }}
    </p>

    <ul v-if="candidates.length > 0" class="m-0 grid list-none gap-2 p-0">
      <li v-for="candidate in candidates" :key="`${candidate.provider}-${candidate.subject_id}`">
        <CandidateCard
          :candidate="candidate"
          :active="isActive(candidate)"
          :locked="isActive(candidate) && series.locked"
          :busy="busySubjectId === candidate.subject_id"
          @lock="emit('lock', $event)"
          @lock-and-scrape="emit('lockAndScrape', $event)"
        />
      </li>
    </ul>

    <div class="grid gap-2 border-t border-line pt-2">
      <button
        type="button"
        class="justify-self-start border-0 bg-transparent p-0 text-xs text-info"
        data-testid="candidate-manual-toggle"
        :aria-expanded="manualOpen"
        @click="manualOpen = !manualOpen"
      >
        {{ t("review.candidateManual") }}
      </button>

      <div v-if="manualOpen" class="grid justify-items-start gap-2">
        <p class="text-sm text-muted">{{ t("review.candidateManualHint") }}</p>
        <div class="grid w-full grid-cols-[96px_minmax(0,1fr)] gap-2">
          <select
            class="select select-sm"
            data-testid="candidate-manual-provider"
            :value="manualProvider"
            :aria-label="t('review.candidateManualProvider')"
            @change="onManualProviderChange"
          >
            <option value="tmdb">{{ t("provider.tmdb") }}</option>
            <option value="bangumi">{{ t("provider.bangumi") }}</option>
          </select>
          <AppInput
            v-model="manualId"
            data-testid="candidate-manual-id"
            mono
            :aria-label="t('review.candidateManualId')"
          />
        </div>
        <p v-if="manualError" class="text-xs text-error" role="alert">
          {{ manualError }}
        </p>
        <AppButton data-testid="candidate-manual-submit" @click="submitManual">
          {{ t("review.candidateManualAction") }}
        </AppButton>
      </div>
    </div>
  </section>
</template>
