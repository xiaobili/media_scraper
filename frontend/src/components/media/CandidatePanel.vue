<script setup lang="ts">
import { computed, ref, watch } from "vue";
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
  <section class="candidate-panel" aria-labelledby="candidate-panel-title">
    <header class="candidate-panel__header">
      <h2 id="candidate-panel-title" class="candidate-panel__title">
        {{ t("review.candidates") }}
      </h2>
      <p v-if="searchedQuery" class="candidate-panel__searched">
        {{ searchedQuery }}
        <template v-if="searchedProvider"> · {{ t(`provider.${searchedProvider}`) }}</template>
      </p>
    </header>

    <div class="candidate-panel__search">
      <AppInput
        v-model="query"
        data-testid="candidate-query"
        :disabled="loading"
        :aria-label="t('review.candidateQuery')"
      />
      <select
        class="candidate-panel__select"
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

    <p v-if="!searched" class="candidate-panel__hint">{{ t("review.candidateInitial") }}</p>

    <div v-if="error" class="candidate-panel__error" role="alert">
      <p class="candidate-panel__error-title">{{ t("review.candidateError") }}</p>
      <code class="candidate-panel__error-code">{{ error.code }}</code>
      <p class="candidate-panel__error-message">{{ error.message }}</p>
      <p v-if="candidates.length > 0" class="candidate-panel__error-note">
        {{ t("review.candidateKeepPrevious") }}
      </p>
      <AppButton data-testid="candidate-retry" @click="emit('retry')">
        {{ t("common.retry") }}
      </AppButton>
    </div>

    <div v-if="loading" class="candidate-panel__skeletons" aria-busy="true">
      <div v-for="row in 3" :key="row" class="candidate-skeleton" />
    </div>

    <p
      v-else-if="searched && candidates.length === 0 && !error"
      class="candidate-panel__empty"
    >
      {{ t("review.candidateEmpty") }}
    </p>

    <ul v-if="candidates.length > 0" class="candidate-panel__list">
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

    <div class="candidate-panel__manual">
      <button
        type="button"
        class="candidate-panel__manual-toggle"
        data-testid="candidate-manual-toggle"
        :aria-expanded="manualOpen"
        @click="manualOpen = !manualOpen"
      >
        {{ t("review.candidateManual") }}
      </button>

      <div v-if="manualOpen" class="candidate-panel__manual-body">
        <p class="candidate-panel__hint">{{ t("review.candidateManualHint") }}</p>
        <div class="candidate-panel__manual-row">
          <select
            class="candidate-panel__select"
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
        <p v-if="manualError" class="candidate-panel__manual-error" role="alert">
          {{ manualError }}
        </p>
        <AppButton data-testid="candidate-manual-submit" @click="submitManual">
          {{ t("review.candidateManualAction") }}
        </AppButton>
      </div>
    </div>
  </section>
</template>

<style scoped>
.candidate-panel {
  display: grid;
  gap: var(--space-3);
  align-content: start;
}

.candidate-panel__header {
  display: grid;
  gap: var(--space-1);
}

.candidate-panel__title {
  font-size: var(--text-md);
  font-weight: var(--weight-semibold);
}

.candidate-panel__searched {
  color: var(--text-muted);
  font-family: var(--font-mono);
  font-size: var(--text-2xs);
}

.candidate-panel__search {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 96px auto;
  gap: var(--space-2);
  align-items: center;
}

.candidate-panel__select {
  height: var(--control);
  padding: 0 var(--space-2);
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-1);
  background: var(--surface-2);
  color: var(--text);
  font-size: var(--text-sm);
}

.candidate-panel__hint,
.candidate-panel__empty {
  color: var(--text-muted);
  font-size: var(--text-sm);
}

.candidate-panel__error {
  display: grid;
  justify-items: start;
  gap: var(--space-1);
  padding: var(--space-3);
  border: 1px solid var(--danger);
  background: var(--surface-1);
}

.candidate-panel__error-title {
  font-weight: var(--weight-semibold);
}

.candidate-panel__error-code {
  color: var(--danger);
  font-family: var(--font-mono);
  font-size: var(--text-xs);
}

.candidate-panel__error-message,
.candidate-panel__error-note {
  color: var(--text-muted);
  font-size: var(--text-xs);
}

.candidate-panel__skeletons,
.candidate-panel__list {
  display: grid;
  gap: var(--space-2);
}

.candidate-panel__skeletons {
  min-height: 120px;
}

.candidate-skeleton {
  height: 96px;
  border: 1px solid var(--line);
  background: var(--surface-2);
}

.candidate-panel__list {
  margin: 0;
  padding: 0;
  list-style: none;
}

.candidate-panel__manual {
  display: grid;
  gap: var(--space-2);
  padding-top: var(--space-2);
  border-top: 1px solid var(--line);
}

.candidate-panel__manual-toggle {
  justify-self: start;
  padding: 0;
  border: 0;
  background: transparent;
  color: var(--info);
  font-size: var(--text-xs);
  cursor: pointer;
}

.candidate-panel__manual-body {
  display: grid;
  justify-items: start;
  gap: var(--space-2);
}

.candidate-panel__manual-row {
  display: grid;
  width: 100%;
  grid-template-columns: 96px minmax(0, 1fr);
  gap: var(--space-2);
}

.candidate-panel__manual-error {
  color: var(--danger);
  font-size: var(--text-xs);
}
</style>
