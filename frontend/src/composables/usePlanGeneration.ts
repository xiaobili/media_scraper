import { useQuery } from "@tanstack/vue-query";
import { computed, readonly, ref, watch } from "vue";
import { queryKeys } from "@/api/query-keys";
import { getTask } from "@/api/tasks";
import { planIdForTask } from "@/lib/task";

export interface PlanGenerationOptions {
  onReady: (planId: number) => void;
}

export function usePlanGeneration(options: PlanGenerationOptions) {
  const taskId = ref<number | null>(null);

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
        taskId.value = null;
        if (planId !== null) options.onReady(planId);
      } else if (
        task.status === "failed" ||
        task.status === "canceled" ||
        task.status === "interrupted"
      ) {
        taskId.value = null;
      }
    },
  );

  function start(id: number): void {
    taskId.value = id;
  }

  function stop(): void {
    taskId.value = null;
  }

  return { taskId: readonly(taskId), start, stop };
}
