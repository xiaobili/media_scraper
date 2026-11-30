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
  <div class="page review-entry grid gap-5">
    <header class="review-entry__header grid gap-2">
      <h1 class="text-[32px]">{{ t("review.entryTitle") }}</h1>
      <p class="text-sm text-muted">{{ t("review.entryDescription") }}</p>
    </header>

    <ErrorState
      v-if="error"
      :code="error.code"
      :title="t('review.entryTitle')"
      :message="error.message"
      retryable
      @retry="librariesQuery.refetch()"
    />

    <p v-else-if="librariesQuery.isPending.value || redirecting" class="text-sm text-muted">
      {{ redirecting ? t("review.entryRedirecting") : t("common.loading") }}
    </p>

    <EmptyState
      v-else-if="libraries.length === 0"
      :title="t('review.entryEmptyTitle')"
      :description="t('review.entryEmptyBody')"
    >
      <RouterLink class="text-sm text-info" to="/libraries/new">
        {{ t("library.add") }}
      </RouterLink>
    </EmptyState>

    <ul v-else class="m-0 grid list-none border-t border-line p-0">
      <li
        v-for="library in libraries"
        :key="library.id"
        class="review-entry__row flex items-center justify-between gap-4 border-b border-line py-3"
      >
        <div class="grid gap-1">
          <p class="text-base font-medium">{{ library.name }}</p>
          <p class="text-sm text-muted">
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
