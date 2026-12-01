import { useQuery } from "@tanstack/vue-query";
import { computed, readonly, ref, watch } from "vue";
import { queryKeys } from "@/api/query-keys";
import { getTask } from "@/api/tasks";
import { planIdForTask } from "@/lib/task";

export interface PlanGenerationOptions {
  onReady: (planId: number) => void;
  onNoChanges?: (message: string) => void;
}

export function usePlanGeneration(options: PlanGenerationOptions) {
  const taskId = ref<number | null>(null);
  let refetchedAfterFinish = false;

  const taskQuery = useQuery({
    queryKey: computed(() => queryKeys.task(taskId.value ?? 0)),
    queryFn: () => getTask(taskId.value as number),
    enabled: computed(() => taskId.value !== null),
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      return status === "pending" || status === "running" ? 1_500 : false;
    },
  });

  watch(
    () => taskQuery.data.value,
    (task) => {
      if (!task || task.id !== taskId.value) return;
      if (task.status === "succeeded") {
        const planId = planIdForTask(task);
        if (planId !== null) {
          taskId.value = null;
          options.onReady(planId);
          return;
        }
        // A successful no-op task carries a message and no plan id.
        const noChangeMessage = task.result?.message;
        if (noChangeMessage) {
          taskId.value = null;
          options.onNoChanges?.(noChangeMessage);
          return;
        }
        // SSE task.finished patches the cached status without the result
        // payload. Refetch once to read result.plan_id before giving up.
        if (!refetchedAfterFinish) {
          refetchedAfterFinish = true;
          void taskQuery.refetch();
          return;
        }
        taskId.value = null;
      } else if (
        task.status === "failed" ||
        task.status === "canceled" ||
        task.status === "interrupted"
      ) {
        taskId.value = null;
      } else {
        refetchedAfterFinish = false;
      }
    },
  );

  function start(id: number): void {
    refetchedAfterFinish = false;
    taskId.value = id;
  }

  function stop(): void {
    refetchedAfterFinish = false;
    taskId.value = null;
  }

  return { taskId: readonly(taskId), start, stop };
}
