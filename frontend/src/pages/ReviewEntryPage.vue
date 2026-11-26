<script setup lang="ts">
import { useQuery } from "@tanstack/vue-query";
import { computed, watch } from "vue";
import { useI18n } from "vue-i18n";
import { RouterLink, useRouter } from "vue-router";
import { listLibraries } from "@/api/libraries";
import { normalizeError } from "@/api/normalize";
import { queryKeys } from "@/api/query-keys";
import AppButton from "@/components/base/AppButton.vue";
import EmptyState from "@/components/base/EmptyState.vue";
import ErrorState from "@/components/base/ErrorState.vue";
import type { Library } from "@/domain/library";
import { formatCount } from "@/lib/format";
import {
  readLastReviewLibrary,
  rememberReviewLibrary,
  resolveReviewEntry,
} from "@/lib/review-entry";

const { t } = useI18n();
const router = useRouter();

const librariesQuery = useQuery({
  queryKey: queryKeys.libraries,
  queryFn: listLibraries,
  staleTime: 60_000,
});

const libraries = computed<Library[]>(() => librariesQuery.data.value ?? []);
const error = computed(() =>
  librariesQuery.error.value ? normalizeError(librariesQuery.error.value) : null,
);
const redirectId = computed(() => {
  if (!librariesQuery.data.value) return null;
  return resolveReviewEntry(libraries.value, readLastReviewLibrary());
});
const redirecting = computed(() => redirectId.value !== null);

watch(
  redirectId,
  (id) => {
    if (id !== null) void router.replace({ name: "review", params: { id } });
  },
  { immediate: true },
);

function openLibrary(id: number): void {
  rememberReviewLibrary(id);
  void router.push({ name: "review", params: { id } });
}
</script>

<template>
  <div class="page review-entry">
    <header class="review-entry__header">
      <h1>{{ t("review.entryTitle") }}</h1>
      <p>{{ t("review.entryDescription") }}</p>
    </header>

    <ErrorState
      v-if="error"
      :code="error.code"
      :title="t('review.entryTitle')"
      :message="error.message"
      retryable
      @retry="librariesQuery.refetch()"
    />

    <p v-else-if="librariesQuery.isPending.value || redirecting" class="review-entry__loading">
      {{ redirecting ? t("review.entryRedirecting") : t("common.loading") }}
    </p>

    <EmptyState
      v-else-if="libraries.length === 0"
      :title="t('review.entryEmptyTitle')"
      :description="t('review.entryEmptyBody')"
    >
      <RouterLink class="review-entry__link" to="/libraries/new">
        {{ t("library.add") }}
      </RouterLink>
    </EmptyState>

    <ul v-else class="review-entry__list">
      <li v-for="library in libraries" :key="library.id" class="review-entry__row">
        <div class="review-entry__main">
          <p class="review-entry__name">{{ library.name }}</p>
          <p class="review-entry__meta">
            {{ t("review.entryPending", { count: formatCount(library.stats.review_pending) }) }}
          </p>
        </div>
        <AppButton
          :data-testid="`review-library-${library.id}`"
          variant="primary"
          @click="openLibrary(library.id)"
        >
          {{ t("review.entryOpen") }}
        </AppButton>
      </li>
    </ul>
  </div>
</template>

<style scoped>
.review-entry {
  display: grid;
  gap: var(--space-5);
}

.review-entry__header {
  display: grid;
  gap: var(--space-2);
}

.review-entry__header h1 {
  font-size: var(--text-2xl);
}

.review-entry__header p,
.review-entry__loading,
.review-entry__meta {
  color: var(--text-muted);
  font-size: var(--text-sm);
}

.review-entry__list {
  display: grid;
  margin: 0;
  padding: 0;
  border-top: 1px solid var(--line);
  list-style: none;
}

.review-entry__row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-4);
  padding: var(--space-3) 0;
  border-bottom: 1px solid var(--line);
}

.review-entry__main {
  display: grid;
  gap: var(--space-1);
}

.review-entry__name {
  font-size: var(--text-md);
  font-weight: var(--weight-medium);
}

.review-entry__link {
  color: var(--info);
  font-size: var(--text-sm);
}
</style>
