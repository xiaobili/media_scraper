import { useQuery } from "@tanstack/vue-query";
import { computed, type ComputedRef } from "vue";
import { listLibraries } from "@/api/libraries";
import { listPlanSummaries } from "@/api/plans";
import { queryKeys } from "@/api/query-keys";
import { useTaskActivity } from "@/composables/useTaskActivity";

export interface NavBadge {
  count: number;
  tone: "danger" | "info" | "warning";
}

export function useNavBadges(): {
  reviewBadge: ComputedRef<NavBadge | null>;
  planBadge: ComputedRef<NavBadge | null>;
  taskBadge: ComputedRef<NavBadge | null>;
} {
  const { runningCount, failedCount } = useTaskActivity();

  const librariesQuery = useQuery({
    queryKey: queryKeys.libraries,
    queryFn: listLibraries,
    staleTime: 60_000,
  });

  const draftPlansQuery = useQuery({
    queryKey: queryKeys.plans({ status: "draft", page_size: 1 }),
    queryFn: () => listPlanSummaries({ status: "draft", page_size: 1 }),
    staleTime: 30_000,
  });

  const failedPlansQuery = useQuery({
    queryKey: queryKeys.plans({ status: "failed", page_size: 1 }),
    queryFn: () => listPlanSummaries({ status: "failed", page_size: 1 }),
    staleTime: 30_000,
  });

  const taskBadge = computed<NavBadge | null>(() => {
    if (failedCount.value > 0) return { count: failedCount.value, tone: "danger" };
    if (runningCount.value > 0) return { count: runningCount.value, tone: "info" };
    return null;
  });

  const reviewBadge = computed<NavBadge | null>(() => {
    const libraries = librariesQuery.data.value;
    if (!libraries) return null;
    const count = libraries.reduce((sum, library) => sum + library.stats.review_pending, 0);
    return count > 0 ? { count, tone: "warning" } : null;
  });

  const planBadge = computed<NavBadge | null>(() => {
    const draft = draftPlansQuery.data.value?.total;
    const failed = failedPlansQuery.data.value?.total;
    if (draft === undefined && failed === undefined) return null;
    const count = (draft ?? 0) + (failed ?? 0);
    if (count === 0) return null;
    return { count, tone: (failed ?? 0) > 0 ? "danger" : "info" };
  });

  return { reviewBadge, planBadge, taskBadge };
}
