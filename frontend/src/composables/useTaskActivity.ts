import { useQuery } from "@tanstack/vue-query";
import { computed, type ComputedRef } from "vue";
import { listTasks } from "@/api/tasks";
import { queryKeys } from "@/api/query-keys";
import type { TaskSummary } from "@/domain/task";

export function useTaskActivity(): {
  runningTasks: ComputedRef<TaskSummary[]>;
  runningCount: ComputedRef<number>;
  failedCount: ComputedRef<number>;
  currentTask: ComputedRef<TaskSummary | null>;
} {
  const runningQuery = useQuery({
    queryKey: queryKeys.tasks({ status: "running", page_size: 100 }),
    queryFn: () => listTasks({ status: "running", page_size: 100 }),
    staleTime: 5_000,
  });
  const failedQuery = useQuery({
    queryKey: queryKeys.tasks({ status: "failed", page_size: 1 }),
    queryFn: () => listTasks({ status: "failed", page_size: 1 }),
    staleTime: 5_000,
  });

  const runningTasks = computed<TaskSummary[]>(() => runningQuery.data.value?.items ?? []);
  const runningCount = computed<number>(
    () => runningQuery.data.value?.total ?? runningTasks.value.length,
  );
  const failedCount = computed<number>(() => failedQuery.data.value?.total ?? 0);
  const currentTask = computed<TaskSummary | null>(
    () => runningTasks.value[0] ?? failedQuery.data.value?.items[0] ?? null,
  );

  return { runningTasks, runningCount, failedCount, currentTask };
}
